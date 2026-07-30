"""
Purpose: Data models for requests
"""
from typing import Literal, Optional

from pydantic import BaseModel, constr


# Conversation
class ConversationCreate(BaseModel):
    title: Optional[str] = None
    user_id: str = ""  # populated from JWT sub claim in the route handler


class ConversationUpdate(BaseModel):
    title: Optional[str] = None


# Message
class MessageCreate(BaseModel):
    content: constr(min_length=1)
    intent: Optional[str] = None  # personal_medical_qa | general_medical_qa | data_collection; None = auto-classify


class ActionResponse(BaseModel):
    type: Literal["action_response"]
    actionId: str
    decision: Literal["accepted", "rejected"]


# Feedback
class FeedbackCreate(BaseModel):
    type: str  # "like" | "dislike"
    comment: Optional[str] = None
