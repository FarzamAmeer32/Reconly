"""API fields for invoice workflow progress and decisions."""

from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field


class WorkflowDecision(BaseModel):
    decision: Literal["approved", "rejected"]
    comments: str | None = Field(default=None, max_length=2000)


class WorkflowResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    invoice_id: int
    status: str
    state: dict[str, Any]
    created_at: datetime
    updated_at: datetime
