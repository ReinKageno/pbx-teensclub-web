from datetime import datetime, timezone
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, Request, Response, status
from fastapi.responses import HTMLResponse
from sqlalchemy import delete, or_, select, update
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app import logger, templates
from app.core import app_config
from app.database.session import get_db
from app.functions import (
    apply_auth_jitter, get_current_admin, get_current_user, get_optional_user, goal_calculator,
    query_donations, sum_total_donation, sys_hash_password,
)
from app.functions.donation_filter import (
    TRANSACTION_PAGE_SIZE,
    filtered_donations,
    linked_reporter_donations,
    modified_by_usernames,
    monthly_income_expense_chart,
    order_donations,
)
from app.functions.user_services import get_user_role_name
from app.models import (Donation, NotificationStatuses, UserRoles, UserSession, Users)
from app.models.enums import GoalStatus, UserStatus
from app.models.users import UserOracleCode
from app.schemas.user import AdminUserUpdate, RequestOracleCode
from app.services.exceptions import (AppError, DonationProcessingError, ResourceUnderConstructionError)

router = APIRouter(
    prefix="/admin",
    tags=["Admin", ],
)


@router.get("/dashboard", tags=['Dashboard'])
def admin_dashboard(
    request: Request,
    user: Users = Depends(get_current_admin),
    db: Session = Depends(get_db),
):
    donations_error = False

    try:
        donations = query_donations(db=db)  # Fetch recent donations from the database
    except AppError:
        logger.exception("Failed to fetch dashboard donations.")
        donations = []
        donations_error = True

    try:
        chart_data = monthly_income_expense_chart(db)
    except AppError:
        logger.exception("Failed to build dashboard income and expense chart.")
        chart_data = []

    _modified_by_usernames = {}
    modified_by_registered_users = set()
    total_incomes = total_expenses = balance = -1
    try:
        _linked_reporter_donations = linked_reporter_donations(
            donations[:TRANSACTION_PAGE_SIZE],
        )
        _modified_by_usernames, modified_by_registered_users = modified_by_usernames(
            db,
            donations,
        )

        total_incomes, total_expenses, balance = sum_total_donation(db)

    except AppError:
        logger.exception("Failed to fetch total amount of donations.")
        _linked_reporter_donations = set()

    finally:
        summary = {
            "total_income": total_incomes,
            "total_expenses": total_expenses,
            "balance": balance,
            "confirmed_donations": None,
        }

    context = {
        "summary": summary,
        "donations": donations,
        "modified_by_usernames": _modified_by_usernames,
        "modified_by_registered_users": modified_by_registered_users,
        "linked_reporter_donations": _linked_reporter_donations,
        "donations_error": donations_error,
        "current_user": {"display_name": user.username, "role": "Administrator"},
        "chart_data": chart_data,
        "expense_categories": [],  # Optional
        "activities": [],  # Optional
        "current_year": 2026,
    }
    return templates.TemplateResponse(
        request=request,
        name="dashboard/dashboard_admin.index.html",
        context=context,
    )


@router.get("/donations", response_class=HTMLResponse, tags=['Dashboard'])
def dashboard_donations(
    request: Request,
    q: str = Query(default="", max_length=300),
    user: Users = Depends(get_current_admin),
    db: Session = Depends(get_db),
):
    donations_error = False
    try:
        query, sort, filter_errors = filtered_donations(db, q)
        total_donations = query.order_by(None).count()
        donations = (
            order_donations(query, sort)
            .limit(TRANSACTION_PAGE_SIZE)
            .all()
        )
        _modified_by_usernames, modified_by_registered_users = modified_by_usernames(
            db,
            donations,
        )
        _linked_reporter_donations = linked_reporter_donations(
            donations[:TRANSACTION_PAGE_SIZE],
        )
    except DonationProcessingError:
        logger.exception("Failed to process dashboard donations.")
        donations = []
        _modified_by_usernames = {}
        modified_by_registered_users = set()
        _linked_reporter_donations = set()
        total_donations = 0
        filter_errors = []
        donations_error = True

    context = {
        "donations": donations,
        "modified_by_usernames": _modified_by_usernames,
        "modified_by_registered_users": modified_by_registered_users,
        "linked_reporter_donations": _linked_reporter_donations,
        "total_donations": total_donations,
        "has_more_donations": total_donations > len(donations),
        "donations_error": donations_error,
        "current_user": {"display_name": user.username, "role": "Administrator"},
        "q": q,
        "filter_errors": filter_errors,
    }
    return templates.TemplateResponse(
        request=request,
        name="dashboard/dashboard_admin.donations.html",
        context=context,
    )


