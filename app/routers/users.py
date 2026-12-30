from typing import List

from fastapi import APIRouter, Cookie, Depends, HTTPException, Request, Response
from fastapi.responses import RedirectResponse
from sqlalchemy import delete, or_, select
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session
from starlette.responses import JSONResponse

from app import logger, templates
from app.core import app_config
from app.database.session import get_db
from app.dependencies.user import UserLoginForm, UserRegisterForm
from app.functions import (
    create_user_session, get_current_admin, get_current_user, registration_user_exist, sys_hash_password,
    verify_password,
)
from app.functions.user_services import (
    get_optional_session,
    get_optional_user,
)
from app.models import (Roles, UserRoles, UserSession, Users)
from app.models.enums import UserStatus
from app.schemas.notification import NotificationSchema, NotificationStatusSchema
from app.services import AppError
from app.services.exceptions import ResourceUnderConstructionError

router_user = APIRouter(
    tags=["User"],
)

router_notification = APIRouter(
    prefix="/notification",
    tags=["Event", "User"],
)


@router_user.get("/auth/session")
async def check_session(request: Request, db: Session = Depends(get_db)):
    session_id = request.cookies.get("session_id")

    if not session_id:
        return {"authenticated": False}

    session = db.query(UserSession).filter(
        UserSession.session_id == session_id,
    ).first()

    return {"authenticated": session is not None}


@router_user.post("/api/login")
def login(request: Request, login_form: UserLoginForm, db: Session = Depends(get_db)):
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

    form_identity = login_form.identity.lower().replace(" ", "")

    try:
        user = db.scalar(
            select(Users)
            .where(
                or_(
                    Users.username == form_identity,
                    Users.email == form_identity,
                ),
            ),
        )
    except (SQLAlchemyError, AppError):
        raise HTTPException(
            status_code=500,
            detail="Internal server error",
        )

    if not user:
        raise HTTPException(
            status_code=401,
            detail="Invalid credentials",
        )

    if user.status != UserStatus.ACTIVE:
        raise HTTPException(
            status_code=403,
            detail="This account has been suspended",
        )

    if verify_password(login_form.password, user.password_hash):
        db_user_session = create_user_session(user)

        db.add(db_user_session)
        db.commit()

        logger.info(
            f"UserLogger: User {user.username} was logged in. UUID: {user.user_uuid}",
        )

        # noinspection DuplicatedCode
        json_response = JSONResponse(
            content={"redirect_url": str(request.url_for("homepage"))},
            status_code=200,
        )
        json_response.set_cookie(
            key="session_id",
            value=db_user_session.session_id,
            httponly=True,
            secure=not app_config.debug,
            samesite="lax",
            max_age=60 * 60 * 24 * 30,
        )
        return json_response

    else:
        logger.warning(
            f"UserLogger: User {user.username} tried to login with wrong password. UUID: {user.user_uuid}",
        )
        raise HTTPException(
            status_code=401,
            detail="Password incorrect",
        )


@router_user.get("/login")
def page_login(request: Request, session=Depends(get_optional_session)):
    if session:
        redirect = request.url_for("homepage")
        return RedirectResponse(redirect, status_code=302)
    else:
        return templates.TemplateResponse(
            request=request,
            name="user/page.login.html",
        )


@router_user.post("/api/logout")
def logout(
    response: Response, request: Request, user_session: UserSession | None = Depends(get_optional_session),
    user: Users | None = Depends(get_optional_user), db: Session = Depends(get_db),
):
    response.delete_cookie("session_id")

    if user_session:
        try:
            stmt = delete(UserSession).where(UserSession.id == user_session.id)
            db.execute(stmt)
            db.commit()
        except SQLAlchemyError:
            db.rollback()
            logger.error(f"UserLogger: Cannot remove session with id: {user_session.id}")
    else:
        logger.info("UserLogger: Cannot find the session")

    if user:
        logger.info(
            f"UserLogger: User {user.username} was logged out. UUID: {user.user_uuid}",
        )

    json_response = JSONResponse(
        content={"redirect_url": str(request.url_for("homepage"))},
        status_code=200,
    )
    return json_response


# THIS IS DEBUG ONLY ROUTER. WILL NOT IMPLEMENT IN FUTURE
@router_user.get("/user/logout")
def page_logout(request: Request, user=Depends(get_optional_session)):
    return templates.TemplateResponse(
        request=request,
        name="user/user.logout.html",
        context={
            "logged_in": bool(user),
        },
    )


