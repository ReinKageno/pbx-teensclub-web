from datetime import date, datetime, timedelta, timezone
import re
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, Request, status
from fastapi.responses import HTMLResponse
from sqlalchemy import delete, false, or_, select, update
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app import templates, logger
from app.database.session import get_db
from app.function import goal_calculator, sum_total_donation, query_donations
from app.function import sys_hash_password
from app.function import get_current_admin
from app.models import NotificationStatuses, Donation, Users, UserSession
from app.models.enums import GoalStatus, DonationStatus, DonationIO, UserStatus
from app.schemas.user import AdminUserUpdate
from app.services.exceptions import ResourceUnderConstructionError

router = APIRouter(
    prefix="/admin",
    tags=["Admin",],
)

TRANSACTION_PAGE_SIZE = 25
CHART_MONTHS = 12
TRANSACTION_FILTER_PATTERN = re.compile(
    r"#(?P<key>name|date|type|status|sort):\s*(?P<value>.*?)(?=\s+#(?:name|date|type|status|sort):|$)",
    re.IGNORECASE,
)
TRANSACTION_SORTS = {"newest", "oldest", "amount-high", "amount-low"}


def _monthly_income_expense_chart(db: Session, month_count: int = CHART_MONTHS):
    now = datetime.now(timezone.utc)
    current_month = now.year * 12 + now.month - 1
    month_keys = []
    for offset in range(month_count - 1, -1, -1):
        year, month_index = divmod(current_month - offset, 12)
        month_keys.append((year, month_index + 1))

    first_year, first_month = month_keys[0]
    start = datetime(first_year, first_month, 1, tzinfo=timezone.utc)
    next_year, next_month_index = divmod(current_month + 1, 12)
    end = datetime(next_year, next_month_index + 1, 1, tzinfo=timezone.utc)

    monthly_totals = {key: {"income": 0, "expense": 0} for key in month_keys}
    records = (
        db.query(Donation.created_at, Donation.io, Donation.amount)
        .filter(
            Donation.status != DonationStatus.CANCELLED,
            Donation.created_at >= start,
            Donation.created_at < end,
        )
        .all()
    )
    for created_at, donation_type, amount in records:
        key = (created_at.year, created_at.month)
        type_value = donation_type.value if hasattr(donation_type, "value") else donation_type
        if key in monthly_totals and type_value in monthly_totals[key]:
            monthly_totals[key][type_value] += amount or 0

    highest_total = max(
        (max(totals.values()) for totals in monthly_totals.values()),
        default=0,
    )
    chart_data = []
    for year, month in month_keys:
        totals = monthly_totals[(year, month)]
        chart_data.append({
            "label": datetime(year, month, 1).strftime("%b"),
            "income": totals["income"],
            "expense": totals["expense"],
            "income_percent": round(totals["income"] * 100 / highest_total) if highest_total else 0,
            "expense_percent": round(totals["expense"] * 100 / highest_total) if highest_total else 0,
        })
    return chart_data


