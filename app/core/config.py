import os
from dataclasses import dataclass

import dotenv
from sqlalchemy import make_url

dotenv.load_dotenv()


@dataclass(frozen=True)
class AppConfig:
    program_name: str          = "Teens Club WebApp"
    short_program_name: str    = "TCWeb"
    program_id: str            = "teensclub_website"
    version: str               = "0.0.1"
    summary: str               = "Piwulang Becik Teens Club application powered and supported by Kanaede."
    description: str           = ("KTeensApp API for private community built by Kanaede to support Piwulang "
                                  "Becik TeensClub that also known as PBx Teens Club.")
    host: str                  = os.getenv("HOST", "0.0.0.0")
    port: int                  = int(os.getenv("PORT", "8000"))
    debug: bool                = os.getenv("DEBUG", "false").lower() == "true"
    database_url: str          = os.environ["DATABASE_URL"]
    database_engine: str       = make_url(database_url).get_backend_name()
    fastapi_reload: bool       = os.getenv("FASTAPI_RELOAD", "false").lower() == "true"
    oracle_mode: bool          = os.getenv("ORACLE", "false").lower() == "true"
    login_email_only: bool     = True
    DEFAULT_AVATAR: str | None = "/static/server/avatar_unset.webp"
    user_resource_path: str    = "resources/static/users"
    midtrans_production: bool  = (
        False if debug == True else os.getenv(
            "MIDTRANS_IS_PRODUCTION",
            "false",
        ).lower() == "true"
    )
    midtrans_server_key: str   = os.environ["MIDTRANS_SERVER_KEY"]
    midtrans_client_key: str   = os.environ["MIDTRANS_CLIENT_KEY"]


app_config = AppConfig()


@dataclass(frozen=True)
class DonationConfig:
    order_id_prefix: str = "DONATION-"


donation_config = DonationConfig()
