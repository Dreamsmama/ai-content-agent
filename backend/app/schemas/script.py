from __future__ import annotations
from datetime import datetime
from typing import Optional
from pydantic import BaseModel


class ScriptGenerateRequest(BaseModel):
    topic_id: int
    topic_title: Optional[str] = None


class ScriptResponse(BaseModel):
    id: int
    topic_id: int
    short_script: Optional[str] = None
    medium_script: Optional[str] = None
    long_script: Optional[str] = None
    created_at: datetime

    model_config = {"from_attributes": True}


class ScriptWithTopic(ScriptResponse):
    topic_title: str = ""
