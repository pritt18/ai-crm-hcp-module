import json
import logging
import os
import uuid
from datetime import datetime

import pymysql
from dotenv import dotenv_values, load_dotenv
from sqlalchemy import Column, String, Text, create_engine, inspect, text
from sqlalchemy.orm import declarative_base, sessionmaker

logger = logging.getLogger(__name__)

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ENV_PATH = os.path.join(BASE_DIR, ".env")
DEFAULT_SQLITE_PATH = os.path.join(BASE_DIR, "crm.db")


def _load_backend_env() -> None:
    """Load backend/.env as the authoritative config source and warn on OS env conflicts."""
    if not os.path.exists(ENV_PATH):
        return

    env_file_values = dotenv_values(ENV_PATH)
    existing_os_db_url = os.environ.get("DATABASE_URL")
    file_db_url = env_file_values.get("DATABASE_URL")

    if existing_os_db_url is not None and file_db_url is not None and existing_os_db_url != file_db_url:
        logger.warning(
            "OS environment variable DATABASE_URL conflicts with %s; using backend/.env configuration.",
            ENV_PATH,
        )

    load_dotenv(dotenv_path=ENV_PATH, override=True)


_load_backend_env()


def _resolve_database_url() -> str:
    raw_url = (os.getenv("DATABASE_URL") or "").strip()
    if not raw_url:
        return f"sqlite:///{DEFAULT_SQLITE_PATH}"
    if raw_url.startswith("postgres://"):
        return raw_url.replace("postgres://", "postgresql+psycopg2://", 1)
    if raw_url.startswith("postgresql://"):
        return raw_url.replace("postgresql://", "postgresql+psycopg2://", 1)
    if raw_url.startswith("mysql://"):
        return raw_url.replace("mysql://", "mysql+pymysql://", 1)
    return raw_url


DATABASE_URL = _resolve_database_url()
IS_SQLITE = DATABASE_URL.startswith("sqlite")

engine_kwargs = {"pool_pre_ping": True}
if IS_SQLITE:
    engine_kwargs["connect_args"] = {"check_same_thread": False}
else:
    engine_kwargs["pool_recycle"] = 300

engine = create_engine(DATABASE_URL, **engine_kwargs)
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)

Base = declarative_base()
_db_initialized = False


class Interaction(Base):
    """SQLAlchemy model persisting complete HCP interaction logs (SQLite/PostgreSQL/MySQL)."""

    __tablename__ = "interactions"

    id = Column(String(64), primary_key=True, index=True)
    hcp_name = Column(String(255), default="")
    interaction_type = Column(String(64), default="Meeting")
    date = Column(String(32), default="")
    time = Column(String(32), default="")
    attendees = Column(Text, default="")
    topics = Column(Text, default="")
    materials_shared = Column(Text, default="")
    samples = Column(Text, default="")
    sentiment = Column(String(32), default="neutral")
    outcomes = Column(Text, default="")
    follow_up = Column(Text, default="")
    ai_suggested_followups = Column(Text, default="[]")
    updated_at = Column(String(64), default="")


def _ensure_mysql_database_exists(target_engine) -> None:
    """Create the MySQL schema/database if it does not yet exist (e.g. fresh XAMPP MySQL)."""
    url_obj = target_engine.url
    if not url_obj.drivername.startswith("mysql") or not url_obj.database:
        return

    db_name = url_obj.database.replace("`", "")
    conn = pymysql.connect(
        host=url_obj.host or "localhost",
        port=url_obj.port or 3306,
        user=url_obj.username or "root",
        password=url_obj.password or "",
        charset="utf8mb4",
    )
    try:
        with conn.cursor() as cursor:
            cursor.execute(
                f"CREATE DATABASE IF NOT EXISTS `{db_name}` CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci"
            )
        conn.commit()
    finally:
        conn.close()


