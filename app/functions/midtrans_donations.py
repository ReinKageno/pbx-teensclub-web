"""Reconcile donation payments with the current Midtrans transaction status."""

import uuid
from datetime import datetime, timezone
from decimal import Decimal, InvalidOperation

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.payment.midtrans import get_midtrans_transaction_status
from app.core import donation_config
from app.models import Donation
from app.models.enums import DonationIO, DonationStatus


def donation_order_id(donation_uuid: uuid.UUID) -> str:
    return f"{donation_config.order_id_prefix}{donation_uuid}"


def donation_uuid_from_order_id(order_id: str) -> uuid.UUID:
    if not isinstance(order_id, str) or not order_id.startswith(
            donation_config.order_id_prefix,
    ):
        raise ValueError("Invalid donation order ID")
    value = order_id[len(donation_config.order_id_prefix):]
    parsed = uuid.UUID(value)
    if donation_order_id(parsed) != order_id:
        raise ValueError("Invalid donation order ID")
    return parsed


def find_midtrans_donation(db: Session, order_id: str) -> Donation | None:
    donation_uuid = donation_uuid_from_order_id(order_id)
    return db.scalar(
        select(Donation)
        .where(
            Donation.donation_uuid == donation_uuid,
            Donation.handler == "Midtrans",
            Donation.io == DonationIO.INCOME,
        )
        .with_for_update(),
    )


def amount_matches(donation: Donation, value: object) -> bool:
    try:
        amount = Decimal(str(value))
        return amount.is_finite() and amount == Decimal(donation.amount)
    except (InvalidOperation, ValueError):
        return False


def apply_midtrans_outcome(donation: Donation, payload: dict) -> None:
    transaction_status = payload.get("transaction_status")
    fraud_status = payload.get("fraud_status")
    status = None
    if transaction_status in {"settlement", "capture"} and fraud_status in {
        None,
        "accept",
    }:
        if str(payload.get("status_code", "200")) == "200":
            status = DonationStatus.CONFIRMED
    elif transaction_status in {
        "deny",
        "cancel",
        "expire",
        "failure",
        "refund",
        "chargeback",
    } or (
            transaction_status == "capture" and fraud_status == "deny"
    ):
        status = DonationStatus.CANCELLED
    elif transaction_status in {"pending", "authorize"} or (
            transaction_status == "capture" and fraud_status == "challenge"
    ):
        status = DonationStatus.PENDING

    # A delayed pending event must not undo a completed payment.
    if status == DonationStatus.PENDING and donation.status != DonationStatus.PENDING:
        return
    if status is None:
        return

    payment_method = payload.get("payment_type") or donation.payment_method
    if donation.status == status and donation.payment_method == payment_method:
        return
    donation.status = status
    donation.payment_method = payment_method
    donation.last_modified_at = datetime.now(timezone.utc)
    donation.last_modified_by = "Midtrans"
    donation.last_modified_by_uuid = None


def reconcile_midtrans_donation(donation: Donation, order_id: str) -> None:
    # Midtrans can deliver notifications out of order. Read its current status
    # while the donation row is locked, then apply it to the local record.
    outcome = get_midtrans_transaction_status(order_id)
    if outcome.get("order_id") != order_id or not amount_matches(
            donation,
            outcome.get("gross_amount"),
    ):
        raise ValueError("Midtrans order details do not match the donation")
    apply_midtrans_outcome(donation, outcome)
