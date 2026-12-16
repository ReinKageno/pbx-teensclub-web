import logging
import logging.handlers
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse, HTMLResponse

from app.services.exceptions import (
    AppError,
    ResourceNotFoundError,
    ResourceUnderConstructionError,
)

logger = logging.getLogger(__name__)


def configure_logging(debug: bool = False) -> None:
    Path("logs").mkdir(parents=True, exist_ok=True)

    level = logging.DEBUG if debug else logging.INFO
    logger.setLevel(level)

    handler = logging.handlers.RotatingFileHandler(
        filename="logs/app.log",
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

    if logger.handlers:
        logger.addHandler(handler)
    logger.propagate = False


def register_exception_handlers(app: FastAPI) -> None:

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
        _: Request,
        exc: ResourceUnderConstructionError,
    ) -> HTMLResponse:
        return HTMLResponse(
            content=f"""
<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8">
  <meta name="viewport" content="width=device-width, initial-scale=1.0">
  <title>TeensClub - Home</title>
  <link rel="stylesheet" href="/static/css/default.css">
  <link rel="stylesheet" href="/static/css/addition.css">
  <script src="/static/js/script.js"></script>
</head>
<body>
  <main class="container">
    <div class="error-page d-flex justify-content-center flex-column">
      <h1>Oops, something is wrong!</h1>
      <h4>ErrCode: {exc.status_code} &mdash; {exc.msg}.</h4>
    </div>
  </main>
</body>
</html>
""",
            status_code=exc.status_code
        )


    @app.exception_handler(ResourceNotFoundError)
    async def app_error_404_handler(
        _: Request,
        exc: ResourceNotFoundError,
    ) -> HTMLResponse:
        return HTMLResponse(
            content=f"""
<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8">
  <meta name="viewport" content="width=device-width, initial-scale=1.0">
  <title>TeensClub - Home</title>
  <link rel="stylesheet" href="/static/css/default.css">
  <link rel="stylesheet" href="/static/css/addition.css">
  <script src="/static/js/script.js"></script>
</head>
<body>
  <main class="container">
    <div class="error-page d-flex justify-content-center flex-column">
      <h1>Oops, something is wrong!</h1>
      <h4>ErrCode: {exc.status_code} &mdash; {exc.msg}.</h4>
    </div>
  </main>
</body>
</html>
""",
            status_code=exc.status_code
        )