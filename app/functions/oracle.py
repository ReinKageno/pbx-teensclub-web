import asyncio
import datetime

from sqlalchemy.orm import Session

from app import logger
from app.database import SessionLocal
from app.models.users import UserOracleCode
from app.services import AppError


def clear_code() -> None:
    db: Session = SessionLocal()

    try:
        now = datetime.datetime.now()

        (
            db.query(UserOracleCode)
            .filter(
                UserOracleCode.expires_at <= now
            ).delete(synchronize_session=False)
        )

        db.commit()
    except AppError as err:
        db.rollback()
        raise
    finally:
        db.close()

async def code_clear_schedule(interval_minutes: int, stop_event: asyncio.Event) -> None:
    interval_seconds = interval_minutes * 60

    logger.info("Start cleaning oracle code.")

    while not stop_event.is_set():
        try:
            await asyncio.to_thread(clear_code)
        except AppError as err:
            logger.error("Error while clearing oracle code.", err)

        try:
            await asyncio.wait_for(stop_event.wait(), interval_seconds)
        except asyncio.TimeoutError:
            pass