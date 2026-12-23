from fastapi import APIRouter, Request

from app import templates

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
def page_community(request: Request):
    return templates.TemplateResponse(
        request=request, name="community/community.index.html", context={"page": "community"}
    )
    # logger.info("'community' page is unavailable")
    # raise ResourceUnderConstructionError()

@router.get("/about")
def page_community(request: Request):
    return templates.TemplateResponse(
        request=request, name="community/community.about.html", context={"page": "about"}
    )
    # logger.info("'about' page is unavailable")
    # raise ResourceUnderConstructionError()


@router.get("/preview/community", include_in_schema=False)
def preview_community(request: Request):
    return templates.TemplateResponse(
        request=request, name="community/community.index.html", context={"page": "community"}
    )


@router.get("/preview/about", include_in_schema=False)
def preview_about(request: Request):
    return templates.TemplateResponse(
        request=request, name="community/community.about.html", context={"page": "about"}
    )


@router.get("/leaderboard", include_in_schema=False)
def leaderboard_page(request: Request):
    return templates.TemplateResponse(
        request=request,
        name="donation/leaderboard.page.html",
        context={"page": "leaderboard"},
    )
