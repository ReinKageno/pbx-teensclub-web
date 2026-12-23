import hashlib
import hmac

import midtransclient

from app.core import app_config


def _snap_client() -> midtransclient.Snap:
    return midtransclient.Snap(
        is_production=app_config.midtrans_production,
        server_key=app_config.midtrans_server_key,
        client_key=app_config.midtrans_client_key,
    )


def create_snap_transaction(
    order_id: str,
    amount: int,
    name: str,
    enabled_payments: list[str],
) -> str:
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
    return _snap_client().transactions.status(order_id)


def verify_notification_signature(payload: dict) -> bool:
    server_key = app_config.midtrans_server_key
    order_id = payload.get("order_id")
    status_code = payload.get("status_code")
    gross_amount = payload.get("gross_amount")
    signature = payload.get("signature_key")
    if not all((server_key, order_id, status_code, gross_amount, signature)):
        return False

    raw = f"{order_id}{status_code}{gross_amount}{server_key}".encode()
    expected = hashlib.sha512(raw).hexdigest()
    return hmac.compare_digest(expected, str(signature))