@router.get("/donations/more", response_class=HTMLResponse, tags=['Dashboard'])
def dashboard_donations_more(
    request: Request,
    offset: int = Query(default=50, ge=0),
    q: str = Query(default="", max_length=300),
    _: Users = Depends(get_current_admin),
    db: Session = Depends(get_db),
):
    query, sort, _ = filtered_donations(db, q)
    donations = (
        order_donations(query, sort)
        .offset(offset)
        .limit(TRANSACTION_PAGE_SIZE + 1)
        .all()
    )
    _modified_by_usernames, modified_by_registered_users = modified_by_usernames(
        db,
        donations[:TRANSACTION_PAGE_SIZE],
    )
    has_more = len(donations) > TRANSACTION_PAGE_SIZE

    context = {
        "donations": donations[:TRANSACTION_PAGE_SIZE],
        "modified_by_usernames": _modified_by_usernames,
        "modified_by_registered_users": modified_by_registered_users,
        "linked_reporter_donations": linked_reporter_donations(
            donations[:TRANSACTION_PAGE_SIZE],
        ),
    }
    response = templates.TemplateResponse(
        request=request,
        name="dashboard/_dashboard_admin.donation_rows.html",
        context=context,
    )
    response.headers["X-Has-More"] = "true" if has_more else "false"
    return response


@router.get("/goals", tags=['Dashboard'])
def dashboard_goals(
    request: Request,
    user: Users = Depends(get_current_admin),
    db: Session = Depends(get_db),
):
    goals = goal_calculator(db, extract_history=True)
    active_goals = sorted(
        (goal for goal in goals if goal["status"] == GoalStatus.ACTIVE),
        key=lambda goal: (goal["start_date"], goal["created_at"], goal["id"]),
    )
    history_goals = sorted(
        (goal for goal in goals if goal["status"] == GoalStatus.FINISHED),
        key=lambda goal: (goal["end_date"] or goal["start_date"], goal["id"]),
        reverse=True,
    )
    upcoming_goals = sorted(
        (goal for goal in goals if goal["status"] == GoalStatus.UPCOMING),
        key=lambda goal: (goal["start_date"], goal["id"]),
    )

    context = {
        "current_user": {"display_name": user.username, "role": "Administrator"},
        "current_year": datetime.now(timezone.utc).year,
        "current_goal": active_goals[0] if active_goals else None,
        "secondary_goals": active_goals[1:],
        "history_goals": history_goals,
        "upcoming_goals": upcoming_goals,
    }
    return templates.TemplateResponse(
        request=request,
        name="dashboard/dashboard_admin.goals.html",
        context=context,
    )


def _get_managed_user(user_uuid: UUID, db: Session) -> Users:
    user = db.scalar(select(Users).where(Users.user_uuid == user_uuid))
    if user is None:
        logger.debug("User not found", user)
        raise HTTPException(status_code=404, detail="User not found")
    return user


