import uuid
from datetime import datetime

from sqlalchemy import (
    CheckConstraint,
    DateTime,
    Enum,
    ForeignKey,
    Integer,
    String,
    Uuid,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base
from app.models.enums import DonationIO, DonationStatus


class Donation(Base):
    __tablename__ = "economy_donations"
    __table_args__ = (   
        CheckConstraint("amount >= 0", name="check_amount_min_value"),
        CheckConstraint(
            "handler IN ('Midtrans', 'Manual', 'System')",
            name="check_donation_handler",
        ),
    )
    inx: Mapped[int] = mapped_column(primary_key=True)

    donation_uuid: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        default=uuid.uuid4,
        nullable=False,
    )

    io: Mapped[DonationIO] = mapped_column(
        Enum(
            DonationIO,
            native_enum=False,
            create_constraint=True,
            name="donationio"
        ),
        nullable=False,
    )

    amount: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
    )

    description: Mapped[str | None] = mapped_column(
        String(500),
        nullable=True,
    )

    reporter: Mapped[str | None] = mapped_column(
        String(50),
        server_default="anonymous",
        nullable=False,
    )

    # Optional account link; issuer remains the display name shown to users.
    reporter_uuid: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey(
            "identity_users.user_uuid",
            name="fk_donations_issuer_user_uuid_user",
            ondelete="SET NULL",
        ),
        nullable=True,
        index=True,
    )

    payment_method: Mapped[str | None] = mapped_column(
        String(50),
        nullable=True, # TODO Temporary
    )

    handler: Mapped[str] = mapped_column(
        String(32),
        server_default="System",
        nullable=False,
    )

    status: Mapped[DonationStatus] = mapped_column(
        Enum(
            DonationStatus,
            native_enum=False,
            create_constraint=True,
            name="donationstatus"
        ),
        default=DonationStatus.PENDING,
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
    )

    last_modified_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
    )

    last_modified_by: Mapped[str | None] = mapped_column(
        String(100),
        server_default="system",
        nullable=False,
    )

    last_modified_by_uuid: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        nullable=True,
    )
