"""Start invoice workflows, view progress, and submit a human decision."""

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.db.models import User, WorkflowRun
from app.db.session import get_db
from app.dependencies.auth import get_current_user
from app.schemas.workflow import WorkflowDecision, WorkflowResponse
from app.services.workflow_service import (
    decide_workflow,
    get_workflow,
    latest_workflow,
    start_workflow,
)

router = APIRouter(tags=["invoice workflows"])


@router.post("/invoices/{invoice_id}/workflow", response_model=WorkflowResponse)
def run_invoice_workflow(
    invoice_id: int, db: Session = Depends(get_db), user: User = Depends(get_current_user)
) -> WorkflowRun:
    return start_workflow(db, user.id, invoice_id)


@router.get("/invoices/{invoice_id}/workflow", response_model=WorkflowResponse)
def get_invoice_workflow(
    invoice_id: int, db: Session = Depends(get_db), user: User = Depends(get_current_user)
) -> WorkflowRun:
    return latest_workflow(db, user.id, invoice_id)


@router.get("/workflows/{run_id}", response_model=WorkflowResponse)
def read_workflow(
    run_id: int, db: Session = Depends(get_db), user: User = Depends(get_current_user)
) -> WorkflowRun:
    return get_workflow(db, user.id, run_id)


@router.post("/workflows/{run_id}/decision", response_model=WorkflowResponse)
def submit_decision(
    run_id: int, body: WorkflowDecision,
    db: Session = Depends(get_db), user: User = Depends(get_current_user),
) -> WorkflowRun:
    return decide_workflow(db, user.id, run_id, body.decision, body.comments)
