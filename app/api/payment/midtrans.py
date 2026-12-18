"""Small Midtrans Snap helpers used by the donation checkout."""

import hashlib
import hmac
import os

import midtransclient
from dotenv import load_dotenv

load_dotenv()


def midtrans_is_production() -> bool:
    return os.getenv("MIDTRANS_IS_PRODUCTION", "false").lower() == "true"


def midtrans_client_key() -> str | None:
    return os.getenv("MIDTRANS_CLIENT_KEY")


def _snap_client() -> midtransclient.Snap:
    server_key = os.getenv("MIDTRANS_SERVER_KEY")
    if not server_key:
        raise RuntimeError("Midtrans is not configured")
    return midtransclient.Snap(
        is_production=midtrans_is_production(),
        server_key=server_key,
        client_key=midtrans_client_key(),
    )


def create_snap_transaction(
    order_id: str,
    amount: int,
    name: str,
    enabled_payments: list[str],
) -> str:
    """Create a Snap token without exposing the server key to the browser."""
    result = _snap_client().create_transaction({
        "transaction_details": {
            "order_id": order_id,
            "gross_amount": amount,
        },
        "customer_details": {
            "first_name": name[:50],
        },
        "enabled_payments": enabled_payments,
    })
    token = result.get("token")
    if not token:
        raise RuntimeError("Midtrans did not return a transaction token")
    return token


def get_midtrans_transaction_status(order_id: str) -> dict:
    """Fetch the current payment outcome from Midtrans."""
    return _snap_client().transactions.status(order_id)


def verify_notification_signature(payload: dict) -> bool:
    """Check Midtrans' documented SHA-512 notification signature."""
    server_key = os.getenv("MIDTRANS_SERVER_KEY")
    order_id = payload.get("order_id")
    status_code = payload.get("status_code")
    gross_amount = payload.get("gross_amount")
    signature = payload.get("signature_key")
    if not all((server_key, order_id, status_code, gross_amount, signature)):
        return False

    raw = f"{order_id}{status_code}{gross_amount}{server_key}".encode()
    expected = hashlib.sha512(raw).hexdigest()
    return hmac.compare_digest(expected, str(signature))
