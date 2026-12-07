"""
The file that holds the logic to
initialize and connect to the database.
"""

import os

from sqlalchemy import create_engine, event
from sqlalchemy.orm import DeclarativeBase, sessionmaker

DATABASE_URL = os.environ.get("DATABASE_URL", "sqlite:///peets.db")

engine = create_engine(DATABASE_URL, echo=False)

@event.listens_for(engine, "connect")
def _enable_sqlite_foreign_keys(dbapi_connection, connection_record):
    if engine.dialect.name == "sqlite":
        cursor = dbapi_connection.cursor()
        cursor.execute("PRAGMA foreign_keys = ON")
        cursor.close()


# Creates sessions connected to our database
SessionLocal = sessionmaker(bind=engine)


# Base class for all models
class Base(DeclarativeBase):
    pass


def init_db():
    import models
    Base.metadata.create_all(engine)


def reset_db():
    import models
    Base.metadata.drop_all(engine)
    Base.metadata.create_all(engine)