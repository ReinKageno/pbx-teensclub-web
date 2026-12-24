import re
from datetime import date, datetime, timedelta, timezone
from uuid import UUID

from sqlalchemy import ColumnElement, false, or_
from sqlalchemy.orm import Session

from app.models import Donation, Users
from app.models.enums import DonationIO, DonationStatus
from app.services.logger import logger_request

TRANSACTION_PAGE_SIZE      = 25
CHART_MONTHS               = 12
TRANSACTION_FILTER_PATTERN = re.compile(
    r"#(?P<key>name|date|type|status|sort):\s*(?P<value>.*?)(?=\s+#(?:name|date|type|status|sort):|$)",
    re.IGNORECASE,
)
TRANSACTION_SORTS          = {"newest", "oldest", "amount-high", "amount-low"}


def monthly_income_expense_chart(db: Session, month_count: int = CHART_MONTHS):
    now           = datetime.now(timezone.utc)
    current_month = now.year * 12 + now.month - 1
    month_keys    = []
    for offset in range(month_count - 1, -1, -1):
        year, month_index = divmod(current_month - offset, 12)
        month_keys.append((year, month_index + 1))

    first_year, first_month     = month_keys[0]
    start                       = datetime(first_year, first_month, 1, tzinfo=timezone.utc)
    next_year, next_month_index = divmod(current_month + 1, 12)
    end                         = datetime(next_year, next_month_index + 1, 1, tzinfo=timezone.utc)

    monthly_totals = {key: {"income": 0, "expense": 0} for key in month_keys}
    records        = (
        db.query(Donation.created_at, Donation.io, Donation.amount)
        .filter(
            Donation.status != DonationStatus.CANCELLED,
            Donation.created_at >= start,
            Donation.created_at < end,
        )
        .all()
    )
    for created_at, donation_type, amount in records:
        key        = (created_at.year, created_at.month)
        type_value = donation_type.value if hasattr(donation_type, "value") else donation_type
        if key in monthly_totals and type_value in monthly_totals[key]:
            monthly_totals[key][type_value] += amount or 0

    highest_total = max(
        (max(totals.values()) for totals in monthly_totals.values()),
        default=0,
    )
    chart_data    = []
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


def filtered_donations(db: Session, q: str):
    query          = db.query(Donation)
    filter_matches = list(TRANSACTION_FILTER_PATTERN.finditer(q))
    parsed_filters = {
        match.group("key").lower(): match.group("value").strip()
        for match in filter_matches
    }
    plain_query    = TRANSACTION_FILTER_PATTERN.sub(" ", q).strip()
    errors         = []
    for match in filter_matches:
        if not match.group("value").strip() and match.group("key").lower() != "sort":
            errors.append(f"Provide a value after #{match.group('key').lower()}:")
            query = query.filter(false())

    if plain_query:
        term                                         = f"%{plain_query}%"
        search_conditions: list[ColumnElement[bool]] = [
            Donation.description.ilike(term),
            Donation.reporter.ilike(term),
            Donation.payment_method.ilike(term),
            Donation.handler.ilike(term),
        ]
        id_search                                    = plain_query.upper().removeprefix("#TRX-")
        if id_search.isdigit():
            search_conditions.append(Donation.inx == int(id_search))
        query = query.filter(or_(*search_conditions))

    name = parsed_filters.get("name", "")
    if name:
        query = query.filter(Donation.reporter.ilike(f"%{name}%"))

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
            end_date   = date.fromisoformat(date_parts[1]) if len(date_parts) == 2 else start_date
            if start_date.isoformat() != date_parts[0] or (
                    len(date_parts) == 2 and end_date.isoformat() != date_parts[1]):
                raise ValueError
            if end_date < start_date:
                raise ValueError
            start_at = datetime(start_date.year, start_date.month, start_date.day, tzinfo=timezone.utc)
            end_at   = (
                datetime(end_date.year, end_date.month, end_date.day, tzinfo=timezone.utc) +
                timedelta(days=1,)
            )

            query    = query.filter(Donation.created_at >= start_at, Donation.created_at < end_at)
        except (ValueError, OverflowError):
            errors.append("Use #date: YYYY-MM-DD or #date: YYYY-MM-DD - YYYY-MM-DD.")
            query = query.filter(false())

    sort = parsed_filters.get("sort", "newest").lower()
    if sort not in TRANSACTION_SORTS:
        errors.append("Use newest, oldest, amount-high, or amount-low for #sort.")
        sort = "newest"

    if not query:
        logger_request.debug("No donation matches the query.")

    return query, sort, errors


def order_donations(query, sort: str):
    if not query:
        logger_request.debug("No query to be filtered.")
    if sort == "oldest":
        return query.order_by(Donation.created_at.asc(), Donation.inx.asc())
    if sort == "amount-high":
        return query.order_by(Donation.amount.desc(), Donation.inx.desc())
    if sort == "amount-low":
        return query.order_by(Donation.amount.asc(), Donation.inx.asc())
    return query.order_by(Donation.created_at.desc(), Donation.inx.desc())


def linked_reporter_donations(donations: list[Donation]) -> set[int]:
    """Return donations linked to an account by server-assigned ID."""
    return {
        donation.inx
        for donation in donations
        if donation.reporter_uuid
    }


def modified_by_usernames(
    db: Session,
    donations: list[Donation],
) -> tuple[dict[int, str], set[int]]:
    """Resolve modifier IDs for dashboard display without changing stored values."""
    candidate_ids       = set()
    legacy_id_donations = set()
    for donation in donations:
        if donation.last_modified_by_uuid:
            try:
                candidate_ids.add(donation.last_modified_by_uuid)
            except (ValueError, TypeError, AttributeError):
                continue
        elif donation.last_modified_by:
            try:
                modifier_id = UUID(donation.last_modified_by)
            except (ValueError, TypeError, AttributeError):
                continue
            candidate_ids.add(modifier_id)
            legacy_id_donations.add(donation.inx)

    usernames = (
        {
            user_uuid: username
            for user_uuid, username in db.query(Users.user_uuid, Users.username)
        .filter(Users.user_uuid.in_(candidate_ids))
        .all()
        } if candidate_ids else {}
    )

    labels                    = {}
    registered_user_donations = set()
    for donation in donations:
        modifier_id = donation.last_modified_by_uuid
        if modifier_id:
            try:
                modifier_id = modifier_id
            except (ValueError, TypeError, AttributeError):
                modifier_id = None
            username             = usernames.get(modifier_id) if modifier_id else None
            labels[donation.inx] = username or "Unknown user"
            if username:
                registered_user_donations.add(donation.inx)
        elif donation.inx in legacy_id_donations:
            username             = usernames.get(UUID(donation.last_modified_by))
            labels[donation.inx] = username or "Unknown user"
            if username:
                registered_user_donations.add(donation.inx)
        else:
            labels[donation.inx] = donation.last_modified_by or "System"
    return labels, registered_user_donations
