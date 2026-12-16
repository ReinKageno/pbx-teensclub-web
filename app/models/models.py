import uuid
from datetime import date, datetime

from sqlalchemy import (
    CheckConstraint,
    Date,
    DateTime,
    ForeignKey,
    Integer,
    String,
    UniqueConstraint,
    false,
    func,
    text,
    Enum,
    Identity,
    Uuid, MetaData,
)
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column

from app.models.enums import (
    GoalStatus,
    NotifyLevel,
    DonationStatus,
    DonationIO,
    UserStatus,
)

convention = {
    "ix": "ix_%(column_0_label)s",
    "uq": "uq_%(table_name)s_%(column_0_name)s",
    "ck": "ck_%(table_name)s_%(constraint_name)s",
    "fk": "fk_%(table_name)s_%(column_0_name)s_%(referred_table_name)s",
    "pk": "pk_%(table_name)s",
}


class Base(DeclarativeBase):
    metadata = MetaData(naming_convention=convention)
    pass

class Roles(Base):
    __tablename__ = "authorization_roles"

    id: Mapped[int] = mapped_column(
        primary_key=True,
    )

    name: Mapped[str] = mapped_column(
        String(50),
        unique=True,
        nullable=False,
    )

class Permissions(Base):
    __tablename__ = "authorization_permissions"

    id: Mapped[int] = mapped_column(
        primary_key=True,
    )

    name: Mapped[str] = mapped_column(
        String(100),
        unique=True,
        nullable=False,
    )

class UserRoles(Base):
    __tablename__ = "authorization_user_roles"

    user_id: Mapped[Uuid] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("identity_users.user_id"),
        primary_key=True,
    )

    role_id: Mapped[int] = mapped_column(
        Integer,
        ForeignKey("authorization_roles.id", ondelete="CASCADE"),
        primary_key=True,
    )

class RolePermissions(Base):
    __tablename__ = "authorization_role_permissions"

    role_id: Mapped[int] = mapped_column(
        ForeignKey("authorization_roles.id"),
        primary_key=True,
    )

    permission_id: Mapped[int] = mapped_column(
        ForeignKey("authorization_permissions.id"),
        primary_key=True,
    )

class Users(Base):
    __tablename__ = "identity_users"
    __table_args__ = (
        UniqueConstraint("user_id", name="uq_user_uuid"),
        UniqueConstraint("id", name="uq_user_id"),
    )

    id: Mapped[int] = mapped_column(
        Identity(),
        primary_key=True,
        autoincrement=True,
    )

    user_id: Mapped[Uuid] = mapped_column(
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

    password_hash: Mapped[str] = mapped_column(
        String(255),
        nullable=False,
    )
    status: Mapped[UserStatus] = mapped_column(
        Enum(
            UserStatus,
            native_enum=False,
            create_constraint=True,
            name="userstatus"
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

    id: Mapped[Uuid] = mapped_column(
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

class Notification(Base):
    __tablename__ = "notifications"

    id: Mapped[Uuid] = mapped_column(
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

    notification_id: Mapped[Uuid] = mapped_column(
        Uuid(as_uuid=True),
        nullable=False,
    )

    user_id: Mapped[int] = mapped_column(
        nullable=False,
    )

    is_read: Mapped[bool] = mapped_column(
        default=False,
    )

class Donation(Base):
    __tablename__ = "economy_donations"
    __table_args__ = (   
        CheckConstraint("amount >= 0", name="check_amount_min_value"),
    )
    inx: Mapped[int] = mapped_column(primary_key=True)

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

    issuer: Mapped[str | None] = mapped_column(
        String(50),
        server_default="anonymous",
        nullable=False,
    )

    # Optional account link; issuer remains the display name shown to users.
    issuer_user_id: Mapped[Uuid | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey(
            "identity_users.user_id",
            name="fk_donations_issuer_user_id_user",
            ondelete="SET NULL",
        ),
        nullable=True,
        index=True,
    )

    payment_method: Mapped[str | None] = mapped_column(
        String(50),
        nullable=True, # TODO Temporary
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

    last_modified_by_user_id: Mapped[str | None] = mapped_column(
        String(255),
        nullable=True,
    )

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
