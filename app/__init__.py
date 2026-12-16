from fastapi.templating import Jinja2Templates

from app.services.handlers import logger

templates = Jinja2Templates(directory="app/templates")

__all__= [
    "templates",
    "logger",
]