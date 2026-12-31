import os

from sqlalchemy import create_engine
from sqlalchemy.orm import DeclarativeBase, sessionmaker
from sqlalchemy.pool import StaticPool

URL = os.environ.get("DATABASE_URL", "sqlite://")
_sqlite = {"connect_args": {"check_same_thread": False}, "poolclass": StaticPool}
engine = create_engine(URL, **(_sqlite if URL.startswith("sqlite") else {"pool_pre_ping": True}))
SessionLocal = sessionmaker(engine, expire_on_commit=False)


class Base(DeclarativeBase):
    pass


def get_db():
    with SessionLocal() as db:
        yield db
