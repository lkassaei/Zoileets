"""
The file that holds the logic to
initialize and connect to the database.
"""

import os

from sqlalchemy import create_engine, event
from sqlalchemy.orm import DeclarativeBase, Session

# Where the database lives. Defaults to peets.db in the folder you run from;
# set the DATABASE_URL environment variable to point somewhere else.
DATABASE_URL = os.environ.get("DATABASE_URL", "sqlite:///peets.db")

# Creates the engine to connect with our database.
# Set echo=True to see every SQL statement SQLAlchemy runs.
engine = create_engine(DATABASE_URL, echo=False)


# SQLite ignores foreign keys unless you turn them on for every connection.
# Without this, ON DELETE CASCADE (deleting a user's DIY drinks and favorites) won't run.
@event.listens_for(engine, "connect")
def _enable_sqlite_foreign_keys(dbapi_connection, connection_record):
    if engine.dialect.name == "sqlite":
        cursor = dbapi_connection.cursor()
        cursor.execute("PRAGMA foreign_keys = ON")
        cursor.close()


# The session we use to talk to the database
session = Session(engine)


# Base is the class all of our models will extend
class Base(DeclarativeBase):
    pass


def init_db():
    """
    Creates all of the tables that don't exist yet. models must be imported
    first so that every class is registered on Base.metadata.
    """
    import models  # noqa: F401  (registers the model classes)
    Base.metadata.create_all(engine)


def reset_db():
    """
    Drops every table and creates them again, empty.
    seed.py calls this so running it twice doesn't duplicate data.
    """
    import models  # noqa: F401
    session.close()
    Base.metadata.drop_all(engine)
    Base.metadata.create_all(engine)