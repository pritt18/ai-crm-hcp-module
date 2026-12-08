from typing import List, Optional
from pydantic import BaseModel, Field


class InteractionData(BaseModel):
    """Structured CRM interaction fields matching the Log HCP Interaction form."""

    id: Optional[str] = None
    hcp_name: str = ""
    interaction_type: str = "Meeting"
    date: str = ""
    time: str = ""
    attendees: str = ""
    topics: str = ""
    materials_shared: str = ""
    samples: str = ""
    sentiment: str = "neutral"
    outcomes: str = ""
    follow_up: str = ""
    ai_suggested_followups: List[str] = Field(default_factory=list)


class ChatMessageItem(BaseModel):
    role: str
    content: str


class ChatRequest(BaseModel):
    message: str
    existing_data: Optional[dict] = Field(default_factory=dict)
    history: Optional[List[ChatMessageItem]] = Field(default_factory=list)
    interaction_id: Optional[str] = None
