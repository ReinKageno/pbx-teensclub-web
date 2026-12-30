import uuid
from datetime import datetime, timezone

from fastapi import APIRouter, Depends, Form, HTTPException, Query, Request
from fastapi.responses import HTMLResponse, JSONResponse
from sqlalchemy import case, func, select
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session
from starlette.concurrency import run_in_threadpool

from app import logger, templates
from app.api.payment.midtrans import (
    create_snap_transaction,
    verify_notification_signature,
)
from app.core import app_config, donation_config
from app.database.session import get_db
from app.dependencies.donation import CHECKOUT_METHODS, DonationType, checkout_method
from app.functions import min_donation_amount
from app.functions.midtrans_donations import (
    amount_matches,
    donation_order_id,
    find_midtrans_donation,
    reconcile_midtrans_donation,
)
from app.functions.user_services import (
    get_current_admin,
    get_optional_user,
    user_has_permission,
)
from app.models import Donation, Users
from app.models.enums import DonationIO, DonationStatus, UserStatus
from app.schemas.donation import (
    AdminDonationCreate, DonationLeaderboard, DonationResponse, DonationUpdate, UserDonationCreate,
)

router = APIRouter(
    prefix="/donation",
    tags=["Transaction", "Donation"],
)


def validate_donation_minimum(amount: int, payment_method: DonationType) -> None:
    if not min_donation_amount(amount=amount, payment_method=payment_method):
        raise HTTPException(
            status_code=422,
            detail=f"Minimum donation for this payment method is Rp{payment_method.min_amount:,}.",
        )


# Register a donation request
@router.post("/new", response_model=DonationResponse)
async def create_donation(
    data: AdminDonationCreate = Form(),
    user: Users = Depends(get_current_admin),
    db: Session = Depends(get_db),
):
    if data.payment_method:
        try:
            method = DonationType.from_payment_method(data.payment_method)
        except ValueError:
            raise HTTPException(status_code=422, detail="Unsupported payment method") from None
        validate_donation_minimum(data.amount, method)

    if data.reporter:
        reporter = " ".join(data.reporter.split())
        logger.debug("DEBUG: Using custom reporter: %s", reporter)
    else:
        reporter = "Anonymous"
        logger.debug("DEBUG: Using default reporter: %s", reporter)

    if data.use_alternate_name:
        reporter_uuid = None
        logger.debug("DEBUG: Using alternate reporter; UUID will be NONE")
    else:
        reporter_uuid = user.user_uuid
        logger.debug("DEBUG: Linked donation with UUID %s", reporter_uuid)

    data.reporter = reporter

    donation_type = data.io
    donation_status = data.status

    now = datetime.now(timezone.utc)

    db_donation = Donation(
        io=donation_type,
        amount=data.amount,
        description=data.description,
        reporter=data.reporter,
        reporter_uuid=reporter_uuid,
        payment_method=data.payment_method,
        status=donation_status,
        handler="Manual",
        last_modified_at=now,
        last_modified_by=user.display_name,
        last_modified_by_uuid=user.user_uuid,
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
            "payment_methods": [
                {
                    "value": method.donation_type,
                    "label": label,
                    "description": description,
                    "minimum": method.min_amount,
                }
                for method, (label, description, _) in CHECKOUT_METHODS.items()
            ],
            "default_minimum": DonationType.BANK_TRANSFER.min_amount,
            "midtrans_client_key": app_config.midtrans_client_key,
            "midtrans_is_production": app_config.midtrans_production,
        },
    )


