from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session
from starlette.requests import Request

from app import templates
from app.database import get_db

router_ud = APIRouter(
    tags=["User", "Donation"],
)


@router_ud.get("/user/donation")
def user_donation_page(
    request: Request,
    db: Session = Depends(get_db)
):
    return templates.TemplateResponse(
        "user_profile.html",
    )