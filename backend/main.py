import logging
import os
from contextlib import asynccontextmanager

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from groq import APIConnectionError, APITimeoutError, AuthenticationError, BadRequestError, NotFoundError
from pymysql import MySQLError
from sqlalchemy.exc import SQLAlchemyError

from agent.graph import run_agent
from db.database import (
    check_db_connection,
    get_interaction_by_id,
    get_latest_interaction,
    init_db,
    list_interactions,
    upsert_interaction,
)
from models.interaction import ChatRequest

logger = logging.getLogger(__name__)


def _is_production() -> bool:
    env_name = (os.getenv("ENVIRONMENT") or os.getenv("ENV") or "").strip().lower()
    return env_name == "production" or os.getenv("RENDER", "").strip().lower() == "true"


def get_allowed_origins() -> list[str]:
    defaults = ["http://localhost:3000", "http://127.0.0.1:3000"]
    raw = (os.getenv("CORS_ORIGINS") or os.getenv("FRONTEND_URL") or "").strip()
    if not raw:
        return defaults
    extra = [origin.strip().rstrip("/") for origin in raw.split(",") if origin.strip() and origin.strip() != "*"]
    return list(dict.fromkeys(defaults + extra))


def get_allowed_origin_regex() -> str | None:
    raw = os.getenv("CORS_ORIGIN_REGEX", r"https://.*\.vercel\.app").strip()
    return raw or None


@asynccontextmanager
async def lifespan(app: FastAPI):
    try:
        init_db()
    except Exception as exc:
        logger.error("Database initialization failed on startup: %s", exc)
    yield


app = FastAPI(title="AI CRM HCP Module API", lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=get_allowed_origins(),
    allow_origin_regex=get_allowed_origin_regex(),
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


def _safe_error_detail(public_msg: str, exc: Exception) -> str:
    if _is_production():
        return public_msg
    return f"{public_msg}: {exc}"


@app.get("/")
def home():
    return {"message": "AI CRM Backend Running"}


@app.get("/health")
def health():
    try:
        db_status = check_db_connection()
    except (SQLAlchemyError, MySQLError) as exc:
        logger.exception("Health check database failure")
        db_status = {
            "connected": False,
            "dialect": None,
            "error": "Database connection failed" if _is_production() else str(exc),
        }

    api_key = (os.getenv("GROQ_API_KEY") or "").strip()
    llm_configured = bool(api_key and api_key != "your_api_key_here")
    return {
        "status": "ok" if db_status.get("connected") else "degraded",
        "database": db_status,
        "llm_configured": llm_configured,
    }


@app.get("/interactions")
def get_interactions():
    try:
        return {"interactions": list_interactions()}
    except (SQLAlchemyError, MySQLError) as exc:
        logger.exception("Failed to list interactions")
        raise HTTPException(
            status_code=503,
            detail=_safe_error_detail("Database error", exc),
        ) from exc


@app.get("/interactions/latest")
def get_latest():
    try:
        latest = get_latest_interaction()
        return {"interaction": latest}
    except (SQLAlchemyError, MySQLError) as exc:
        logger.exception("Failed to fetch latest interaction")
        raise HTTPException(
            status_code=503,
            detail=_safe_error_detail("Database error", exc),
        ) from exc


@app.post("/chat")
def chat(request: ChatRequest):
    if not request.message.strip():
        raise HTTPException(status_code=400, detail="Message cannot be empty.")

    try:
        db_record = (
            get_interaction_by_id(request.interaction_id)
            if request.interaction_id
            else None
        )
        authoritative_existing = db_record or (request.existing_data or {})

        payload = request.model_dump()
        payload["existing_data"] = authoritative_existing
        result = run_agent(payload)

        form_updates = result.get("form_updates") or {}
        if form_updates:
            merged_state = {**authoritative_existing, **form_updates}
            saved_record = upsert_interaction(
                merged_state,
                interaction_id=request.interaction_id or merged_state.get("id"),
            )
            result["interaction_id"] = saved_record["id"]
            result["saved_interaction"] = saved_record

        return result
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except AuthenticationError as exc:
        logger.exception("Groq authentication error")
        raise HTTPException(status_code=401, detail="Invalid Groq API key.") from exc
    except NotFoundError as exc:
        logger.exception("Groq model not found")
        raise HTTPException(
            status_code=502,
            detail=_safe_error_detail("Configured Groq model not found or decommissioned", exc),
        ) from exc
    except BadRequestError as exc:
        logger.exception("Groq bad request")
        raise HTTPException(
            status_code=502,
            detail=_safe_error_detail("Groq rejected the request or tool schema", exc),
        ) from exc
    except APITimeoutError as exc:
        logger.exception("Groq API timeout")
        raise HTTPException(status_code=504, detail="Groq LLM request timed out.") from exc
    except APIConnectionError as exc:
        logger.exception("Groq API connection error")
        raise HTTPException(status_code=503, detail="Could not reach Groq API.") from exc
    except (SQLAlchemyError, MySQLError) as exc:
        logger.exception("Database error during /chat")
        raise HTTPException(
            status_code=503,
            detail=_safe_error_detail("Database error", exc),
        ) from exc
    except RuntimeError as exc:
        logger.exception("Runtime configuration error during /chat")
        raise HTTPException(status_code=500, detail=str(exc)) from exc
    except Exception as exc:
        logger.exception("Unhandled agent error during /chat")
        raise HTTPException(
            status_code=500,
            detail=_safe_error_detail("Agent execution failed", exc),
        ) from exc


if __name__ == "__main__":
    import uvicorn

    port = int(os.getenv("PORT", "8000"))
    uvicorn.run("main:app", host="0.0.0.0", port=port)
