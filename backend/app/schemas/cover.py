from __future__ import annotations
from datetime import datetime
from typing import Any, List
from pydantic import BaseModel


class CoverGenerateRequest(BaseModel):
    topic_id: int
    script_preview: str = ""


class CoverSuggestion(BaseModel):
    title: str
    cover_text: str
    cover_subtitle: str = ""
    description: str
    style: str = ""
    image_prompt: str = ""


class CoverResponse(BaseModel):
    id: int
    topic_id: int
    suggestions: List[Any]
    created_at: datetime

    model_config = {"from_attributes": True}
