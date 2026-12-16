from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, Query, Request
from fastapi.responses import HTMLResponse
from pydantic import ValidationError
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app import templates, logger
from app.database.session import get_db
from app.function.user_services import (
    get_current_admin,
    get_optional_user,
    user_has_permission,
)
from app.models import Donation, Users
from app.models.enums import DonationIO, DonationStatus
from app.schemas.donation import (
    AdminDonationCreate,
    DonationResponse,
    DonationUpdate,
    UserDonationCreate,
)

router = APIRouter(
    prefix="/donation",
    tags=["Transaction", "Donation"],
)


# Register a donation request
@router.post("/new", response_model=DonationResponse)
async def create_donation(
    request: Request,
    user: Users | None = Depends(get_optional_user),
    db: Session = Depends(get_db),
):
    has_administration_access = (
        user is not None
        and user_has_permission(user, "administration.access", db)
    )

    model = (
        AdminDonationCreate
        if has_administration_access
        else UserDonationCreate
    )

    form_data = await request.form()
    payload = dict(form_data)

    try:
        data = model.model_validate(payload)
    except ValidationError as exc:
        raise HTTPException(
            status_code=422,
            detail=exc.errors(include_url=False),
        ) from exc

    if data.issuer:
        issuer = repr(" ".join(data.issuer.split()))
    else:
        issuer = "Anonymous"

    if user is not None:
        if has_administration_access:
            data.issuer = issuer or user.username
        else:
            data.issuer = user.username
    else:
        data.issuer = issuer

    if has_administration_access and isinstance(data, AdminDonationCreate):
        donation_type = data.io or DonationIO.INCOME
        donation_status = data.status or DonationStatus.PENDING
    else:
        donation_type = DonationIO.INCOME
        donation_status = DonationStatus.PENDING

    now = datetime.now(timezone.utc)

    db_donation = Donation(
        io=donation_type,
        amount=data.amount,
        description=data.description,
        issuer=data.issuer,
        # Only link an issuer when the authenticated account is the source of
        # that name. Guest input and an alternate issuer stay unlinked.
        issuer_user_id=(
            user.user_id
            if user is not None and (
                    not has_administration_access or data.issuer == user.username
            )
            else None
        ),
        payment_method=data.payment_method,
        status=donation_status,
        last_modified_at=now,
        # The actor is derived from the authenticated session, never from form data.
        last_modified_by=user.display_name if user is not None else "Anonymous",
        last_modified_by_user_id=str(user.user_id) if user is not None else None,
    )

    try:
        db.add(db_donation)
        db.commit()
        db.refresh(db_donation)
    except SQLAlchemyError:
        db.rollback()
        logger.exception("Failed to create donation")
        raise HTTPException(
            status_code=500,
            detail="Unable to create donation",
        ) from None

    return db_donation


# Donation form
@router.get("/new", response_class=HTMLResponse)
def new_donation_page(
    request: Request,
    user: Users | None = Depends(get_optional_user),
    db: Session = Depends(get_db),
):
    has_administration_access = (
        user is not None
        and user_has_permission(user, "administration.access", db)
    )
    return templates.TemplateResponse(
        request=request,
        name="donation/donation_new.html",
        context={
            "user": user,
            "is_logged_in": user is not None,
            "has_administration_access": has_administration_access,
            "donation_types": list(DonationIO),
            "donation_statuses": list(DonationStatus),
        },
    )


@router.patch("/{donation_id}", response_model=DonationResponse)
def donation_edit(
    donation_id: int,
    changes: DonationUpdate,
    user: Users = Depends(get_current_admin),
    db: Session = Depends(get_db),
):
    donation = db.get(Donation, donation_id)
    if donation is None:
        raise HTTPException(status_code=404, detail="Donation not found")

    updates = changes.model_dump(exclude_unset=True, exclude_none=True)
    if not updates:
        raise HTTPException(
            status_code=422,
            detail="Provide at least one field to update",
        )

    new_issuer = updates.get("issuer")
    if (new_issuer is not None and new_issuer != donation.issuer and
            donation.issuer_user_id):
        raise HTTPException(
            status_code=409,
            detail="The issuer belongs to a user account and cannot be changed.",
        )

    for field, value in updates.items():
        setattr(donation, field, value)

    donation.last_modified_at = datetime.now(timezone.utc)
    donation.last_modified_by = user.display_name
    donation.last_modified_by_user_id = str(user.user_id)

    try:
        db.commit()
        db.refresh(donation)
    except SQLAlchemyError:
        db.rollback()
        logger.exception("Failed to update donation %s", donation_id)
        raise HTTPException(
            status_code=500,
            detail="Unable to update donation",
        ) from None

    return donation


# Public recent donation
@router.get("/recent", response_model=list[DonationResponse] | DonationResponse)
def donation_recent(
    page: int = Query(default=1, ge=1, le=10),
    db: Session = Depends(get_db),
):
    donations = (
        db.query(Donation)
        .filter(
            Donation.io == DonationIO.INCOME,
            Donation.status == DonationStatus.CONFIRMED,
        )
        .order_by(Donation.created_at.desc(), Donation.inx.desc())
        .limit(25)
        .offset((page - 1) * 25)
        .all()
    )

    if not donations:
        raise HTTPException(
            status_code=404,
            detail="No donations found",
        )

    return donations


# Public recent donation
@router.get("/recent/data")
def donation_recent_data(inx: int, request: Request, db: Session = Depends(get_db)):
    donations = (
        db.query(Donation)
        .filter(
            Donation.inx == inx,
            Donation.io == DonationIO.INCOME,
            Donation.status == DonationStatus.CONFIRMED,
        )
        .first()
    )

    if not donations:
        raise HTTPException(
            status_code=404,
            detail="Donation not found",
        )

    return templates.TemplateResponse(
        request=request,
        name="donation/donation_recent.html",
        context={
            "donations": donations,
        },
    )
