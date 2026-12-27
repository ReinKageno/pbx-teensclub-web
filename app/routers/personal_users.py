from fastapi import APIRouter, Depends, Query, Request
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app import templates
from app.database import get_db
from app.functions import get_current_user
from app.models.donations import Donation
from app.models.enums import DonationIO
from app.models.users import Users

router = APIRouter(tags=["User", "Page"])
RECEIPTS_PER_PAGE = 25


@router.get("/user/profile")
def personal_profile(
    request: Request,
    user: Users = Depends(get_current_user),
    db: Session = Depends(get_db),
    page: int = Query(default=1, ge=1),
):
    filters = (
        Donation.reporter_uuid == user.user_uuid,
        Donation.io == DonationIO.INCOME,
    )
    total = db.scalar(select(func.count()).select_from(Donation).where(*filters)) or 0
    total_pages = max(1, (total + RECEIPTS_PER_PAGE - 1) // RECEIPTS_PER_PAGE)
    page = min(page, total_pages)
    donations = db.scalars(
        select(Donation)
        .where(*filters)
        .order_by(Donation.created_at.desc(), Donation.inx.desc())
        .offset((page - 1) * RECEIPTS_PER_PAGE)
        .limit(RECEIPTS_PER_PAGE)
    ).all()
    return templates.TemplateResponse(
        request=request,
        name="user/user.profile.html",
        context={
            "profile": user,
            "donations": donations,
            "page": page,
            "total_pages": total_pages,
        },
    )