def _filtered_donations(db: Session, q: str):
    query = db.query(Donation)
    filter_matches = list(TRANSACTION_FILTER_PATTERN.finditer(q))
    parsed_filters = {
        match.group("key").lower(): match.group("value").strip()
        for match in filter_matches
    }
    plain_query = TRANSACTION_FILTER_PATTERN.sub(" ", q).strip()
    errors = []
    for match in filter_matches:
        if not match.group("value").strip() and match.group("key").lower() != "sort":
            errors.append(f"Provide a value after #{match.group('key').lower()}:")
            query = query.filter(false())

    if plain_query:
        term = f"%{plain_query}%"
        search_conditions = [
            Donation.description.ilike(term),
            Donation.issuer.ilike(term),
            Donation.payment_method.ilike(term),
        ]
        id_search = plain_query.upper().removeprefix("#TRX-")
        if id_search.isdigit():
            search_conditions.append(Donation.inx == int(id_search))
        query = query.filter(or_(*search_conditions))

    name = parsed_filters.get("name", "")
    if name:
        query = query.filter(Donation.issuer.ilike(f"%{name}%"))

    donation_type = parsed_filters.get("type", "").lower()
    if donation_type:
        if donation_type in {item.value for item in DonationIO}:
            query = query.filter(Donation.io == DonationIO(donation_type))
        else:
            errors.append("Use income or expense for #type.")
            query = query.filter(false())

    donation_status = parsed_filters.get("status", "").lower()
    if donation_status:
        if donation_status in {item.value for item in DonationStatus}:
            query = query.filter(Donation.status == DonationStatus(donation_status))
        else:
            errors.append("Use pending, confirmed, or cancelled for #status.")
            query = query.filter(false())

    date_filter = parsed_filters.get("date", "")
    if date_filter:
        date_parts = re.split(r"\s+-\s+", date_filter, maxsplit=1)
        try:
            start_date = date.fromisoformat(date_parts[0])
            end_date = date.fromisoformat(date_parts[1]) if len(date_parts) == 2 else start_date
            if start_date.isoformat() != date_parts[0] or (len(date_parts) == 2 and end_date.isoformat() != date_parts[1]):
                raise ValueError
            if end_date < start_date:
                raise ValueError
            start_at = datetime(start_date.year, start_date.month, start_date.day, tzinfo=timezone.utc)
            end_at = datetime(end_date.year, end_date.month, end_date.day, tzinfo=timezone.utc) + timedelta(days=1)
            query = query.filter(Donation.created_at >= start_at, Donation.created_at < end_at)
        except ValueError:
            errors.append("Use #date: YYYY-MM-DD or #date: YYYY-MM-DD - YYYY-MM-DD.")
            query = query.filter(false())

    sort = parsed_filters.get("sort", "newest").lower()
    if sort not in TRANSACTION_SORTS:
        errors.append("Use newest, oldest, amount-high, or amount-low for #sort.")
        sort = "newest"

    return query, sort, errors


def _order_donations(query, sort: str):
    if sort == "oldest":
        return query.order_by(Donation.created_at.asc(), Donation.inx.asc())
    if sort == "amount-high":
        return query.order_by(Donation.amount.desc(), Donation.inx.desc())
    if sort == "amount-low":
        return query.order_by(Donation.amount.asc(), Donation.inx.asc())
    return query.order_by(Donation.created_at.desc(), Donation.inx.desc())


def _linked_issuer_donations(donations: list[Donation]) -> set[int]:
    """Return donations linked to an account by server-assigned ID."""
    return {
        donation.inx
        for donation in donations
        if donation.issuer_user_id
    }


def _modified_by_usernames(
    db: Session,
    donations: list[Donation],
) -> tuple[dict[int, str], set[int]]:
    """Resolve modifier IDs for dashboard display without changing stored values."""
    candidate_ids = set()
    legacy_id_donations = set()
    for donation in donations:
        if donation.last_modified_by_user_id:
            try:
                candidate_ids.add(UUID(donation.last_modified_by_user_id))
            except (ValueError, TypeError, AttributeError):
                continue
        elif donation.last_modified_by:
            try:
                modifier_id = UUID(donation.last_modified_by)
            except (ValueError, TypeError, AttributeError):
                continue
            candidate_ids.add(modifier_id)
            legacy_id_donations.add(donation.inx)

    usernames = {
        user_id: username
        for user_id, username in db.query(Users.user_id, Users.username)
        .filter(Users.user_id.in_(candidate_ids))
        .all()
    } if candidate_ids else {}

    labels = {}
    registered_user_donations = set()
    for donation in donations:
        modifier_id = donation.last_modified_by_user_id
        if modifier_id:
            try:
                modifier_id = UUID(modifier_id)
            except (ValueError, TypeError, AttributeError):
                modifier_id = None
            username = usernames.get(modifier_id) if modifier_id else None
            labels[donation.inx] = username or "Unknown user"
            if username:
                registered_user_donations.add(donation.inx)
        elif donation.inx in legacy_id_donations:
            username = usernames.get(UUID(donation.last_modified_by))
            labels[donation.inx] = username or "Unknown user"
            if username:
                registered_user_donations.add(donation.inx)
        else:
            labels[donation.inx] = donation.last_modified_by or "System"
    return labels, registered_user_donations


