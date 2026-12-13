from os import environ

from dotenv import load_dotenv
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

load_dotenv()

DATABASE_URL = environ['DATABASE_URL']

if not DATABASE_URL:
    raise RuntimeError("DATABASE_URL is not set")

if not DATABASE_URL.startswith(("postgresql", "mysql")):
    raise ValueError(f"Unsupported database: {DATABASE_URL}")

engine = create_engine(DATABASE_URL, echo=True)

SessionLocal = sessionmaker(
    bind=engine,
    autoflush=False,
    expire_on_commit=False
)

def get_db():
    db = SessionLocal()

    try:
        yield db
    finally:
        db.close()