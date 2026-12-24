import importlib.util
import re
import unittest
import uuid
from pathlib import Path

from alembic.migration import MigrationContext
from alembic.operations import Operations
from sqlalchemy import create_engine, text
from sqlalchemy.orm import Session

from app.models import Donation
from app.models.enums import DonationIO


class DonationUUIDTests(unittest.TestCase):
    def test_new_and_repaired_donations_can_be_loaded(self):
        engine = create_engine("sqlite://")
        self.addCleanup(engine.dispose)
        Donation.__table__.create(engine)

        with Session(engine) as session:
            first = Donation(io=DonationIO.INCOME, amount=10)
            second = Donation(io=DonationIO.INCOME, amount=20)
            session.add_all([first, second])
            session.commit()
            self.assertIsInstance(first.donation_uuid, uuid.UUID)
            self.assertNotEqual(first.donation_uuid, second.donation_uuid)
            valid_id = first.donation_uuid
            invalid_row = second.inx

        migration_path = (
            Path(__file__).resolve().parents[1]
            / "alembic/mysql/versions/7c29e5b41a60_v0_3_4_repair_donation_uuids.py"
        )
        spec = importlib.util.spec_from_file_location(
            "repair_donation_uuids",
            migration_path,
        )
        migration = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(migration)

        with engine.begin() as connection:
            connection.execute(
                text(
                    "UPDATE economy_donations SET donation_uuid = '' WHERE inx = :inx",
                ),
                {"inx": invalid_row},
            )
            connection.connection.driver_connection.create_function(
                "UUID",
                0,
                lambda: str(uuid.uuid4()),
            )
connection.connection.driver_connection.create_function(
    "regexp",
    2,
    lambda pattern, value: bool(re.search(pattern, value or "")),
)
            with Operations.context(MigrationContext.configure(connection)):
                migration.upgrade()

        with Session(engine) as session:
            rows = session.query(Donation).order_by(Donation.inx).all()
            self.assertEqual(rows[0].donation_uuid, valid_id)
            self.assertIsInstance(rows[1].donation_uuid, uuid.UUID)
            self.assertNotEqual(rows[0].donation_uuid, rows[1].donation_uuid)


if __name__ == "__main__":
    unittest.main()
