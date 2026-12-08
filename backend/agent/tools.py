import json
import os
from datetime import datetime
from typing import Annotated, List, Optional

from dotenv import load_dotenv
from langchain_core.tools import tool
from langchain_groq import ChatGroq
from langgraph.prebuilt import InjectedState
from pydantic import BaseModel, Field

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
load_dotenv(dotenv_path=os.path.join(BASE_DIR, ".env"), override=True)

DEFAULT_MODEL = os.getenv("GROQ_MODEL", "openai/gpt-oss-120b")
VALID_SENTIMENTS = {"positive", "neutral", "negative"}
VALID_INTERACTION_TYPES = ["Meeting", "Call", "Email", "Virtual", "Conference"]


def get_llm(temperature: float = 0.0) -> ChatGroq:
    """Lazily create a ChatGroq instance using GROQ_API_KEY from environment."""
    api_key = os.getenv("GROQ_API_KEY")
    if not api_key or api_key == "your_api_key_here":
        raise RuntimeError("GROQ_API_KEY is not configured in backend/.env")
    return ChatGroq(
        model=DEFAULT_MODEL,
        api_key=api_key,
        temperature=temperature,
        request_timeout=20.0,
        max_retries=1,
    )


def _normalize_sentiment(value: Optional[str], default: str = "neutral") -> str:
    if not value:
        return default
    cleaned = str(value).strip().lower()
    if cleaned in VALID_SENTIMENTS:
        return cleaned
    if "pos" in cleaned:
        return "positive"
    if "neg" in cleaned:
        return "negative"
    return default


def _normalize_interaction_type(value: Optional[str], default: str = "Meeting") -> str:
    if not value:
        return default
    cleaned = str(value).strip().lower()
    for option in VALID_INTERACTION_TYPES:
        if option.lower() == cleaned or option.lower() in cleaned:
            return option
    if "phone" in cleaned or "call" in cleaned:
        return "Call"
    if "video" in cleaned or "zoom" in cleaned or "teams" in cleaned or "virtual" in cleaned:
        return "Virtual"
    if "mail" in cleaned:
        return "Email"
    return default


def _parse_json_response(raw_content: str) -> dict:
    cleaned = raw_content.replace("```json", "").replace("```", "").strip()
    start = cleaned.find("{")
    end = cleaned.rfind("}")
    if start != -1 and end != -1 and end > start:
        cleaned = cleaned[start : end + 1]
    return json.loads(cleaned)


class LogInteractionSchema(BaseModel):
    hcp_name: str = Field(default="", description="Full name/title of the Healthcare Professional, e.g. 'Dr. Smith'")
    interaction_type: str = Field(default="Meeting", description="One of: Meeting, Call, Email, Virtual, Conference")
    date: str = Field(default="", description="Date in YYYY-MM-DD format; use today if 'today' or unspecified")
    time: str = Field(default="", description="Time in 24-hour HH:MM format; use current time if unspecified")
    attendees: str = Field(default="", description="Other attendees mentioned, comma-separated")
    topics: str = Field(default="", description="Key topics or products discussed")
    materials_shared: str = Field(default="", description="Brochures, PDFs, or materials shared")
    samples: str = Field(default="", description="Samples distributed, or empty string if none")
    sentiment: str = Field(default="neutral", description="Strictly one of: positive, neutral, negative")
    outcomes: str = Field(default="", description="Key outcomes or agreements reached")
    follow_up: str = Field(default="", description="Explicit follow-up actions mentioned by the user")
    ai_suggested_followups: List[str] = Field(
        default_factory=list,
        description="2-3 concise recommended follow-up action items",
    )


class EditInteractionSchema(BaseModel):
    hcp_name: Optional[str] = None
    interaction_type: Optional[str] = None
    date: Optional[str] = None
    time: Optional[str] = None
    attendees: Optional[str] = None
    topics: Optional[str] = None
    materials_shared: Optional[str] = None
    samples: Optional[str] = None
    sentiment: Optional[str] = None
    outcomes: Optional[str] = None
    follow_up: Optional[str] = None
    ai_suggested_followups: Optional[List[str]] = None


class FollowupListSchema(BaseModel):
    suggested_followups: List[str] = Field(
        default_factory=list,
        description="3 concise actionable follow-up suggestions",
    )
    follow_up_text: Optional[str] = Field(
        default=None,
        description="Updated follow_up field text ONLY if the user asked to add/set a follow-up on the form",
    )


