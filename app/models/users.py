import uuid
from datetime import datetime, timedelta, timezone

from sqlalchemy import (
    DateTime,
    Enum,
    ForeignKey, Identity,
    String,
    UniqueConstraint,
    Uuid,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base
from app.models.enums import UserStatus


class Users(Base):
    __tablename__  = "identity_users"
    __table_args__ = (
        UniqueConstraint("user_uuid", name="uq_user_uuid"),
        UniqueConstraint("id", name="uq_user_id"),
    )

    id: Mapped[int] = mapped_column(
        Identity(),
        primary_key=True,
        autoincrement=True,
    )

    user_uuid: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        primary_key=True,
        default=uuid.uuid4,
        nullable=False,
    )

    username: Mapped[str] = mapped_column(
        String(40),
        unique=True,
        nullable=False,
    )

    display_name: Mapped[str] = mapped_column(
        String(40),
        nullable=False,
    )

    email: Mapped[str] = mapped_column(
        String(100),
        unique=True,
        nullable=False,
    )

    password_hash: Mapped[str]   = mapped_column(
        String(255),
        nullable=False,
    )
    status: Mapped[UserStatus]   = mapped_column(
        Enum(
            UserStatus,
            native_enum=False,
            create_constraint=True,
            name="userstatus",
        ),
        server_default="ACTIVE",
        nullable=False,
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
    )


class UserSession(Base):
    __tablename__ = "auth_session"

    id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        default=uuid.uuid4,
        primary_key=True,
    )

    user_id: Mapped[int] = mapped_column(
        nullable=False,
    )

    session_id: Mapped[str] = mapped_column(
        String(128),
        unique=True,
        nullable=False,
        index=True,
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
    )

    last_active_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
    )

    expires_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
    )

    max_expires_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
    )


class UserProfile(Base):
    __tablename__ = "user_profiles"

    user_uuid: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey(
            'identity_users.user_uuid',
            ondelete='CASCADE',
            onupdate='CASCADE',
        ),
        primary_key=True,
    )

    avatar_key: Mapped[str | None] = mapped_column(
        String(128),
        nullable=True,
    )

    bio: Mapped[str | None] = mapped_column(
        String(300),
        nullable=True,
    )

    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        onupdate=func.now(),
        nullable=False,
    )


class UserOracleCode(Base):
    __tablename__ = "oracle_code"

    id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        default=uuid.uuid4,
        primary_key=True,
    )

    user_uuid: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        nullable=False,
    )

    user_code: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        default=uuid.uuid4,
        primary_key=True,
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
    )

    expires_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=lambda: datetime.now(timezone.utc) + timedelta(minutes=5),
    )
