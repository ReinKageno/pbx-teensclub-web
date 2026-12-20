from fastapi import APIRouter, Request

from app import templates, logger
from app.services.exceptions import ResourceUnderConstructionError

router = APIRouter(tags=["Web", "Page"])

@router.get("/")
def homepage(request: Request):
    return templates.TemplateResponse(
        request=request,
        name="index.html"
    )

@router.get("/contact")
def contact_page(request: Request):
    return templates.TemplateResponse(request=request, name="community/contact.html")

@router.get("/community")
def page_community(_: Request):
    logger.info("'community' page is unavailable")
    raise ResourceUnderConstructionError()

@router.get("/about")
def page_community(_: Request):
    logger.info("'about' page is unavailable")
    raise ResourceUnderConstructionError()
