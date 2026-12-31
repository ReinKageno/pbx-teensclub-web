import secrets
from datetime import datetime, timedelta, timezone

from fastapi import Cookie, Depends, HTTPException
from sqlalchemy import Sequence, select
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app.database.session import get_db
from app.dependencies.user import UserRegisterForm
from app.models import (
    Notification, NotificationStatuses, Permissions, RolePermissions, Roles, UserRoles, UserSession, Users,
)
from app.models.enums import UserStatus
from app.schemas.notification import NotificationCreate, NotificationSchema
from app.services.exceptions import AppError


def _to_utc(dt: datetime) -> datetime:
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


def get_optional_session(
    session_id: str | None = Cookie(default=None),
    db: Session = Depends(get_db),
) -> UserSession | None:
    if not session_id:
        return None

    db_session = db.scalar(
        select(UserSession).where(
            UserSession.session_id == session_id
        )
    )

    if not db_session:
        return None

    now = datetime.now(timezone.utc)

    if now >= _to_utc(db_session.expires_at):
        return None

    return db_session


def update_session_activity(
    db_session: UserSession | None = Depends(get_optional_session),
) -> None:
    if db_session is None:
        return

    db = Session.object_session(db_session)
    if not db:
        raise AppError(detail="Cannot process user session.")

    now = datetime.now(timezone.utc)

    db_session.expires_at = min(
        now + timedelta(days=7),
        _to_utc(db_session.max_expires_at),
    )
    db_session.last_active_at = now

    db.commit()


def get_optional_user(
    db_session: UserSession | None = Depends(get_optional_session),
    _: None = Depends(update_session_activity),
) -> Users | None:
    if db_session is None:
        return None

    db = Session.object_session(db_session)
    if not db:
        raise AppError(detail="Cannot process user session.")

    user = db.scalar(
        select(Users).where(
            Users.id == db_session.user_id
        )
    )
    if user is None or user.status != UserStatus.ACTIVE:
        return None

    return user


def get_current_user(
    user: Users | None = Depends(get_optional_user),
) -> Users:
    if user is None:
        raise HTTPException(
            status_code=401,
            detail="Authentication required",
        )

    return user


def user_has_permission(
    user: Users,
    permission_name: str,
    db: Session | None = None,
) -> bool:
    """Return whether this user receives a permission through any assigned role."""
    if db is None:
        db = Session.object_session(user)
    if db is None:
        return False

    permission_id = db.scalar(
        select(Permissions.id)
        .select_from(UserRoles)
        .join(RolePermissions, RolePermissions.role_id == UserRoles.role_id)
        .join(Permissions, Permissions.id == RolePermissions.permission_id)
        .where(
            UserRoles.user_uuid == user.user_uuid,
            Permissions.name == permission_name,
        )
        .limit(1)
    )
    return permission_id is not None


def require_permission(permission_name: str):
    def permission_dependency(
        user: Users = Depends(get_current_user),
        db: Session = Depends(get_db),
    ) -> Users:
        if not user_has_permission(user, permission_name, db):
            raise HTTPException(
                status_code=403,
                detail=f"Permission required: {permission_name}",
            )
        return user

    return permission_dependency


def get_current_admin(
    user: Users = Depends(require_permission("administration.access")),
) -> Users:
    return user


def create_user_session(
    user: Users,
    db: Session,
) -> UserSession:
    session_id = secrets.token_urlsafe(32)
    now = datetime.now(timezone.utc)

    try:
        session = UserSession(
            user_id=user.id,
            session_id=session_id,
            last_active_at=now,
            expires_at=now + timedelta(days=7),
            max_expires_at=now + timedelta(days=30),
        )

        db.add(session)
        db.flush()
        db.refresh(session)

        return session

    except SQLAlchemyError:
        db.rollback()
        raise HTTPException(
            status_code=500,
            detail="Internal server error, unable to commit session",
        )


def registration_user_exist(
    usr: UserRegisterForm,
    db: Session,
) -> bool:
    if usr.username.strip().casefold() in {"system", "anonymous"}:
        raise HTTPException(
            status_code=409,
            detail="This username is reserved",
        )

    user_mail_exists = db.scalar(
        select(Users.email).where(Users.email==usr.email)
    )

    if user_mail_exists:
        raise HTTPException(
            status_code=409,
            detail="Email is already used"
        )

    username_exists = db.scalar(
        select(Users.username).where(Users.username==usr.username)
    )

    if username_exists:
        raise HTTPException(
            status_code=409,
            detail="Username already exists"
        )

    return True


def create_notification(
    user: Users|Sequence[Users]|list[Users],
    notification: NotificationCreate,
    db: Session = Depends(get_db)
):
    new_notification = Notification(
        # announcement=notification.announcement,
        level=notification.level,
        message=notification.message,
        link=notification.link,
        is_admin_only=notification.is_admin_only,
    )
    
    users_to_notify = []

    # Notification recipient selection is not implemented yet.

    if not users_to_notify:
        raise HTTPException(
            status_code=404,
            detail="Cannot find any users to notify",
        )

    statuses_to_add = []

    for u in users_to_notify:
        status = NotificationStatuses(
            notification_id=new_notification.id,
            user_id=u.id,
        )
        statuses_to_add.append(status)
    
    db.add(new_notification)
    db.add_all(statuses_to_add)
    
    db.commit()
    db.refresh(new_notification)

    return NotificationSchema.model_validate(new_notification)


def get_user_role_name(
    user: Users,
    db: Session = Depends(get_db),
):
    return (
        db.scalar(
            select(Roles.name)
            .select_from(UserRoles)
            .join(Roles, Roles.id == UserRoles.role_id)
            .filter(UserRoles.user_uuid == user.user_uuid),
        )
    )