class EntitiesSchema(BaseModel):
    hcp_name: str = ""
    therapeutic_area: str = ""
    products_discussed: List[str] = Field(default_factory=list)
    materials_and_samples: List[str] = Field(default_factory=list)
    sentiment: str = "neutral"
    key_signals: List[str] = Field(default_factory=list)


@tool
def log_interaction_tool(
    interaction_text: str,
    existing_data: Annotated[dict, InjectedState("existing_data")] = None,
) -> str:
    """Extract structured HCP interaction details from natural language and populate the interaction form."""
    now = datetime.now()
    today_str = now.strftime("%Y-%m-%d")
    time_str = now.strftime("%H:%M")

    llm = get_llm()
    structured_llm = llm.with_structured_output(LogInteractionSchema)

    prompt = (
        f"Current date: {today_str}. Current time (24h): {time_str}.\n"
        "Extract structured HCP CRM interaction details from the user's description below.\n"
        "Rules:\n"
        f"- If the user says 'today' or omits the date, set date to '{today_str}'.\n"
        f"- If the user omits the time, set time to '{time_str}'.\n"
        "- interaction_type must be one of: Meeting, Call, Email, Virtual, Conference (default Meeting).\n"
        "- sentiment must be lowercase: 'positive', 'neutral', or 'negative'.\n"
        "- Keep fields empty string '' if not mentioned (except date, time, interaction_type, sentiment).\n"
        "- Provide 2-3 concise, practical ai_suggested_followups.\n\n"
        f"Interaction description: {interaction_text}"
    )

    try:
        parsed = structured_llm.invoke(prompt)
        data = parsed.model_dump()
    except Exception:
        raw = llm.invoke(
            prompt
            + "\nReturn ONLY valid JSON matching keys: hcp_name, interaction_type, date, time, "
            "attendees, topics, materials_shared, samples, sentiment, outcomes, follow_up, ai_suggested_followups."
        ).content
        data = _parse_json_response(raw)

    data["date"] = data.get("date") or today_str
    data["time"] = data.get("time") or time_str
    data["interaction_type"] = _normalize_interaction_type(data.get("interaction_type"), "Meeting")
    data["sentiment"] = _normalize_sentiment(data.get("sentiment"), "neutral")
    suggestions = data.pop("ai_suggested_followups", []) or []

    form_updates = {
        "hcp_name": data.get("hcp_name", ""),
        "interaction_type": data.get("interaction_type", "Meeting"),
        "date": data.get("date", today_str),
        "time": data.get("time", time_str),
        "attendees": data.get("attendees", ""),
        "topics": data.get("topics", ""),
        "materials_shared": data.get("materials_shared", ""),
        "samples": data.get("samples", ""),
        "sentiment": data.get("sentiment", "neutral"),
        "outcomes": data.get("outcomes", ""),
        "follow_up": data.get("follow_up", ""),
        "ai_suggested_followups": suggestions[:3],
    }

    return json.dumps(
        {
            "tool": "log_interaction_tool",
            "form_updates": form_updates,
            "ai_suggested_followups": suggestions[:3],
        }
    )


@tool
def edit_interaction_tool(
    edit_instruction: str,
    existing_data: Annotated[dict, InjectedState("existing_data")] = None,
) -> str:
    """Update ONLY the specific fields mentioned in the user's correction/edit instruction while preserving all other fields."""
    current = existing_data or {}
    now = datetime.now()

    llm = get_llm()
    structured_llm = llm.with_structured_output(EditInteractionSchema)

    prompt = (
        f"Current date: {now.strftime('%Y-%m-%d')}.\n"
        f"Current interaction form state:\n{json.dumps(current, indent=2)}\n\n"
        f"User edit instruction: {edit_instruction}\n\n"
        "Rules:\n"
        "- ONLY populate the fields that the user explicitly asked to change, add, or correct.\n"
        "- Leave EVERY unmentioned field as null/None so existing values are preserved.\n"
        "- Set a field to '' ONLY if the user explicitly asks to clear or remove that field.\n"
        "- If sentiment is updated, it MUST be lowercase 'positive', 'neutral', or 'negative'.\n"
        "- If interaction_type is updated, it MUST be one of: Meeting, Call, Email, Virtual, Conference.\n"
        "- If the user asks to add a material/sample/follow-up, append or update that field appropriately."
    )

    try:
        parsed = structured_llm.invoke(prompt)
        raw_updates = parsed.model_dump()
    except Exception:
        raw = llm.invoke(
            prompt + "\nReturn ONLY valid JSON containing ONLY the changed fields."
        ).content
        raw_updates = _parse_json_response(raw)

    form_updates = {}
    for key, val in raw_updates.items():
        if val is None:
            continue
        if key == "sentiment":
            form_updates[key] = _normalize_sentiment(val, current.get("sentiment", "neutral"))
        elif key == "interaction_type":
            form_updates[key] = _normalize_interaction_type(val, current.get("interaction_type", "Meeting"))
        else:
            form_updates[key] = val

    return json.dumps(
        {
            "tool": "edit_interaction_tool",
            "form_updates": form_updates,
            "updated_fields": list(form_updates.keys()),
        }
    )


