import uuid
from datetime import datetime

from sqlalchemy import DateTime, Enum, String, Uuid, false, func
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base
from app.models.enums import NotifyLevel


class Notification(Base):
    __tablename__ = "notifications"

    id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        default=uuid.uuid4,
        primary_key=True,
        nullable=False,
    )

    level: Mapped[NotifyLevel] = mapped_column(
        Enum(
            NotifyLevel,
            native_enum=False,
            create_constraint=True,
            name="notifylevel"
        ),
        default=NotifyLevel.SYSTEM,
        nullable=False,
    )

    message: Mapped[str] = mapped_column(
        String(2000),
    )

    link: Mapped[str | None] = mapped_column(
        String(200),
        nullable=True,
    )

    is_admin_only: Mapped[bool] = mapped_column(
        nullable=False,
        server_default=false(),
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
    )

class NotificationStatuses(Base):
    __tablename__ = "notification_statuses"

    id: Mapped[str] = mapped_column(
        String(255),
        primary_key=True,
        nullable=False,
    )

    notification_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        nullable=False,
    )

    user_id: Mapped[int] = mapped_column(
        nullable=False,
    )

    is_read: Mapped[bool] = mapped_column(
        default=False,
    )
