import logging
import logging.handlers
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse
from starlette.templating import Jinja2Templates

from app.services.exceptions import (
    AppError,
    ResourceNotFoundError,
    ResourceUnderConstructionError,
)

logger = logging.getLogger("app")


def configure_logging(debug: bool = False) -> None:
    log_directory = Path(__file__).resolve().parents[2] / "logs"
    log_directory.mkdir(parents=True, exist_ok=True)
    log_file = (log_directory / "app.log").resolve()

    level = logging.DEBUG if debug else logging.INFO
    logger.setLevel(level)

    if not any(
        isinstance(handler, logging.handlers.RotatingFileHandler)
        and Path(handler.baseFilename) == log_file
        for handler in logger.handlers
    ):
        handler = logging.handlers.RotatingFileHandler(
            filename=log_file,
            encoding="utf-8",
            maxBytes=1024 * 1024 * 10,
            backupCount=5,
        )

        formatter = logging.Formatter(
            "[{asctime}] [{levelname}] {module}: {message}",
            datefmt="%Y-%m-%d %H:%M:%S",
            style="{",
        )
        handler.setFormatter(formatter)
        logger.addHandler(handler)

    logger.propagate = False


def register_exception_handlers(
    app: FastAPI,
    templates: Jinja2Templates,
) -> None:
    @app.exception_handler(AppError)
    async def app_error_handler(
        _: Request,
        exc: AppError,
    ) -> JSONResponse:
        return JSONResponse(
            status_code=exc.status_code,
            content={"detail": exc.detail},
        )


    @app.exception_handler(ResourceUnderConstructionError)
    async def app_error_501_handler(
        request: Request,
        exc: ResourceUnderConstructionError,
    ):
        return templates.TemplateResponse(
            request=request,
            name="handlers/basic_handler.html",
            context={"exc": exc},
            status_code=exc.status_code
        )


    @app.exception_handler(ResourceNotFoundError)
    async def app_error_404_handler(
        request: Request,
        exc: ResourceNotFoundError,
    ):
        return templates.TemplateResponse(
            request=request,
            name="handlers/basic_handler.html",
            context={"exc": exc},
            status_code=exc.status_code
        )
