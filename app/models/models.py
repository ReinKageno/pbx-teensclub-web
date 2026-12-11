from datetime import date, datetime
from os import environ
import secrets
import uuid

from sqlalchemy import ARRAY, UUID, CheckConstraint, Date, DateTime, ForeignKey, Integer, String, UniqueConstraint, false, func
from sqlalchemy.dialects import postgresql
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column

from app.models.enums import GoalStatus, NotifyLevel, DonationStatus, DonationIO, UserStatus


class Base(DeclarativeBase):
    pass

GEN_USER = environ.get("GEN_USER_ID")

class Roles(Base):
    __tablename__ = "roles"
    __table_args__ = (
        {"schema": "authorization"},
    )

    id: Mapped[int] = mapped_column(
        primary_key=True,
    )

    name: Mapped[str] = mapped_column(
        String(50),
        unique=True,
        nullable=False,
    )

class Permissions(Base):
    __tablename__ = "permissions"
    __table_args__ = (
        {"schema": "authorization"},
    )

    id: Mapped[int] = mapped_column(
        primary_key=True,
    )

    name: Mapped[str] = mapped_column(
        String(100),
        unique=True,
        nullable=False,
    )

class UserRoles(Base):
    __tablename__ = "user_roles"
    __table_args__ = (
        {"schema": "authorization"},
    )

    user_id: Mapped[UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("identity.users.user_id"),
        primary_key=True,
    )

    role_id: Mapped[int] = mapped_column(
        Integer,
        ForeignKey("authorization.roles.id"),
        primary_key=True,
    )

class RolePermissions(Base):
    __tablename__ = "role_permissions"
    __table_args__ = (
        {"schema": "authorization"},
    )

    role_id: Mapped[int] = mapped_column(
        ForeignKey("authorization.roles.id"),
        primary_key=True,
    )

    permission_id: Mapped[int] = mapped_column(
        ForeignKey("authorization.permissions.id"),
        primary_key=True,
    )

class Users(Base):
    __tablename__ = "users"
    __table_args__ = (
        UniqueConstraint("user_id", name="uq_server_user_user_id"),
        UniqueConstraint("id", name="uq_server_user_id"),
        {"schema": "identity"},
    )

    id: Mapped[int] = mapped_column(
        primary_key=True,
        autoincrement=True,
        nullable=False,
    )

    user_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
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
        unique=True,
        nullable=False,
    )

    password_hash: Mapped[str] = mapped_column(
        String(255),
        nullable=False,
    )
    status: Mapped[UserStatus] = mapped_column(
        postgresql.ENUM(
            UserStatus,
            name="userstatus",
            schema="server",
        ),
        server_default="ACTIVE",
        nullable=False,
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
    )

class UserSession(Base):
    __tablename__ = "session"
    __table_args__ = {"schema": "auth"}

    id: Mapped[UUID] = mapped_column(
        UUID(as_uuid=True),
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
    __table_args__ = {"schema":"notifications"}

    id: Mapped[UUID] = mapped_column(
        UUID(as_uuid=True),
        default=uuid.uuid4,
        primary_key=True,
        nullable=False,
    )

    level: Mapped[NotifyLevel] = mapped_column(
        postgresql.ENUM(
            NotifyLevel,
            name="notifylevel",
            schema="server",
        ),
        
        default=NotifyLevel.SYSTEM,
        nullable=False,
    )

    message: Mapped[str] = mapped_column(
        String(2000),
    )

    link: Mapped[str] = mapped_column(
        String(200),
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
    __table_args__ = {"schema":"notifications"}

    id: Mapped[str] = mapped_column(
        primary_key=True,
        nullable=False,
    )

    notification_id: Mapped[str] = mapped_column(
        nullable=False,
    )

    user_id: Mapped[int] = mapped_column(
        nullable=False,
    )

    is_read: Mapped[bool] = mapped_column(
        default=False,
    )

class Donation(Base):
    __tablename__ = "donations"
    __table_args__ = (   
        CheckConstraint("amount >= 0", name="check_amount_min_value"),
        {"schema": "economy_donation"}
    )
    inx: Mapped[int] = mapped_column(primary_key=True)

    io: Mapped[DonationIO] = mapped_column(
       postgresql.ENUM(
           DonationIO,
           name="donationio",
           schema="economy_donation"
       )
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
    issuer_user_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey(
            "identity.users.user_id",
            name="fk_donations_issuer_user_id_user",
            ondelete="SET NULL",
        ),
        nullable=True,
        index=True,
    )

    payment_method: Mapped[str | None] = mapped_column(
        String(50),
        nullable=True, # temporary
    )

    status: Mapped[DonationStatus] = mapped_column(
        postgresql.ENUM(
            DonationStatus,
            name="donationstatus",
            schema="economy_donation",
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
        String,
        nullable=True,
    )

class Goal(Base):
    __tablename__ = "goals"
    __table_args__ = (
        CheckConstraint(
            "target_amount > 0",
            name="check_goal_target_amount_positive",
        ),
        {"schema": "economy_donation"},
    )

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
        server_default=func.current_date()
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
        postgresql.ENUM(
            GoalStatus,
            name="goalstatus",
            schema="economy_donation"
        ),
        server_default=GoalStatus.UPCOMING
    )
