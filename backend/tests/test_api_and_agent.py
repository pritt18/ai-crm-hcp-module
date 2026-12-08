import os
import sys
from unittest.mock import patch

import pytest
from fastapi.testclient import TestClient
from langchain_core.messages import AIMessage
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

BACKEND_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if BACKEND_DIR not in sys.path:
    sys.path.insert(0, BACKEND_DIR)

import main  # noqa: E402
from agent import graph as agent_graph  # noqa: E402
from agent import tools as agent_tools  # noqa: E402
from db import database  # noqa: E402


@pytest.fixture()
def isolated_db(tmp_path):
    db_file = tmp_path / "test_crm.db"
    test_engine = create_engine(
        f"sqlite:///{db_file}",
        connect_args={"check_same_thread": False},
    )
    TestSession = sessionmaker(autocommit=False, autoflush=False, bind=test_engine)

    orig_engine = database.engine
    orig_session = database.SessionLocal
    database.engine = test_engine
    database.SessionLocal = TestSession
    database.init_db()

    yield TestClient(main.app)

    test_engine.dispose()
    database.engine = orig_engine
    database.SessionLocal = orig_session


class FakeLLM:
    def __init__(self, mode="log"):
        self.mode = mode

    def bind_tools(self, tools):
        return self

    def with_structured_output(self, schema):
        mode = self.mode

        class FakeStructured:
            def invoke(self, prompt):
                if mode == "log":
                    return agent_tools.LogInteractionSchema(
                        hcp_name="Dr. Smith",
                        interaction_type="Meeting",
                        date="2026-12-08",
                        time="13:20",
                        topics="Product X efficiency.",
                        materials_shared="Brochures.",
                        sentiment="Positive",
                        ai_suggested_followups=["Schedule follow-up meeting in 2 weeks"],
                    )
                if mode == "edit":
                    return agent_tools.EditInteractionSchema(
                        hcp_name="Dr. John",
                        sentiment="Negative",
                    )
                if mode == "clear":
                    return agent_tools.EditInteractionSchema(samples="")
                if mode == "followup":
                    return agent_tools.FollowupListSchema(
                        suggested_followups=[
                            "Schedule follow-up meeting in 2 weeks",
                            "Send Product X Phase III PDF",
                            "Share clinical efficacy deck",
                        ]
                    )
                if mode == "entities":
                    return agent_tools.EntitiesSchema(
                        hcp_name="Dr. John",
                        therapeutic_area="Endocrinology",
                        products_discussed=["Product X"],
                        materials_and_samples=["Brochures."],
                        sentiment="negative",
                        key_signals=["Requested safety follow-up"],
                    )
                return schema()

        return FakeStructured()

    def invoke(self, messages):
        if isinstance(messages, str):
            return AIMessage(content="- Met Dr. John.\n- Discussed Product X.\n- Sentiment: negative.")
        last = messages[-1]
        if last.type == "human":
            tool_map = {
                "log": ("log_interaction_tool", {"interaction_text": last.content}),
                "edit": ("edit_interaction_tool", {"edit_instruction": last.content}),
                "clear": ("edit_interaction_tool", {"edit_instruction": last.content}),
                "summarize": ("summarize_interaction_tool", {"focus": ""}),
                "followup": ("suggest_followup_tool", {"context": last.content}),
                "entities": ("extract_entities_tool", {"text": last.content}),
            }
            tool_name, tool_args = tool_map[self.mode]
            return AIMessage(
                content="",
                tool_calls=[{"name": tool_name, "args": tool_args, "id": f"call_{self.mode}"}],
            )
        return AIMessage(content=f"Completed {self.mode}.")


def test_health_and_root_endpoints(isolated_db):
    root = isolated_db.get("/")
    assert root.status_code == 200
    assert root.json() == {"message": "AI CRM Backend Running"}

    health = isolated_db.get("/health")
    assert health.status_code == 200
    body = health.json()
    assert body["status"] == "ok"
    assert body["database"]["connected"] is True
    assert body["database"]["dialect"] == "sqlite"


