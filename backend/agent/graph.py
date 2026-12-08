import json
from datetime import datetime
from typing import Annotated, Any, Sequence, TypedDict

from langchain_core.messages import AIMessage, BaseMessage, HumanMessage, SystemMessage, ToolMessage
from langgraph.graph import END, StateGraph
from langgraph.graph.message import add_messages
from langgraph.prebuilt import ToolNode, tools_condition

from agent.tools import TOOLS, get_llm


class AgentState(TypedDict):
    messages: Annotated[Sequence[BaseMessage], add_messages]
    existing_data: dict[str, Any]


SYSTEM_PROMPT_TEMPLATE = """You are an AI CRM Assistant for Life Sciences field representatives logging Healthcare Professional (HCP) interactions.
Today's date is {today} and current time is {now_time}.

You control the "Log HCP Interaction" form on the left side of the screen via your 5 LangGraph tools:
1. `log_interaction_tool` — Use when the user describes a new interaction (even if they mention follow-ups, materials, or sentiment inside the description).
2. `edit_interaction_tool` — Use when the form already has data and the user wants to correct, change, update, or add specific fields (e.g., "Sorry, the name was actually Dr. John and the sentiment was negative").
3. `summarize_interaction_tool` — Use when the user asks to summarize the interaction or summarize from a voice note.
4. `suggest_followup_tool` — Use when the user asks for follow-up suggestions or asks to add a follow-up action.
5. `extract_entities_tool` — Use when the user asks to extract medical/CRM entities or insights.

Current form state:
{existing_data}

Guidelines:
- Always pick the single best tool (or tools) for the user's intent using the full meaning of their message, never just a single keyword.
- After a tool executes, respond concisely and clearly using short bullet points and **bold** labels (avoid markdown tables).
  - When `log_interaction_tool` succeeds, confirm with a friendly message starting with `✅ **Interaction logged successfully!**` and mention the populated fields, then offer to suggest follow-up actions.
  - When `edit_interaction_tool` succeeds, confirm which fields were updated while keeping the rest intact.
  - When `summarize_interaction_tool`, `suggest_followup_tool`, or `extract_entities_tool` executes, present the results clearly.
- If the user greets you or asks for help without describing an interaction, briefly explain how they can log or edit an interaction via chat (no tool call needed).
"""


def agent_node(state: AgentState) -> dict:
    llm = get_llm(temperature=0.0).bind_tools(TOOLS)
    now = datetime.now()
    sys_msg = SystemMessage(
        content=SYSTEM_PROMPT_TEMPLATE.format(
            today=now.strftime("%Y-%m-%d"),
            now_time=now.strftime("%H:%M"),
            existing_data=json.dumps(state.get("existing_data") or {}, indent=2),
        )
    )
    response = llm.invoke([sys_msg, *state["messages"]])
    return {"messages": [response]}


def build_graph():
    builder = StateGraph(AgentState)
    builder.add_node("agent", agent_node)
    builder.add_node("tools", ToolNode(TOOLS))

    builder.set_entry_point("agent")
    builder.add_conditional_edges("agent", tools_condition)
    builder.add_edge("tools", "agent")
    return builder.compile()


graph = build_graph()


def run_agent(payload: dict) -> dict:
    """Invoke the LLM-driven LangGraph workflow and extract structured updates + reply."""
    user_message = (payload.get("message") or "").strip()
    if not user_message:
        raise ValueError("Message cannot be empty.")

    existing_data = payload.get("existing_data") or {}
    history_items = payload.get("history") or []

    messages: list[BaseMessage] = []
    for item in history_items[-6:]:
        role = item.get("role") if isinstance(item, dict) else getattr(item, "role", None)
        content = item.get("content") if isinstance(item, dict) else getattr(item, "content", "")
        if not content:
            continue
        if role == "user":
            messages.append(HumanMessage(content=content))
        elif role in ("assistant", "ai"):
            messages.append(AIMessage(content=content))

    messages.append(HumanMessage(content=user_message))

    result = graph.invoke(
        {
            "messages": messages,
            "existing_data": existing_data,
        }
    )

    form_updates: dict[str, Any] = {}
    tools_used: list[str] = []
    tool_outputs: dict[str, Any] = {}
    assistant_reply = ""

    for msg in result.get("messages", []):
        if isinstance(msg, ToolMessage):
            try:
                parsed = json.loads(msg.content)
            except Exception:
                continue
            tool_name = parsed.get("tool")
            if tool_name:
                tools_used.append(tool_name)
                tool_outputs[tool_name] = parsed
            if isinstance(parsed.get("form_updates"), dict):
                form_updates.update(parsed["form_updates"])
        elif isinstance(msg, AIMessage) and msg.content and not msg.tool_calls:
            assistant_reply = msg.content.strip()

    if not assistant_reply:
        assistant_reply = "Done."

    return {
        "reply": assistant_reply,
        "form_updates": form_updates,
        "tools_used": tools_used,
        "summary": (tool_outputs.get("summarize_interaction_tool") or {}).get("summary"),
        "entities": (tool_outputs.get("extract_entities_tool") or {}).get("entities"),
        "ai_suggested_followups": form_updates.get("ai_suggested_followups"),
    }
