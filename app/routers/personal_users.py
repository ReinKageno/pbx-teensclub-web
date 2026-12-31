import io
import uuid
import warnings
from pathlib import Path

from PIL import Image, UnidentifiedImageError
from fastapi import APIRouter, Depends, File, Form, HTTPException, Query, Request, UploadFile
from sqlalchemy import func, select
from sqlalchemy.orm import Session
from starlette.responses import RedirectResponse

from app import logger, templates
from app.core import app_config
from app.database import get_db
from app.functions import get_current_user
from app.functions.user_router import get_user_avatar
from app.models.donations import Donation
from app.models.enums import DonationIO
from app.models.users import UserProfile, Users

router = APIRouter(tags=["User", "Page"])


RECEIPTS_PER_PAGE = 25
MAX_AVATAR_UPLOAD_BYTES = 2 * 1024 * 1024
MAX_AVATAR_DIMENSION = 1024
AVATAR_DIRECTORY = Path(__file__).resolve().parents[2] / app_config.user_resource_path


def _profile_context(request, user, db, *, edit_mode: bool, page: int = 1):
    profile = db.get(UserProfile, user.user_uuid)
    donations = []
    total_pages = 1
    if not edit_mode:
        filters = (Donation.reporter_uuid == user.user_uuid, Donation.io == DonationIO.INCOME)
        total = db.scalar(select(func.count()).select_from(Donation).where(*filters)) or 0
        total_pages = max(1, (total + RECEIPTS_PER_PAGE - 1) // RECEIPTS_PER_PAGE)
        page = min(page, total_pages)
        donations = db.scalars(
            select(Donation).where(*filters)
            .order_by(Donation.created_at.desc(), Donation.inx.desc())
            .offset((page - 1) * RECEIPTS_PER_PAGE).limit(RECEIPTS_PER_PAGE)
        ).all()
    return templates.TemplateResponse(request=request, name="user/user.profile.html", context={
        "profile": user, "profile_bio": profile.bio if profile else None,
        "profile_avatar_url": get_user_avatar(profile), "donations": donations,
        "page": page, "total_pages": total_pages, "edit_mode": edit_mode,
    })


@router.get("/profile/edit")
def edit_personal_profile(request: Request, user: Users = Depends(get_current_user), db: Session = Depends(get_db)):
    return _profile_context(request, user, db, edit_mode=True)


@router.get("/profile")
def personal_profile(
    request: Request,
    user: Users = Depends(get_current_user),
    db: Session = Depends(get_db),
    page: int = Query(default=1, ge=1),
):
    return _profile_context(request, user, db, edit_mode=False, page=page)


@router.post("/profile/bio")
def update_profile_bio(
    bio: str = Form(default="", max_length=300),
    user: Users = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Create or update the authenticated user's profile bio."""
    clean_bio = bio.strip() or None
    profile = db.get(UserProfile, user.user_uuid)
    if profile is None:
        profile = UserProfile(user_uuid=user.user_uuid, bio=clean_bio)
        db.add(profile)
    else:
        profile.bio = clean_bio

    db.commit()
    return RedirectResponse(url="/profile", status_code=303)


@router.post("/profile/avatar")
async def update_profile_avatar(
    avatar: UploadFile = File(...),
    user: Users = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Store the authenticated user's PNG avatar, capped at 1024 pixels."""
    raw_image = await avatar.read(MAX_AVATAR_UPLOAD_BYTES + 1)
    await avatar.close()
    if len(raw_image) > MAX_AVATAR_UPLOAD_BYTES:
        raise HTTPException(status_code=413, detail="Avatar must be 2 MB or smaller")

    try:
        with warnings.catch_warnings():
            warnings.simplefilter("error", Image.DecompressionBombWarning)
            with Image.open(io.BytesIO(raw_image)) as image:
                if image.format != "PNG":
                    raise HTTPException(status_code=415, detail="Avatar must be a PNG image")
                image.verify()
            with Image.open(io.BytesIO(raw_image)) as image:
                image.thumbnail(
                    (MAX_AVATAR_DIMENSION, MAX_AVATAR_DIMENSION),
                    Image.Resampling.LANCZOS,
                )
                normalized = io.BytesIO()
                image.convert("RGBA").save(normalized, format="PNG", optimize=True)
                png_bytes = normalized.getvalue()
    except (UnidentifiedImageError, OSError, Image.DecompressionBombError,
            Image.DecompressionBombWarning) as error:
        raise HTTPException(status_code=400, detail="The uploaded file is not a valid image") from error

    if len(png_bytes) > MAX_AVATAR_UPLOAD_BYTES:
        raise HTTPException(status_code=413, detail="Processed avatar must be 2 MB or smaller")

    avatar_dir = AVATAR_DIRECTORY / str(user.user_uuid)
    avatar_dir.mkdir(parents=True, exist_ok=True)
    avatar_key = f"{uuid.uuid4()}.png"
    user_uuid = str(user.user_uuid)
    avatar_path = AVATAR_DIRECTORY / user_uuid / avatar_key
    avatar_path.write_bytes(png_bytes)

    try:
        profile = db.get(UserProfile, user.user_uuid)
        previous_key = profile.avatar_key if profile else None
        if profile is None:
            profile = UserProfile(user_uuid=user.user_uuid, avatar_key=avatar_key)
            db.add(profile)
        else:
            profile.avatar_key = avatar_key

        db.commit()
    except Exception:
        try:
            db.rollback()
        except Exception:
            logger.exception("UserLogger: Failed to roll back avatar profile update")
        try:
            avatar_path.unlink(missing_ok=True)
        except OSError:
            logger.exception("UserLogger: Failed to remove avatar after profile update failed")
        raise

    if previous_key and Path(previous_key).name == previous_key:
        (AVATAR_DIRECTORY / user_uuid / previous_key).unlink(missing_ok=True)

    return RedirectResponse(url="/profile/edit", status_code=303)
