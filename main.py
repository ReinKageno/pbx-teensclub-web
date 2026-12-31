import argparse
import asyncio
import urllib.request
from contextlib import asynccontextmanager

import uvicorn
from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles

from app import templates
from app.core import app_config
from app.functions.donation_services import schedule_update_goal
from app.functions.frontend import rupiah_filter
from app.functions.internal import run_migration
from app.functions.oracle import code_clear_schedule
from app.routers import admin, application, donations, goal, pages, personal_users, users
from app.services.exceptions import (
    UnableToFetchIPAddressError,
    UnableToUpgradeAlembicError,
    register_exception_handlers,
)
from app.services.logger import setup_logging

parser = argparse.ArgumentParser(description="KTeens Club Application")
parser.add_argument("--skip-alembic", action="store_true", default=False)
args = parser.parse_args()


@asynccontextmanager
async def lifespan(_: FastAPI):
    setup_logging("logs", "app.log", 10, app_config.debug)

    stop_event = asyncio.Event()
    updater_task = [asyncio.create_task(schedule_update_goal(60, stop_event)),]
    if app_config.oracle_mode:
        updater_task.append(asyncio.create_task(code_clear_schedule(720, stop_event)))
    try:
        yield
    finally:
        stop_event.set()
        for task in updater_task:
            await task


app = FastAPI(
    title=app_config.program_name,
    summary=app_config.summary,
    description=app_config.description,
    version=app_config.version,
    lifespan=lifespan,
)

# Redirect the main path
app.frontend("/", directory="dist/", fallback="404.html")

register_exception_handlers(app, templates)

app.include_router(application.router)
app.include_router(admin.router)
app.include_router(goal.router)
app.include_router(donations.router)
app.include_router(users.router_user)
app.include_router(users.router_notification)
app.include_router(personal_users.router)
app.include_router(pages.router)

templates.env.filters["rupiah"] = rupiah_filter

app.mount(
    "/static",
    StaticFiles(directory="resources/static"),
    name="static",
)

# @app.get("/")
# async def root():
#     return {"message": "Hello Bigger Applications!"}


if __name__ == "__main__":
    if not args.skip_alembic:
        try:
            run_migration(app_config.database_engine)
            print(f"Using database: {app_config.database_engine}")
        except Exception as e:
            print("Alembic upgrade failed.\n", e)
            raise UnableToUpgradeAlembicError() from e

    port = app_config.port
    try:
        public_ip = (
            urllib
            .request
            .urlopen("https://api.ipify.org")
            .read()
            .decode("utf8", )
        )
        # noinspection HttpUrlsUsage
        print(f"Connect to your API at: http://{public_ip}:{port}")
    except UnableToFetchIPAddressError:
        print("Could not fetch public IP.")

    uvicorn.run(
        "main:app",
        host=app_config.host,
        port=port,
        reload=app_config.fastapi_reload,
    )
