import logging
import logging.handlers
from pathlib import Path

logger = logging.getLogger("app")
logger_request = logging.getLogger("app.request")


def configure_logging(debug: bool = False) -> None:
    log_directory = Path(__file__).resolve().parents[2] / "logs"
    log_directory.mkdir(parents=True, exist_ok=True)
    log_file = (log_directory / "app.log").resolve()

    level = logging.DEBUG if debug else logging.INFO
    logger.setLevel(level)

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
    logger_request.addHandler(handler)

    logger.propagate = False
    logger_request.propagate = False