@router.get("/dashboard", tags=['Dashboard'])
def dashboard(request: Request, user: Users = Depends(get_current_admin), db: Session = Depends(get_db)):
    donations_error = False

    try:
        donations = query_donations(db=db)  # Fetch recent donations from the database
    except Exception:
        logger.exception("Failed to fetch dashboard donations.")
        donations = []
        donations_error = True

    try:
        chart_data = _monthly_income_expense_chart(db)
    except Exception:
        logger.exception("Failed to build dashboard income and expense chart.")
        chart_data = []

    modified_by_usernames = {}
    modified_by_registered_users = set()
    try:
        linked_issuer_donations = _linked_issuer_donations(donations)
        modified_by_usernames, modified_by_registered_users = _modified_by_usernames(db, donations)

        total_incomes, total_expenses, balance = sum_total_donation(db)

        summary = {
            "total_income": total_incomes,
            "total_expenses": total_expenses,
            "balance": balance,
            "confirmed_donations": None,
        }

    except:
        logger.exception("Failed to fetch total amount of donations.")
        linked_issuer_donations = set()
        total_incomes = total_expenses = balance = -1
        summary = {}

    return templates.TemplateResponse(
        request=request,
        name="dashboard/dashboard.html",
        context={
            "summary": summary,
            "donations": donations,
            "modified_by_usernames": modified_by_usernames,
            "modified_by_registered_users": modified_by_registered_users,
            "linked_issuer_donations": linked_issuer_donations,
            "donations_error": donations_error,
            "current_user": {"display_name": user.username, "role": "Administrator"},
            "chart_data": chart_data,
            "expense_categories": [],  # Optional
            "activities": [],  # Optional
            "current_year": 2026,
        },
    )


@router.get("/dashboard/donations", response_class=HTMLResponse, tags=['Dashboard'])
def dashboard_donations(
    request: Request,
    q: str = Query(default="", max_length=300),
    user: Users = Depends(get_current_admin),
    db: Session = Depends(get_db),
):
    donations_error = False
    try:
        query, sort, filter_errors = _filtered_donations(db, q)
        total_donations = query.order_by(None).count()
        donations = (
            _order_donations(query, sort)
            .limit(TRANSACTION_PAGE_SIZE)
            .all()
        )
        modified_by_usernames, modified_by_registered_users = _modified_by_usernames(db, donations)
        linked_issuer_donations = _linked_issuer_donations(donations)
    except Exception:
        logger.exception("Failed to process dashboard donations.")
        donations = []
        modified_by_usernames = {}
        modified_by_registered_users = set()
        linked_issuer_donations = set()
        total_donations = 0
        filter_errors = []
        donations_error = True

    context = {
        "donations": donations,
        "modified_by_usernames": modified_by_usernames,
        "modified_by_registered_users": modified_by_registered_users,
        "linked_issuer_donations": linked_issuer_donations,
        "total_donations": total_donations,
        "has_more_donations": total_donations > len(donations),
        "donations_error": donations_error,
        "current_user": {"display_name": user.username, "role": "Administrator"},
        "q": q,
        "filter_errors": filter_errors,
    }
    return templates.TemplateResponse(
        request=request,
        name="dashboard/donations.html",
        context=context,
    )


@router.get("/dashboard/donations/more", response_class=HTMLResponse, tags=['Dashboard'])
def dashboard_donations_more(
    request: Request,
    offset: int = Query(default=50, ge=0),
    q: str = Query(default="", max_length=300),
    _: Users = Depends(get_current_admin),
    db: Session = Depends(get_db),
):
    query, sort, _ = _filtered_donations(db, q)
    donations = (
        _order_donations(query, sort)
        .offset(offset)
        .limit(TRANSACTION_PAGE_SIZE + 1)
        .all()
    )
    modified_by_usernames, modified_by_registered_users = _modified_by_usernames(
        db,
        donations[:TRANSACTION_PAGE_SIZE],
    )
    has_more = len(donations) > TRANSACTION_PAGE_SIZE
    response = templates.TemplateResponse(
        request=request,
        name="dashboard/_donation_rows.html",
        context={
            "donations": donations[:TRANSACTION_PAGE_SIZE],
            "modified_by_usernames": modified_by_usernames,
            "modified_by_registered_users": modified_by_registered_users,
            "linked_issuer_donation": _linked_issuer_donations(donations[:TRANSACTION_PAGE_SIZE]),
        },
    )
    response.headers["X-Has-More"] = "true" if has_more else "false"
    return response


