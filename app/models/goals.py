from datetime import date, datetime

from sqlalchemy import Date, DateTime, Enum, String, func, text
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base
from app.models.enums import GoalStatus


class Goal(Base):
    __tablename__ = "economy_donation_goals"

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(
        String(100)
    )

    description: Mapped[str | None] = mapped_column(
        String(500),
        nullable=True
    )

    target_amount: Mapped[int]

    start_date: Mapped[date] = mapped_column(
        Date,
        server_default=text("(CURRENT_DATE)")
    )

    end_date: Mapped[date | None] = mapped_column(
        Date,
        nullable=True
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now()
    )

    status: Mapped[GoalStatus] = mapped_column(
        Enum(
            GoalStatus,
            native_enum=False,
            create_constraint=True,
            name="goalstatus"
        ),
        server_default=GoalStatus.UPCOMING
    )
