import logging
import logging.handlers
import sys
import zipfile
from datetime import datetime
from pathlib import Path

root_logger = logging.getLogger()
logger = logging.getLogger("app")
logger_request = logging.getLogger("app.request")
uvicorn_logger = logging.getLogger("uvicorn")
sa_logger = logging.getLogger("sqlalchemy.engine")


def setup_logging(
    log_dir: str = "logs",
    log_filename: str = "app.log",
    max_backups: int = 10,
    debug: bool = False,
):
    if max_backups < 0:
        raise ValueError("max_backups cannot be negative")

    log_path = Path(log_dir)
    log_path.mkdir(parents=True, exist_ok=True)
    current_log = (log_path / log_filename).resolve()

    if current_log.exists() and current_log.stat().st_size > 0:
        timestamp = datetime.now().strftime("%Y%m%d-%H%M%S-%f")
        zip_name = log_path / f"{current_log.stem}_{timestamp}.zip"

        with zipfile.ZipFile(
                zip_name, "w", compression=zipfile.ZIP_DEFLATED,
        ) as zf:
            zf.write(current_log, arcname=current_log.name)

        current_log.unlink()

        existing_zips = sorted(
            log_path.glob(f"{current_log.stem}_*.zip"),
            key=lambda x: x.stat().st_mtime,
        )

        if max_backups == 0:
            for old_zip in existing_zips:
                old_zip.unlink()
        else:
            for old_zip in existing_zips[:-max_backups]:
                old_zip.unlink()

    configure_logging(current_log, max_backups, debug)


def configure_logging(
    log_file: Path,
    max_backups: int = 10,
    debug: bool = False,
) -> None:
    level = logging.DEBUG if debug else logging.INFO

    handler = logging.handlers.RotatingFileHandler(
        filename=log_file,
        encoding="utf-8",
        maxBytes=1024 * 1024 * 10,
        backupCount=max_backups,
    )

    formatter = logging.Formatter(
        "[{asctime}] [{levelname:<8}] [{name}] {module}: {message}",
        datefmt="%Y-%m-%d %H:%M:%S",
        style="{",
    )
    for old_handler in root_logger.handlers[:]:
        root_logger.removeHandler(old_handler)
        old_handler.close()
    for log_handler in (handler, logging.StreamHandler(stream=sys.stdout)):
        log_handler.setFormatter(formatter)
        root_logger.addHandler(log_handler)

    root_logger.setLevel(level)

    for name in ("uvicorn", "uvicorn.error", "uvicorn.access", "uvicorn.asgi"):
        target = logging.getLogger(name)
        target.handlers.clear()
        target.propagate = True
        target.disabled  = False
        target.setLevel(logging.NOTSET)

    logging.getLogger("uvicorn.access").setLevel(
        logging.INFO if debug else logging.WARNING
    )

    sa_logger.setLevel(logging.DEBUG if debug else logging.WARNING)
    sa_logger.propagate = True