@router.post("/checkout")
async def create_donation_checkout(
    data: UserDonationCreate = Form(),
    user: Users | None = Depends(get_optional_user),
    db: Session = Depends(get_db),
):
    selected_method = data.payment_method or DonationType.BANK_TRANSFER.donation_type
    try:
        method = checkout_method(selected_method)
    except ValueError:
        raise HTTPException(status_code=422, detail="Unsupported payment method") from None
    validate_donation_minimum(data.amount, method)

    has_administration_access = (
        user is not None
        and user_has_permission(user, "administration.access", db)
    )
    reporter = data.reporter or "Anonymous"
    if user is not None and not has_administration_access:
        reporter = user.username
    elif user is not None and not data.reporter:
        reporter = user.username

    donation = Donation(
        donation_uuid=uuid.uuid4(),
        io=DonationIO.INCOME,
        amount=data.amount,
        description=data.description,
        reporter=reporter,
        reporter_uuid=(
            user.user_uuid if user is not None else None
        ),
        payment_method=selected_method,
        status=DonationStatus.PENDING,
        handler="Midtrans",
        last_modified_at=datetime.now(timezone.utc),
        last_modified_by=user.display_name if user is not None else "Anonymous",
        last_modified_by_uuid=user.user_uuid if user is not None else None,
    )

    try:
        db.add(donation)
        db.flush()
        order_id = donation_order_id(donation.donation_uuid)
        token = create_snap_transaction(
            order_id=order_id,
            amount=data.amount,
            name=reporter,
            enabled_payments=list(CHECKOUT_METHODS[method][2]),
        )
        db.commit()
    except Exception as exc:
        db.rollback()
        logger.exception("Unable to start Midtrans donation checkout")
        raise HTTPException(
            status_code=502,
            detail="Unable to start payment. Please try again.",
        ) from exc

    return {
        "token": token,
        "order_id": order_id,
        "client_key": app_config.midtrans_client_key,
        "is_production": app_config.midtrans_production,
    }


@router.post("/midtrans/status/{order_id}")
def refresh_midtrans_status(order_id: str, db: Session = Depends(get_db)):
    """Recheck a checkout outcome with Midtrans after the popup closes."""
    prefix = donation_config.order_id_prefix
    if order_id.startswith(prefix):
        value = order_id[len(prefix):]
        if len(value) == 32:
            try:
                order_id = donation_order_id(uuid.UUID(value))
            except ValueError:
                pass
    try:
        donation = find_midtrans_donation(db, order_id)
    except ValueError:
        raise HTTPException(
            status_code=404,
            detail="Donation order not found",
        ) from None
    if donation is None:
        raise HTTPException(status_code=404, detail="Donation order not found")

    try:
        reconcile_midtrans_donation(donation, order_id)
        status = donation.status.value
        db.commit()
    except Exception as exc:
        db.rollback()
        logger.exception("Unable to refresh Midtrans donation %s", order_id)
        raise HTTPException(status_code=502, detail="Unable to refresh payment status") from exc

    return {"status": status}


@router.post("/midtrans/notification")
async def midtrans_notification(request: Request, db: Session = Depends(get_db)):
    """Apply a Midtrans payment update to the matching donation."""
    try:
        payload = await request.json()
    except ValueError as exc:
        raise HTTPException(status_code=400, detail="Invalid notification") from exc

    if not isinstance(payload, dict) or not verify_notification_signature(payload):
        raise HTTPException(status_code=403, detail="Invalid notification signature")

    await run_in_threadpool(process_midtrans_notification, payload, db)
    return JSONResponse({"status": "ok"})


def process_midtrans_notification(payload: dict[str, str], db: Session) -> None:
    order_id = payload.get("order_id")
    if not order_id:
        raise HTTPException(status_code=404, detail="Order id not found")

    try:
        donation = find_midtrans_donation(db, order_id)
    except ValueError:
        raise HTTPException(status_code=400, detail="Invalid donation order") from None
    if donation is None or not amount_matches(donation, payload.get("gross_amount")):
        raise HTTPException(status_code=404, detail="Donation order not found")

    try:
        reconcile_midtrans_donation(donation, order_id)
        db.commit()
    except Exception as exc:
        db.rollback()
        logger.exception("Failed to apply Midtrans notification for %s", order_id)
        raise HTTPException(status_code=500, detail="Unable to update donation") from exc