@router.get("/users", response_class=HTMLResponse, tags=["User"])
def dashboard_users(
    request: Request,
    q: str = Query(default="", max_length=100),
    admin: Users = Depends(get_current_admin),
    db: Session = Depends(get_db),
):
    query = db.query(Users)
    if q.strip():
        term = f"%{q.strip()}%"
        query = query.filter(
            or_(
                Users.username.ilike(term),
                Users.display_name.ilike(term),
                Users.email.ilike(term),
            ),
        )
    users = query.order_by(Users.created_at.desc()).limit(100).all()

    role = get_user_role_name(admin, db)
    if not role:
        raise HTTPException(status_code=403, detail="Forbidden")

    return templates.TemplateResponse(
        request=request,
        name="dashboard/dashboard_admin.users.html",
        context={
            "users": users,
            "q": q,
            "current_user": {
                "display_name": admin.username,
                "role": role.replace('_', ' ').title(),
                "user_id": admin.user_uuid,
            },
            "current_year": datetime.now(timezone.utc).year,
        },
    )


@router.patch("/users/{user_uuid}", tags=["User"])
def update_user(
    user_uuid: UUID,
    changes: AdminUserUpdate,
    admin: Users = Depends(get_current_admin),
    db: Session = Depends(get_db),
):
    user = _get_managed_user(user_uuid, db)
    updates = changes.model_dump(exclude_unset=True, exclude_none=True)
    if not updates:
        raise HTTPException(
            status_code=422,
            detail="Provide at least one field to update",
        )

    if (
            updates.get("status", ) == UserStatus.SUSPENDED and
            user.user_uuid == admin.user_uuid
    ):
        raise HTTPException(
            status_code=409,
            detail="You cannot suspend your own administrator account",
        )

    username = updates.get("username")
    if username is not None:
        if not username:
            raise HTTPException(status_code=422, detail="Username cannot be blank")
        duplicate = db.scalar(
            select(Users.user_uuid).where(
                Users.username == username,
                Users.user_uuid != user.user_uuid,
            ),
        )
        if duplicate is not None:
            raise HTTPException(status_code=409, detail="Username is already used")

    display_name = updates.get("display_name")
    if display_name is not None and not display_name:
        raise HTTPException(status_code=422, detail="Display name cannot be blank")

    if "password" in updates:
        user.password_hash = sys_hash_password(updates.pop("password"))
    for field, value in updates.items():
        setattr(user, field, value)

    try:
        if user.status == UserStatus.SUSPENDED:
            # Suspending takes effect immediately, including for existing sessions.
            db.execute(delete(UserSession).where(UserSession.user_id == user.id))
        db.commit()
        db.refresh(user)
    except SQLAlchemyError:
        db.rollback()
        logger.exception("Failed to update user %s", user_uuid)
        raise HTTPException(status_code=500, detail="Unable to update user") from None

    response = {
        "user_id": user.user_uuid,
        "username": user.username,
        "display_name": user.display_name,
        "status": user.status,
    }
    return response


@router.delete(
    "/users/{user_uuid}",
    status_code=status.HTTP_204_NO_CONTENT,
    tags=["User"],
)
def delete_user(
    user_uuid: UUID,
    admin: Users = Depends(get_current_admin),
    db: Session = Depends(get_db),
):
    user = _get_managed_user(user_uuid, db)
    if user.user_uuid == admin.user_uuid:
        raise HTTPException(
            status_code=409,
            detail="You cannot delete your own administrator account",
        )

    try:
        # Preserve financial history while removing links to the deleted account.
        db.execute(
            update(Donation).where(
                Donation.reporter_uuid == user.user_uuid,
            ).values(reporter_uuid=None),
        )
        db.execute(
            update(Donation).where(
                Donation.last_modified_by_uuid == user.user_uuid,
            ).values(last_modified_by_uuid=None),
        )
        db.execute(
            delete(NotificationStatuses).where(NotificationStatuses.user_id == user.id),
        )
        db.execute(delete(UserSession).where(UserSession.user_id == user.id))
        db.execute(delete(UserRoles).where(UserRoles.user_uuid == user.user_uuid))
        db.delete(user)
        db.commit()
        logger.info(f"{admin.username} deleted user {user_uuid}")
    except SQLAlchemyError:
        db.rollback()
        logger.exception(f"Failed to delete user {user_uuid} by {admin.username}")
        raise AppError(detail="Unable to delete user") from None