def init_db() -> None:
    """Create database/tables and migrate missing columns safely across SQLite, PostgreSQL, and MySQL."""
    global _db_initialized
    if engine.dialect.name == "mysql":
        _ensure_mysql_database_exists(engine)

    Base.metadata.create_all(bind=engine)
    inspector = inspect(engine)
    if "interactions" not in inspector.get_table_names():
        return

    existing_cols = {col["name"] for col in inspector.get_columns("interactions")}
    expected_columns = {
        "interaction_type": "VARCHAR(64)",
        "date": "VARCHAR(32)",
        "time": "VARCHAR(32)",
        "attendees": "TEXT",
        "topics": "TEXT",
        "materials_shared": "TEXT",
        "samples": "TEXT",
        "sentiment": "VARCHAR(32)",
        "outcomes": "TEXT",
        "follow_up": "TEXT",
        "ai_suggested_followups": "TEXT",
        "updated_at": "VARCHAR(64)",
    }
    missing = {k: v for k, v in expected_columns.items() if k not in existing_cols}
    if not missing:
        _db_initialized = True
        return

    with engine.begin() as conn:
        for col_name, col_type in missing.items():
            conn.execute(text(f"ALTER TABLE interactions ADD COLUMN {col_name} {col_type}"))
    _db_initialized = True


def ensure_db_initialized() -> None:
    """Initialize DB lazily if startup ran while the database server was offline."""
    if not _db_initialized:
        init_db()


def check_db_connection() -> dict:
    """Verify database connectivity and return dialect info (without exposing credentials)."""
    ensure_db_initialized()
    with engine.connect() as conn:
        conn.execute(text("SELECT 1"))
    return {
        "connected": True,
        "dialect": engine.dialect.name,
        "database": engine.url.database,
    }


def interaction_to_dict(row: Interaction) -> dict:
    try:
        suggestions = json.loads(row.ai_suggested_followups or "[]")
    except Exception:
        suggestions = []
    return {
        "id": row.id,
        "hcp_name": row.hcp_name or "",
        "interaction_type": row.interaction_type or "Meeting",
        "date": row.date or "",
        "time": row.time or "",
        "attendees": row.attendees or "",
        "topics": row.topics or "",
        "materials_shared": row.materials_shared or "",
        "samples": row.samples or "",
        "sentiment": (row.sentiment or "neutral").lower(),
        "outcomes": row.outcomes or "",
        "follow_up": row.follow_up or "",
        "ai_suggested_followups": suggestions,
        "updated_at": row.updated_at or "",
    }


def get_interaction_by_id(interaction_id: str) -> dict | None:
    if not interaction_id:
        return None
    db = SessionLocal()
    try:
        row = db.query(Interaction).filter(Interaction.id == interaction_id).first()
        return interaction_to_dict(row) if row else None
    finally:
        db.close()


def upsert_interaction(data: dict, interaction_id: str | None = None) -> dict:
    """Create or update an interaction record in SQL and return the saved dict."""
    ensure_db_initialized()
    db = SessionLocal()
    try:
        record_id = interaction_id or data.get("id") or str(uuid.uuid4())
        row = db.query(Interaction).filter(Interaction.id == record_id).first()
        if row is None:
            row = Interaction(id=record_id)
            db.add(row)

        for field in (
            "hcp_name",
            "interaction_type",
            "date",
            "time",
            "attendees",
            "topics",
            "materials_shared",
            "samples",
            "sentiment",
            "outcomes",
            "follow_up",
        ):
            if field in data and data[field] is not None:
                setattr(row, field, str(data[field]))

        if "ai_suggested_followups" in data and isinstance(data["ai_suggested_followups"], list):
            row.ai_suggested_followups = json.dumps(data["ai_suggested_followups"])

        row.updated_at = datetime.now().isoformat(timespec="microseconds")
        db.commit()
        db.refresh(row)
        return interaction_to_dict(row)
    finally:
        db.close()


def get_latest_interaction() -> dict | None:
    db = SessionLocal()
    try:
        row = db.query(Interaction).order_by(Interaction.updated_at.desc()).first()
        return interaction_to_dict(row) if row else None
    finally:
        db.close()


def list_interactions(limit: int = 20) -> list[dict]:
    db = SessionLocal()
    try:
        rows = db.query(Interaction).order_by(Interaction.updated_at.desc()).limit(limit).all()
        return [interaction_to_dict(r) for r in rows]
    finally:
        db.close()