@router.get("/dashboard/goals", tags=['Dashboard'])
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

    return templates.TemplateResponse(
        request=request,
        name="dashboard/goals.html",
        context={
            "current_user": {"display_name": user.username, "role": "Administrator"},
            "current_year": datetime.now(timezone.utc).year,
            "current_goal": active_goals[0] if active_goals else None,
            "secondary_goals": active_goals[1:],
            "history_goals": history_goals,
        },
    )


def _get_managed_user(user_uuid: str, db: Session) -> Users:
    user = db.scalar(select(Users).where(Users.user_id == user_uuid))
    if user is None:
        raise HTTPException(status_code=404, detail="User not found")
    return user


@router.get("/users", response_class=HTMLResponse, tags=["User"])
def users_page(
    request: Request,
    q: str = Query(default="", max_length=100),
    admin: UserSession = Depends(get_current_admin),
    db: Session = Depends(get_db),
):
    query = db.query(Users)
    if q.strip():
        term = f"%{q.strip()}%"
        query = query.filter(or_(
            Users.username.ilike(term),
            Users.display_name.ilike(term),
            Users.email.ilike(term),
        ))
    users = query.order_by(Users.created_at.desc()).limit(100).all()
    return templates.TemplateResponse(
        request=request,
        name="dashboard/users.html",
        context={
            "users": users,
            "q": q,
            "current_user": {
                "display_name": admin.username,
                "role": "Administrator",
                "user_id": admin.user_id,
            },
            "current_year": datetime.now(timezone.utc).year,
        },
    )


@router.patch("/users/{user_uuid}", tags=["User"])
def update_user(
    user_uuid: str,
    changes: AdminUserUpdate,
    admin: Users = Depends(get_current_admin),
    db: Session = Depends(get_db),
):
    user = _get_managed_user(user_uuid, db)
    updates = changes.model_dump(exclude_unset=True, exclude_none=True)
    if not updates:
        raise HTTPException(status_code=422, detail="Provide at least one field to update")

    if updates.get("status") == UserStatus.SUSPENDED and user.user_id == admin.user_id:
        raise HTTPException(status_code=409, detail="You cannot suspend your own administrator account")

    username = updates.get("username")
    if username is not None:
        if not username:
            raise HTTPException(status_code=422, detail="Username cannot be blank")
        duplicate = db.scalar(select(Users.user_id).where(
            Users.username == username,
            Users.user_id != user.user_id,
        ))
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

    return {
        "user_id": user.user_id,
        "username": user.username,
        "display_name": user.display_name,
        "status": user.status,
    }


@router.delete("/users/{user_uuid}", status_code=status.HTTP_204_NO_CONTENT, tags=["User"])
def delete_user(
    user_uuid: str,
    admin: Users = Depends(get_current_admin),
    db: Session = Depends(get_db),
):
    user = _get_managed_user(user_uuid, db)
    if user.user_id == admin.user_id:
        raise HTTPException(status_code=409, detail="You cannot delete your own administrator account")

    try:
        # Preserve financial history while removing links to the deleted account.
        db.execute(update(Donation).where(
            Donation.issuer_user_id == user.user_id,
        ).values(issuer_user_id=None))
        db.execute(update(Donation).where(
            Donation.last_modified_by_user_id == user.user_id,
        ).values(last_modified_by_user_id=None))
        db.execute(delete(NotificationStatuses).where(NotificationStatuses.user_id == user.id))
        db.execute(delete(UserSession).where(UserSession.user_id == user.id))
        db.delete(user)
        db.commit()
    except SQLAlchemyError:
        db.rollback()
        logger.exception("Failed to delete user %s", user_uuid)
        raise HTTPException(status_code=500, detail="Unable to delete user") from None


@router.get("/dashboard/report", tags=['Dashboard'])
def page_community(request: Request):
    logger.info("'dashboard/report' page is unvailable")
    raise ResourceUnderConstructionError()


@router.get("/dashboard/settings", tags=['Dashboard'])
def page_community(request: Request):
    logger.info("'dashboard/settings' page is unvailable")
    raise ResourceUnderConstructionError()