@tool
def summarize_interaction_tool(
    focus: str = "",
    existing_data: Annotated[dict, InjectedState("existing_data")] = None,
) -> str:
    """Summarize the currently logged HCP interaction or a voice-note/transcript provided by the user."""
    current = existing_data or {}
    llm = get_llm()

    prompt = (
        "Create a clear, concise CRM executive summary (3-5 bullet points) for this HCP interaction.\n"
        f"Current form data:\n{json.dumps(current, indent=2)}\n"
    )
    if focus:
        prompt += f"\nAdditional context / voice note / focus: {focus}\n"

    summary_text = llm.invoke(prompt).content.strip()

    return json.dumps(
        {
            "tool": "summarize_interaction_tool",
            "summary": summary_text,
            "form_updates": {},
        }
    )


@tool
def suggest_followup_tool(
    context: str = "",
    existing_data: Annotated[dict, InjectedState("existing_data")] = None,
) -> str:
    """Generate actionable follow-up suggestions for the current HCP interaction, or add a requested follow-up action."""
    current = existing_data or {}
    llm = get_llm()
    structured_llm = llm.with_structured_output(FollowupListSchema)

    prompt = (
        "Based on the HCP interaction below, generate 3 specific, concise, actionable follow-up items "
        "(under 10 words each, e.g. 'Schedule follow-up meeting in 2 weeks').\n"
        "If the user explicitly asked to ADD or SET a specific follow-up action on the form, "
        "combine it with any existing follow_up text and set follow_up_text; otherwise leave follow_up_text null.\n\n"
        f"Current form data:\n{json.dumps(current, indent=2)}\n"
        f"User request/context: {context}"
    )

    try:
        parsed = structured_llm.invoke(prompt)
        suggestions = parsed.suggested_followups[:3]
        follow_up_text = parsed.follow_up_text
    except Exception:
        raw = llm.invoke(
            prompt + '\nReturn ONLY valid JSON: {"suggested_followups": ["..."], "follow_up_text": null}'
        ).content
        obj = _parse_json_response(raw)
        suggestions = (obj.get("suggested_followups") or [])[:3]
        follow_up_text = obj.get("follow_up_text")

    form_updates = {"ai_suggested_followups": suggestions}
    if follow_up_text:
        form_updates["follow_up"] = follow_up_text

    return json.dumps(
        {
            "tool": "suggest_followup_tool",
            "ai_suggested_followups": suggestions,
            "form_updates": form_updates,
        }
    )


@tool
def extract_entities_tool(
    text: str = "",
    existing_data: Annotated[dict, InjectedState("existing_data")] = None,
) -> str:
    """Extract structured medical & CRM entities (HCP, therapeutic area, products, materials/samples, sentiment, signals)."""
    current = existing_data or {}
    llm = get_llm()
    structured_llm = llm.with_structured_output(EntitiesSchema)

    prompt = (
        "Extract structured medical and CRM entities from the following interaction data and text.\n"
        f"Interaction form data:\n{json.dumps(current, indent=2)}\n"
        f"Additional text: {text}"
    )

    try:
        parsed = structured_llm.invoke(prompt)
        entities = parsed.model_dump()
    except Exception:
        raw = llm.invoke(
            prompt
            + '\nReturn ONLY valid JSON: {"hcp_name":"","therapeutic_area":"","products_discussed":[],'
            '"materials_and_samples":[],"sentiment":"neutral","key_signals":[]}'
        ).content
        entities = _parse_json_response(raw)

    return json.dumps(
        {
            "tool": "extract_entities_tool",
            "entities": entities,
            "form_updates": {},
        }
    )


TOOLS = [
    log_interaction_tool,
    edit_interaction_tool,
    summarize_interaction_tool,
    suggest_followup_tool,
    extract_entities_tool,
]
