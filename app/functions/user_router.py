from pathlib import Path

from fastapi import Depends, HTTPException
from sqlalchemy import or_, select
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app import logger
from app.core import app_config
from app.database import get_db
from app.dependencies.user import UserLoginForm, UserRegisterForm
from app.functions import (
    create_user_session,
    registration_user_exist,
    sys_hash_password,
    verify_password,
)
from app.models import Roles, UserRoles, UserSession, Users
from app.models.enums import UserStatus
from app.models.users import UserProfile
from app.services import AppError


def _login_identity_check(login_form: UserLoginForm):
    if not login_form.identity:
        raise HTTPException(
            status_code=411,
            detail="Username or email cannot be empty",
        )

    if not login_form.password:
        raise HTTPException(
            status_code=411,
            detail="Password cannot be empty",
        )

    if len(login_form.identity) > 50:
        raise HTTPException(
            status_code=400,
            detail="Username or email cannot be more than 50 characters",
        )


def _user_status_check(user: Users):
    if user.status != UserStatus.ACTIVE:
        raise HTTPException(
            status_code=403,
            detail="This account has been suspended",
        )


def _get_user(identity, db: Session = Depends(get_db)) -> Users | None:
    try:
        if app_config.login_email_only:
            return db.scalar(
                select(Users)
                .where(
                        Users.email == identity
                ),
            )
        else:
            return db.scalar(
                select(Users)
                .where(
                    or_(
                        Users.username == identity,
                        Users.email == identity,
                    ),
                ),
            )

    except (SQLAlchemyError, AppError) as e:
        raise HTTPException(
            status_code=500,
            detail="Internal server error",
        ) from e


def user_login(login_form: UserLoginForm, db: Session = Depends(get_db)) -> UserSession:
    _login_identity_check(login_form)

    form_identity = login_form.identity.lower().replace(" ", "")

    user = _get_user(form_identity, db)

    if not user:
        raise HTTPException(
            status_code=403,
            detail="User does not exist",
        )

    _user_status_check(user)

    if not verify_password(login_form.password, user.password_hash):
        logger.warning(
            f"UserLogger: User {user.username} tried to login with wrong password. UUID: {user.user_uuid}",
        )
        raise HTTPException(
            status_code=401,
            detail="Password incorrect",
        )

    try:
        db_user_session = create_user_session(user, db)

        db.commit()

        logger.info(
            f"UserLogger: User {user.username} was create a session. UUID: {user.user_uuid}",
        )

        return db_user_session

    except (SQLAlchemyError, AppError) as e:
        db.rollback()
        raise HTTPException(
            status_code=500,
            detail="Internal server error",
        ) from e


def register_user(usr: UserRegisterForm, db: Session) -> UserSession:
    registration_user_exist(usr, db)

    if len(usr.password) < 8:
        raise HTTPException(
            status_code=400,
            detail="Password need at least 8 characters",
        )

    if len(usr.username) > 50:
        raise HTTPException(
            status_code=400,
            detail="Username or email cannot be more than 50 characters",
        )

    try:
        user = Users(
            username=usr.username.lower().replace(" ", ""),
            email=usr.email.lower().replace(" ", ""),
            password_hash=sys_hash_password(usr.password),
            display_name=usr.display_name,
        )
        db.add(user)
        db.flush()
        db.add(UserProfile(user_uuid=user.user_uuid))

        default_role = db.scalar(select(Roles).where(Roles.name == "user"))
        if default_role is None:
            raise RuntimeError("The RBAC user role is missing; run Alembic migrations.")

        db.add(UserRoles(user_uuid=user.user_uuid, role_id=default_role.id))
        user_session = create_user_session(user, db)

        db.commit()

        logger.info(
            f"UserLogger: {user.user_uuid} was created with username {user.username}",
        )
        return user_session

    except Exception as e:
        db.rollback()
        logger.error(f"UserLogger: Failed to create account for user {usr.username}", e)
        raise HTTPException(status_code=500)


# //////////////////
# PERSONAL USER AREA
# //////////////////


def get_user_avatar(
    user: UserProfile | None,
) -> str:
    if user and user.avatar_key:
        avatar_path = (
            Path(__file__).resolve().parents[2]
            / app_config.user_resource_path
            / str(user.user_uuid)
            / user.avatar_key
        )

        if avatar_path.is_file():
            avatar_relative_path = Path(app_config.user_resource_path).relative_to(
                "resources/static"
            )
            return (
                f"/static/{avatar_relative_path.as_posix()}"
                f"/{user.user_uuid}/{user.avatar_key}"
            )
        else:
            logger.warning(
                "UserLogger: User has set avatar but server couldn't reach the file."
            )

    return app_config.DEFAULT_AVATAR
