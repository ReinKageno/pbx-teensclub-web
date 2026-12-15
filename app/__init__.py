from fastapi.templating import Jinja2Templates

from app.services.handlers import logger


templates = Jinja2Templates(directory="app/frontend/templates")

__all__= [
    "templates",
    "logger",
]