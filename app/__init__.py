from fastapi.templating import Jinja2Templates

from app.services.logger import logger

templates = Jinja2Templates(directory="app/templates")

__all__= [
    "templates",
    "logger",
]