def test_database_url_normalization(monkeypatch, caplog):
    monkeypatch.setenv("DATABASE_URL", "postgres://user:pass@localhost:5432/crm")
    assert database._resolve_database_url().startswith("postgresql+psycopg2://")

    monkeypatch.setenv("DATABASE_URL", "mysql://user:pass@localhost:3306/crm")
    assert database._resolve_database_url().startswith("mysql+pymysql://")

    monkeypatch.setenv("DATABASE_URL", "mysql+pymysql://root:@localhost:3306/ai_crm")
    assert database._resolve_database_url() == "mysql+pymysql://root:@localhost:3306/ai_crm"

    monkeypatch.setenv("DATABASE_URL", "")
    assert database._resolve_database_url().startswith("sqlite:///")

    # Verify conflicting OS env warning when backend/.env defines DATABASE_URL
    monkeypatch.setenv("DATABASE_URL", "sqlite:///stale.db")
    with caplog.at_level("WARNING"):
        database._load_backend_env()
    assert "conflicts with" in caplog.text


def test_five_langgraph_tools_and_authoritative_db_edit(isolated_db):
    assert len(agent_tools.TOOLS) == 5

    fake_log = FakeLLM("log")
    with patch.object(agent_graph, "get_llm", return_value=fake_log), patch.object(
        agent_tools, "get_llm", return_value=fake_log
    ):
        res1 = isolated_db.post(
            "/chat",
            json={
                "message": "Today I met with Dr. Smith and discussed product X efficiency. Positive sentiment and shared brochures.",
                "existing_data": {},
            },
        )
    assert res1.status_code == 200
    d1 = res1.json()
    interaction_id = d1["interaction_id"]
    assert d1["tools_used"] == ["log_interaction_tool"]
    assert d1["form_updates"]["hcp_name"] == "Dr. Smith"
    assert d1["form_updates"]["sentiment"] == "positive"

    # Send tampered/incomplete client existing_data; server loads authoritative record from SQLite
    fake_edit = FakeLLM("edit")
    with patch.object(agent_graph, "get_llm", return_value=fake_edit), patch.object(
        agent_tools, "get_llm", return_value=fake_edit
    ):
        res2 = isolated_db.post(
            "/chat",
            json={
                "message": "Sorry, the name was actually Dr. John and the sentiment was negative.",
                "existing_data": {"topics": "TAMPERED"},
                "interaction_id": interaction_id,
            },
        )
    assert res2.status_code == 200
    d2 = res2.json()
    assert d2["form_updates"] == {"hcp_name": "Dr. John", "sentiment": "negative"}
    assert d2["saved_interaction"]["topics"] == "Product X efficiency."
    assert d2["saved_interaction"]["materials_shared"] == "Brochures."

    # Clear field support
    fake_clear = FakeLLM("clear")
    with patch.object(agent_graph, "get_llm", return_value=fake_clear), patch.object(
        agent_tools, "get_llm", return_value=fake_clear
    ):
        res_clear = isolated_db.post(
            "/chat",
            json={
                "message": "Remove the sample",
                "interaction_id": interaction_id,
            },
        )
    assert res_clear.status_code == 200
    assert res_clear.json()["form_updates"] == {"samples": ""}

    # Summarize, suggest_followup, extract_entities
    for mode, expected_key in (
        ("summarize", "summary"),
        ("followup", "ai_suggested_followups"),
        ("entities", "entities"),
    ):
        fake = FakeLLM(mode)
        with patch.object(agent_graph, "get_llm", return_value=fake), patch.object(
            agent_tools, "get_llm", return_value=fake
        ):
            r = isolated_db.post(
                "/chat",
                json={"message": f"Run {mode}", "interaction_id": interaction_id},
            )
        assert r.status_code == 200
        assert r.json()[expected_key]

    latest = isolated_db.get("/interactions/latest")
    assert latest.status_code == 200
    assert latest.json()["interaction"]["hcp_name"] == "Dr. John"


