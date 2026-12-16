"""API response shapes for reconciliation results and their issues."""

from datetime import datetime

from pydantic import BaseModel, ConfigDict


class ReconciliationIssueRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    issue_type: str
    severity: str
    description: str
    expected_value: str | None
    actual_value: str | None


class ReconciliationRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    invoice_id: int
    status: str
    match_score: int
    summary: str
    created_at: datetime
    issues: list[ReconciliationIssueRead]
