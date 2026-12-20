import os
import re
import uuid
from datetime import datetime, timezone
from decimal import Decimal, InvalidOperation

from fastapi import APIRouter, Depends, HTTPException, Query, Request
from fastapi.responses import HTMLResponse, JSONResponse
from pydantic import ValidationError
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app import templates, logger
from app.api.payment.midtrans import (
    create_snap_transaction,
    get_midtrans_transaction_status,
    midtrans_client_key,
    midtrans_is_production,
    verify_notification_signature,
)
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
    user: Users = Depends(get_current_admin),
    db: Session = Depends(get_db),
):

    data = AdminDonationCreate.model_validate(await request.json())

    if data.amount <= 1000:
        logger.warning('Unable to create donation. Amount below minimum.')
        raise HTTPException(status_code=400, detail="Unable to create donation")

    if data.issuer:
        issuer = repr(" ".join(data.issuer.split()))
    else:
        issuer = "Anonymous"

    if data.alternate_name == 'true':
        issuer_uuid = None
    else:
        issuer_uuid = user.user_id or None

    data.issuer = issuer

    donation_type = data.io or DonationIO.INCOME
    donation_status = data.status or DonationStatus.PENDING

    now = datetime.now(timezone.utc)

    db_donation = Donation(
        io=donation_type,
        amount=data.amount,
        description=data.description,
        issuer=data.issuer,
        issuer_user_id=issuer_uuid,
        payment_method=data.payment_method,
        status=donation_status,
        handler="Manual add",
        last_modified_at=now,
        last_modified_by=user.display_name,
        last_modified_by_user_id=str(user.user_id),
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
            "midtrans_client_key": midtrans_client_key(),
            "midtrans_is_production": midtrans_is_production(),
        },
    )


@router.post("/checkout")
async def create_donation_checkout(
    request: Request,
    user: Users | None = Depends(get_optional_user),
    db: Session = Depends(get_db),
):
    """Create a pending donation and return its Snap token for the popup."""
    if not os.getenv("MIDTRANS_SERVER_KEY") or not midtrans_client_key():
        raise HTTPException(
            status_code=503,
            detail="Online donations are temporarily unavailable.",
        )

    try:
        data = UserDonationCreate.model_validate(await request.json())
    except (ValidationError, ValueError) as exc:
        errors = exc.errors(include_url=False) if isinstance(exc, ValidationError) else str(exc)
        raise HTTPException(status_code=422, detail=errors) from exc

    has_administration_access = (
        user is not None
        and user_has_permission(user, "administration.access", db)
    )
    issuer = data.issuer or "Anonymous"
    if user is not None and not has_administration_access:
        issuer = user.username
    elif user is not None and not data.issuer:
        issuer = user.username

    payment_methods = {
        "bank_transfer": ["bank_transfer"],
        "e_wallet": ["gopay", "ovo", "shopeepay"],
        "qris": ["other_qris"],
    }
    selected_method = data.payment_method or "bank_transfer"
    if selected_method not in payment_methods:
        raise HTTPException(status_code=422, detail="Unsupported payment method")

    donation = Donation(
        donation_uuid=uuid.uuid4(),
        io=DonationIO.INCOME,
        amount=data.amount,
        description=data.description,
        issuer=issuer,
        issuer_user_id=(
            user.user_id if user is not None and not has_administration_access else None
        ),
        payment_method=selected_method,
        status=DonationStatus.PENDING,
        handler="Midtrans",
        last_modified_at=datetime.now(timezone.utc),
        last_modified_by=user.display_name if user is not None else "Anonymous",
        last_modified_by_user_id=str(user.user_id) if user is not None else None,
    )

    try:
        db.add(donation)
        db.flush()
        order_id = f"DONATION-{donation.donation_uuid}"
        token = create_snap_transaction(
            order_id=order_id,
            amount=data.amount,
            name=issuer,
            enabled_payments=payment_methods[selected_method],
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
        "client_key": midtrans_client_key(),
        "is_production": midtrans_is_production(),
    }


def apply_midtrans_outcome(donation: Donation, payload: dict) -> None:
    """Apply payment outcomes received from Midtrans to a donation."""
    transaction_status = payload.get("transaction_status")
    fraud_status = payload.get("fraud_status")
    if transaction_status == "settlement" or (
        transaction_status == "capture" and fraud_status == "accept"
    ):
        donation.status = DonationStatus.CONFIRMED
    elif transaction_status in {"deny", "cancel", "expire", "failure"} or (
        transaction_status == "capture" and fraud_status == "deny"
    ):
        donation.status = DonationStatus.CANCELLED

    if payload.get("payment_type"):
        donation.payment_method = payload["payment_type"]
    donation.handler = "Midtrans"
    donation.last_modified_at = datetime.now(timezone.utc)
    donation.last_modified_by = "Midtrans"
    donation.last_modified_by_user_id = None


@router.post("/midtrans/status/{order_id}")
def refresh_midtrans_status(order_id: str, db: Session = Depends(get_db)):
    """Recheck a checkout outcome with Midtrans after the popup closes."""
    match = re.fullmatch(r"DONATION-([1-9]\d{0,9})", order_id)
    if not match:
        raise HTTPException(status_code=404, detail="Donation order not found")
    donation = db.get(Donation, int(match.group(1)))
    if donation is None or donation.handler != "Midtrans" or donation.io != DonationIO.INCOME:
        raise HTTPException(status_code=404, detail="Donation order not found")

    if donation.status != DonationStatus.PENDING:
        return {"status": donation.status.value}

    try:
        outcome = get_midtrans_transaction_status(order_id)
        amount = Decimal(str(outcome.get("gross_amount")))
        if outcome.get("order_id") != order_id or amount != Decimal(donation.amount):
            raise ValueError("Midtrans order details do not match the donation")
        apply_midtrans_outcome(donation, outcome)
        db.commit()
    except Exception as exc:
        db.rollback()
        logger.exception("Unable to refresh Midtrans donation %s", order_id)
        raise HTTPException(status_code=502, detail="Unable to refresh payment status") from exc

    return {"status": donation.status.value}


@router.post("/midtrans/notification")
async def midtrans_notification(request: Request, db: Session = Depends(get_db)):
    """Apply verified Midtrans payment updates to the matching donation."""
    try:
        payload = await request.json()
    except ValueError as exc:
        raise HTTPException(status_code=400, detail="Invalid notification") from exc

    if not isinstance(payload, dict) or not verify_notification_signature(payload):
        raise HTTPException(status_code=403, detail="Invalid notification signature")

    order_id = payload.get("order_id", "")
    if not isinstance(order_id, str):
        raise HTTPException(status_code=400, detail="Invalid donation order")
    try:
        parts = order_id.split("-")
        if len(parts) != 2 or parts[0] != "DONATION":
            raise ValueError("Unexpected order ID")
        donation_id = int(parts[1])
        notified_amount = Decimal(str(payload.get("gross_amount")))
    except (ValueError, InvalidOperation, IndexError):
        raise HTTPException(status_code=400, detail="Invalid donation order") from None

    donation = db.get(Donation, donation_id)
    if donation is None or notified_amount != Decimal(donation.amount):
        raise HTTPException(status_code=404, detail="Donation order not found")

    apply_midtrans_outcome(donation, payload)

    try:
        db.commit()
    except SQLAlchemyError as exc:
        db.rollback()
        logger.exception("Failed to apply Midtrans notification for %s", order_id)
        raise HTTPException(status_code=500, detail="Unable to update donation") from exc

    return JSONResponse({"status": "ok"})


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