@router_user.post("/api/register")
def register(
    request: Request, usr: UserRegisterForm, session_id: str | None = Cookie(default=None),
    db: Session = Depends(get_db),
):
    if session_id:
        raise HTTPException(
            status_code=409,
            detail="You already have a session",
        )

    registration_user_exist(usr, db)

    if len(usr.password) < 8:
        raise HTTPException(
            status_code=400,
            detail="Password need at least 8 characters",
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

        default_role = db.scalar(
            select(Roles).where(Roles.name == "user"),
        )
        if default_role is None:
            raise RuntimeError("The RBAC user role is missing; run Alembic migrations.")
        db.add(UserRoles(user_uuid=user.user_uuid, role_id=default_role.id))

        user_session = create_user_session(user)

        db.add(user_session)
        db.commit()

        logger.info(
            f"UserLogger: {user.user_uuid} was created with username {user.username}",
        )

    except Exception as e:
        logger.error(f"UserLogger: Failed to create account for user {usr.username}")
        db.rollback()
        logger.exception(e)
        raise HTTPException(
            status_code=500,
        )

    # noinspection DuplicatedCode
    json_response = JSONResponse(
        content={"redirect_url": str(request.url_for("homepage"))},
        status_code=200,
    )
    json_response.set_cookie(
        key="session_id",
        value=user_session.session_id,
        httponly=True,
        secure=not app_config.debug,
        samesite="lax",
        max_age=60 * 60 * 24 * 30,
    )
    return json_response


@router_user.get("/register")
def page_register(request: Request, user: Session = Depends(get_optional_session)):
    if user:
        redirect = request.url_for("homepage")
        return RedirectResponse(url=redirect, status_code=303)

    return templates.TemplateResponse(
        request=request,
        name="user/page.register.html",
    )


@router_user.get("/profile/{user_uuid}")
def get_user_profile(user_uuid: str):
    """Current user information."""

    # Not yet implemented

    _ = user_uuid
    logger.info("Is not implemented service: 'user_profile'")
    return RedirectResponse(url="/not-found", status_code=404)


@router_user.get("/api/notification-read/all", response_model=List[NotificationSchema])
def read_all_notifications(_: Users = Depends(get_current_admin)):
    """Read all notification container from database."""

    return RedirectResponse(url="/not-found", status_code=404)

    # notifications_list = db.query(Notification).all()
    # return notifications_list


@router_notification.get("/get", response_model=List[NotificationSchema])
def read_notification():
    """Read all notification from database. Login required."""

    logger.info("Is not implemented service: 'read_notification'")
    return RedirectResponse(url="not-found", status_code=404)

    # notifications_statuses = db.scalars(
    #     select(NotificationStatuses)
    #     .filter(NotificationStatuses.user_id==user.id)
    #     .options(selectinload(Notification))
    #     .order_by(NotificationStatuses.notification.created_at)
    # ).all()
    #
    # if not notifications_statuses:
    #     raise HTTPException(
    #         status_code=404,
    #         detail="Cannot find any notification for this user"
    #     )
    #
    # fetched_notification = []
    #
    # for status in notifications_statuses:
    #     notification_content = status.notification
    #
    #     if notification_content.is_admin_only and not user_has_permission(
    #         user, "administration.access", db
    #     ):
    #         continue
    #
    #     fetched_notification.append(NotificationSchema(
    #         id=notification_content.id,
    #         level=notification_content.level,
    #         link=notification_content.link,
    #         message=notification_content.message,
    #         is_admin_only=notification_content.is_admin_only,
    #         created_at=notification_content.created_at,
    #         is_read=status.is_read,
    #     ))
    #
    # if not fetched_notification:
    #     raise HTTPException(
    #         status_code=404,
    #         detail="Cannot find any accessible notification for this user"
    #     )
    #
    # return fetched_notification


@router_notification.get("/{notification_id}/status", response_model=NotificationStatusSchema)
def get_notification_status(
    notification_id: str, user: Users = Depends(get_current_user), db: Session = Depends(get_db),
):
    """Get the read status of a specific notification for a user."""

    logger.info("Is not implemented service: 'get_notification_status'")
    return RedirectResponse(url="not-found", status_code=404)

    # mock_status = db.scalar(
    #     select(NotificationStatuses)
    #     .filter(
    #         NotificationStatuses.notification_id==notification_id,
    #         NotificationStatuses.user_id==user.user_id
    #     )
    # )
    #
    # if not mock_status:
    #     raise HTTPException(
    #         status_code=404,
    #         detail="Cannot find any notification for this user"
    #     )
    #
    # notification = db.scalar(
    #     select(Notification)
    #     .filter(Notification.id==notification_id)
    # )
    #
    # if not notification:
    #     raise HTTPException(
    #         status_code=404,
    #         detail="Cannot find related notification"
    #     )
    #
    # if notification.is_admin_only and not user_has_permission(
    #     user, "administration.access", db
    # ):
    #     raise HTTPException(
    #         status_code=403,
    #         detail="Forbidden request, you have no access",
    #     )
    #
    # return NotificationStatusSchema(
    #     id=mock_status.id,
    #     level=NotifyLevel.SYSTEM,
    #     is_admin_only=notification.is_admin_only,
    #     created_at=notification.created_at,
    #     is_read=mock_status.is_read
    # )


@router_notification.patch("/{notification_id}/read", response_model=NotificationSchema)
def mark_as_read(notification_id: str, user_id: int, db: Session = Depends(get_db)):
    """Mark a specific notification as read for the current user."""

    logger.info("Is not implemented service: 'mark_as_red'")
    return RedirectResponse(url="not-found", status_code=404)

    # Mocking update:
    # updated_notification = Notification(
    #     id=notification_id,
    #     level=NotifyLevel.SYSTEM,
    #     message="Server maintenance tonight.",
    #     link="/",
    #     is_admin_only=False,
    #     created_at=datetime.now()
    # )
    #
    # return updated_notification


@router_user.get("/profile")
def get_profile(request: Request):

    logger.info("Is not implemented service: 'get_profile'")
    raise ResourceUnderConstructionError()
