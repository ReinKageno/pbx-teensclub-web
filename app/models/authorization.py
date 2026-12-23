import uuid

from sqlalchemy import ForeignKey, Integer, String, Uuid
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base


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

    user_uuid: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("identity_users.user_uuid"),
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
