import unittest
import uuid
from unittest.mock import patch

from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool

from app.database.session import get_db
from app.functions.midtrans_donations import donation_order_id
from app.models import Donation
from app.models.enums import DonationIO, DonationStatus
from app.routers.donations import router


class MidtransDonationTests(unittest.TestCase):
    def setUp(self):
        self.engine = create_engine(
            "sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool,
        )
        self.addCleanup(self.engine.dispose)
        Donation.__table__.create(self.engine)
        self.uuid = uuid.uuid4()
        self.order_id = donation_order_id(self.uuid)
        with Session(self.engine) as db:
            db.add(
                Donation(
                    donation_uuid=self.uuid, io=DonationIO.INCOME, amount=10000,
                    reporter="Donor", handler="Midtrans", status=DonationStatus.PENDING,
                ),
            )
            db.commit()

        app = FastAPI()
        app.include_router(router)

        def override_db():
            with Session(self.engine) as db:
                yield db

        app.dependency_overrides[get_db] = override_db
        self.client = TestClient(app)
        self.addCleanup(self.client.close)
        self.signature = patch(
            "app.routers.donations.verify_notification_signature",
            return_value=True,
        )
self.signature.start()
self.addCleanup(self.signature.stop)
self.status = patch(
    "app.functions.midtrans_donations.get_midtrans_transaction_status",
)
        self.get_status = self.status.start()
        self.addCleanup(self.status.stop)
        self.get_status.return_value = {
            "order_id": self.order_id, "gross_amount": "10000.00",
            "transaction_status": "settlement", "status_code": "200",
            "payment_type": "qris",
        }

    def notify(self):
        return self.client.post(
            "/donation/midtrans/notification", json={
                "order_id": self.order_id, "gross_amount": "10000.00",
                "transaction_status": "pending",
            },
        )

    def donation(self):
        with Session(self.engine) as db:
            row = db.query(Donation).filter_by(donation_uuid=self.uuid).one()
            return row.status, row.payment_method, row.last_modified_at

    def test_delayed_and_duplicate_notifications_use_current_status(self):
        self.assertEqual(self.notify().status_code, 200)
        first = self.donation()
        self.assertEqual(first[:2], (DonationStatus.CONFIRMED, "qris"))
        self.assertEqual(self.notify().status_code, 200)
        self.assertEqual(self.donation(), first)

    def test_status_refresh_uses_same_order_id(self):
        response = self.client.post(f"/donation/midtrans/status/{self.order_id}")
        self.assertEqual(response.json(), {"status": "confirmed"})
        self.assertEqual(self.donation()[0], DonationStatus.CONFIRMED)

    def test_failed_status_lookup_leaves_donation_pending(self):
        self.get_status.side_effect = RuntimeError("unavailable")
        self.assertEqual(self.notify().status_code, 500)
        self.assertEqual(self.donation()[0], DonationStatus.PENDING)

    def test_cancel_and_refund_updates(self):
        self.assertEqual(self.notify().status_code, 200)
        self.get_status.return_value["transaction_status"] = "refund"
        self.assertEqual(self.notify().status_code, 200)
        self.assertEqual(self.donation()[0], DonationStatus.CANCELLED)

    def test_mismatched_amount_does_not_update_donation(self):
        self.get_status.return_value["gross_amount"] = "9999.00"
        self.assertEqual(self.notify().status_code, 500)
        self.assertEqual(self.donation()[0], DonationStatus.PENDING)


if __name__ == "__main__":
    unittest.main()
