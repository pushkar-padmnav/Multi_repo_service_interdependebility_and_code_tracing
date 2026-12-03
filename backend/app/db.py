from sqlalchemy import create_engine
from sqlalchemy.orm import DeclarativeBase, sessionmaker

from .config import DATABASE_URL

engine = create_engine(DATABASE_URL, pool_pre_ping=True, future=True)
SessionLocal = sessionmaker(bind=engine, expire_on_commit=False)


class Base(DeclarativeBase):
    pass


def init_schema():
    """Create tables and run the small in-place migrations. The web app and the worker both call this at start;
    a Postgres advisory lock makes them take turns, so a fresh database is not created twice at once."""
    from sqlalchemy import text
    from . import models  # noqa: F401  (registers the tables)
    with engine.begin() as conn:
        conn.execute(text("SELECT pg_advisory_xact_lock(727274)"))
        Base.metadata.create_all(conn)
        conn.execute(text("ALTER TABLE traces ADD COLUMN IF NOT EXISTS options JSONB DEFAULT '{}'::jsonb"))
        conn.execute(text("ALTER TABLE users ADD COLUMN IF NOT EXISTS demo_seeded BOOLEAN NOT NULL DEFAULT false"))
        conn.execute(text("ALTER TABLE users ADD COLUMN IF NOT EXISTS graphify_demo_seeded BOOLEAN NOT NULL DEFAULT false"))
        conn.execute(text("ALTER TABLE users ADD COLUMN IF NOT EXISTS llm_model VARCHAR(64)"))
        conn.execute(text("ALTER TABLE users ADD COLUMN IF NOT EXISTS llm_key_enc TEXT"))


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