@router.patch("/edit", response_model=DonationResponse)
def donation_edit(
    donation_id: int,
    changes: DonationUpdate,
    user: Users = Depends(get_current_admin),
    db: Session = Depends(get_db),
):
    if donation_id < 1:
        raise HTTPException(status_code=400, detail="Unable to process request")

    donation = db.get(Donation, donation_id)
    if donation is None:
        raise HTTPException(status_code=404, detail="Donation not found")

    updates = changes.model_dump(exclude_unset=True, exclude_none=True)
    if not updates:
        raise HTTPException(
            status_code=422,
            detail="Provide at least one field to update",
        )

    new_reporter = updates.get("reporter")
    if (new_reporter is not None and new_reporter != donation.reporter and
            donation.reporter_uuid):
        raise HTTPException(
            status_code=409,
            detail="The reporter belongs to a user account and cannot be changed.",
        )

    for field, value in updates.items():
        setattr(donation, field, value)

    donation.last_modified_at = datetime.now(timezone.utc)
    donation.last_modified_by = user.display_name
    donation.last_modified_by_uuid = user.user_uuid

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
@router.get("/recent", response_class=HTMLResponse)
def donation_recent_page(request: Request):
    return templates.TemplateResponse(
        request=request,
        name="donation/recent.page.html",
        context={"page": "donations"},
    )


@router.get("/recent/data", response_model=list[DonationResponse] | DonationResponse)
def donation_recent(
    page: int = Query(default=1, ge=1),
    db: Session = Depends(get_db),
):
    donations = (
        db.query(Donation)
        .filter(
            Donation.io == DonationIO.INCOME,
            Donation.status == DonationStatus.CONFIRMED,
        )
        .order_by(Donation.created_at.desc(), Donation.inx.desc())
        .limit(50)
        .offset((page - 1) * 50)
        .all()
    )

    if not donations:
        raise HTTPException(
            status_code=404,
            detail="No donations found",
        )

    return donations


@router.get(
    "/leaderboard/data",
    response_model=list[DonationLeaderboard],
)
def donation_leaderboard(
    page: int = Query(default=1, ge=1, le=10),
    db: Session = Depends(get_db),
):
    total = func.sum(Donation.amount).label("total")

    try:
        stmt = (
            select(
                Users.username,
                Users.display_name,
                total,
            )
            .select_from(Donation)
            .join(Users, Users.user_uuid == Donation.reporter_uuid)
            .where(
                Donation.status == DonationStatus.CONFIRMED,
                Donation.io == DonationIO.INCOME,
                Users.status == UserStatus.ACTIVE,
            )
            .group_by(
                Users.user_uuid,
                Users.username,
                Users.display_name,
            )
            .order_by(total.desc(), Users.user_uuid)
            .offset((page - 1) * 10)
            .limit(10)
        )

        rows = db.execute(stmt).all()
        if not rows and page == 1:
            counts = db.execute(
                select(
                    func.count(Donation.inx),
                    func.count(Users.user_uuid),
                    func.count(case((Users.status == UserStatus.ACTIVE, 1))),
                )
                .select_from(Donation)
                .outerjoin(Users, Users.user_uuid == Donation.reporter_uuid)
                .where(
                    Donation.status == DonationStatus.CONFIRMED,
                    Donation.io == DonationIO.INCOME,
                ),
            ).one()
            logger.warning(
                "Donation leaderboard is empty: confirmed_income=%d, linked_accounts=%d, active_linked=%d",
                *counts,
            )
        else:
            logger.info(
                "Donation leaderboard loaded: page=%d, rows=%d",
                page,
                len(rows),
            )

    except SQLAlchemyError:
        logger.exception("Failed to fetch donation leaderboard: page=%d", page)
        raise HTTPException(
            status_code=500,
            detail="Failed to fetch donation leaderboard",
        ) from None

    return [
        DonationLeaderboard(
            username=username,
            display_name=display_name,
            rank=(page - 1) * 10 + index,
            amount=amount,
        )
        for index, (username, display_name, amount)
        in enumerate(rows, start=1)
    ]
