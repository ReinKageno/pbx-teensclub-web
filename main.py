import argparse
import asyncio
import os
import urllib.request
from contextlib import asynccontextmanager

import uvicorn
from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles

from app import templates, logger
from app.function.donation_services import schedule_update_goal
from app.function.frontend import rupiah
from app.routers import admin, application, goal, pages, donations, users
from app.services.exceptions import UnableToFetchIPAddressError
from app.services.handlers import register_exception_handlers, configure_logging

parser = argparse.ArgumentParser(description="KTeens Club Application")
parser.add_argument("-d", "--debug", action="store_true", help="Run in debug mode")

args = parser.parse_args()
configure_logging(args.debug)


@asynccontextmanager
async def lifespan(_: FastAPI):
    stop_event = asyncio.Event()
    updater_task = asyncio.create_task(schedule_update_goal(60, stop_event))
    try:
        yield
    finally:
        stop_event.set()
        await updater_task


app = FastAPI(
    title="KTeensApp",
    summary="Piwulang Becik Teens Club application powered and supported by Kanaede.",
    description="KTeensApp API for private community built by Kanaede to support Piwulang Becik TeensClub that also known as PBx Teens Club.",
    version="0.0.1 alpha",
    lifespan=lifespan,
)

# Redirect the main path
app.frontend("/", directory="dist/", fallback="404.html")

register_exception_handlers(app)

app.include_router(application.router)
app.include_router(admin.router)
app.include_router(goal.router)
app.include_router(donations.router)
app.include_router(users.router_user)
app.include_router(users.router_notification)
app.include_router(pages.router)

templates.env.filters["rupiah"] = rupiah

app.mount(
    "/static",
    StaticFiles(directory="resources/static"),
    name="static",
)

# @app.get("/")
# async def root():
#     return {"message": "Hello Bigger Applications!"}


if __name__ == "__main__":
    port = int(os.environ.get("SERVER_PORT", 8000))
    try:
        public_ip = urllib.request.urlopen("https://api.ipify.org").read().decode(
            "utf8",
        )
        # noinspection HttpUrlsUsage
        print(f"Connect to your API at: http://{public_ip}:{port}")
        # noinspection HttpUrlsUsage
        logger.info(f"Connect to your API at: http://{public_ip}:{port}")
    except UnableToFetchIPAddressError:
        print("Could not fetch public IP.")
        logger.exception("Could not fetch public IP.")
        
    uvicorn.run("main:app", host="0.0.0.0", port=port, reload=True)