@router.get("/dashboard/reports", tags=['Dashboard'])
def dashboard_reports(_: Request):
    raise ResourceUnderConstructionError()


@router.get("/settings", tags=['Dashboard'])
def admin_settings(_: Request):
    raise ResourceUnderConstructionError()


@router.post("/oracle-room/humanresource/recruit/administration", tags=['Oracle'])
async def oracle_recruit(
    request: RequestOracleCode,
    response: Response,
    user: Users = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    if not app_config.oracle_mode:
        raise HTTPException(
            status_code=403,
            detail="Access denied",
        )

    oracle_code = db.scalars(
        select(UserOracleCode)
        .where(UserOracleCode.user_uuid == user.user_uuid),
    ).first()

    if not oracle_code:
        logger.info(f"{user.username} has no oracle code")
        raise HTTPException(status_code=404, detail="User oracle code not found")

    if oracle_code.expires_at.replace(tzinfo=timezone.utc) < datetime.now(timezone.utc):
        db.delete(oracle_code)
        db.commit()

        logger.info(f"{user.username} has expired oracle code")
        raise HTTPException(status_code=404, detail="User oracle code expired")

    await apply_auth_jitter(0)

    if request.code == str(oracle_code.user_code.hex):
        # secrets.SystemRandom
        try:
            user_role = db.scalars(
                select(UserRoles)
                .where(UserRoles.user_uuid == user.user_uuid),
            ).first()

            if not user_role:
                logger.info(f"{user.username} has no user role")
                response.status_code = status.HTTP_404_NOT_FOUND
                raise HTTPException(status_code=404, detail="User role not found")

            if user.username == "kanade02":
                user_role.role_id = 1
                response.status_code = status.HTTP_202_ACCEPTED
                logger.info(
                    f"Reserved user {user.username} has found, creator is back.",
                )
            else:
                user_role.role_id = 2
                response.status_code = status.HTTP_202_ACCEPTED
            db.delete(oracle_code)
            db.commit()
        except SQLAlchemyError as SQLErr:
            db.rollback()
            logger.exception("Failed to update user role")
            raise HTTPException(
                status_code=500,
                detail="Failed to update user role",
            ) from SQLErr


@router.post("/oracle-room/get-code/generate", tags=['Oracle'])
def setup_oracle_code(
    response: Response, user: Users = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    if not app_config.oracle_mode:
        raise HTTPException(
            status_code=403,
            detail="Access denied",
        )

    try:
        current_code = db.scalars(
            select(UserOracleCode)
            .where(UserOracleCode.user_uuid == user.user_uuid),
        ).all()

        if current_code:
            db.delete(current_code)
            db.commit()
        else:
            pass
    except SQLAlchemyError as SQLErr:
        db.rollback()
        logger.exception("Failed to get current code for user", SQLErr)

    try:
        oracle_code = UserOracleCode(
            user_uuid=user.user_uuid,
        )

        db.add(oracle_code)
        db.commit()

        print(f"Oracle Code ADM-UR ({user.username}) " + oracle_code.user_code.hex)
        response.status_code = status.HTTP_201_CREATED

    except SQLAlchemyError as SQLErr:
        db.rollback()
        logger.exception("Failed to generate oracle code")
        raise HTTPException(
            status_code=500,
            detail="Failed to generate oracle code",
        ) from SQLErr
    finally:
        db.close()


@router.get("/oracle-room/get-code", tags=['Oracle'])
def oracle_code_page(request: Request, user: Users = Depends(get_optional_user)):
    if not app_config.oracle_mode:
        raise HTTPException(
            status_code=403,
            detail="Access denied",
        )

    return templates.TemplateResponse(
        request=request,
        name="oracle/code.html",
        context={
            'logged_in': bool(user),
        },
    )