def test_chat_validation_and_missing_key_error(isolated_db, monkeypatch):
    empty_res = isolated_db.post("/chat", json={"message": "   "})
    assert empty_res.status_code == 400

    monkeypatch.delenv("GROQ_API_KEY", raising=False)
    err_res = isolated_db.post("/chat", json={"message": "Met Dr. Smith"})
    assert err_res.status_code == 500
    assert "GROQ_API_KEY" in err_res.json()["detail"]


def test_llm_config_and_error_status_codes(isolated_db, monkeypatch):
    import httpx
    from groq import APITimeoutError, AuthenticationError, NotFoundError
    from sqlalchemy.exc import SQLAlchemyError

    monkeypatch.setenv("GROQ_API_KEY", "test_dummy_value")
    llm = agent_tools.get_llm()
    assert llm.model_name == "openai/gpt-oss-120b"
    assert llm.request_timeout == 20.0
    assert llm.max_retries == 1

    dummy_req = httpx.Request("POST", "https://api.groq.com/openai/v1/chat/completions")
    dummy_resp_401 = httpx.Response(401, request=dummy_req)
    dummy_resp_404 = httpx.Response(404, request=dummy_req)

    with patch.object(main, "run_agent", side_effect=APITimeoutError(request=dummy_req)):
        r_timeout = isolated_db.post("/chat", json={"message": "Met Dr. Smith"})
        assert r_timeout.status_code == 504

    with patch.object(
        main,
        "run_agent",
        side_effect=NotFoundError("model not found", response=dummy_resp_404, body=None),
    ):
        r_not_found = isolated_db.post("/chat", json={"message": "Met Dr. Smith"})
        assert r_not_found.status_code == 502

    with patch.object(
        main,
        "run_agent",
        side_effect=AuthenticationError("bad key", response=dummy_resp_401, body=None),
    ):
        r_auth = isolated_db.post("/chat", json={"message": "Met Dr. Smith"})
        assert r_auth.status_code == 401

    with patch.object(main, "check_db_connection", side_effect=SQLAlchemyError("db down")):
        r_health = isolated_db.get("/health")
        assert r_health.status_code == 200
        assert r_health.json()["status"] == "degraded"
        assert r_health.json()["database"]["connected"] is False


def test_postgresql_ddl_and_cors_and_production_errors(isolated_db, monkeypatch):
    from sqlalchemy.dialects import postgresql
    from sqlalchemy.exc import SQLAlchemyError
    from sqlalchemy.schema import CreateTable

    ddl = str(CreateTable(database.Interaction.__table__).compile(dialect=postgresql.dialect()))
    assert "CREATE TABLE interactions" in ddl
    assert "VARCHAR(64)" in ddl
    assert "TEXT" in ddl

    monkeypatch.setenv("DATABASE_URL", "postgres://user:pass@dpg-xyz.oregon-postgres.render.com/ai_crm?sslmode=require")
    resolved = database._resolve_database_url()
    assert resolved == "postgresql+psycopg2://user:pass@dpg-xyz.oregon-postgres.render.com/ai_crm?sslmode=require"

    # CORS allows localhost and Vercel preview/prod domains, blocks untrusted origin
    cors_local = isolated_db.get("/health", headers={"Origin": "http://localhost:3000"})
    assert cors_local.headers.get("access-control-allow-origin") == "http://localhost:3000"

    cors_vercel = isolated_db.get("/health", headers={"Origin": "https://ai-crm-demo.vercel.app"})
    assert cors_vercel.headers.get("access-control-allow-origin") == "https://ai-crm-demo.vercel.app"

    cors_blocked = isolated_db.get("/health", headers={"Origin": "https://evil.example.com"})
    assert "access-control-allow-origin" not in cors_blocked.headers

    # Production error messages do not leak raw database exception strings
    monkeypatch.setenv("ENVIRONMENT", "production")
    with patch.object(main, "list_interactions", side_effect=SQLAlchemyError("secret internal dsn error")):
        r_prod_err = isolated_db.get("/interactions")
        assert r_prod_err.status_code == 503
        assert r_prod_err.json()["detail"] == "Database error"
