"""Run invoice workflow steps and save human decisions."""

import logging
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Literal

from fastapi import HTTPException
from sqlalchemy import select, update
from sqlalchemy.orm import Session

from app.db.models import Invoice, InvoiceItem, WorkflowApproval, WorkflowRun
from app.graphs.invoice_workflow import WorkflowState, build_workflow
from app.services.investigation_service import investigate_issues
from app.services.invoice_extraction import GroqInvoiceExtractor, read_pdf_text
from app.services.invoice_service import apply_extraction
from app.services.reconciliation_service import reconcile_invoice

logger = logging.getLogger(__name__)


def owned_invoice(db: Session, owner_id: int, invoice_id: int, lock: bool = False) -> Invoice:
    query = select(Invoice).where(Invoice.id == invoice_id, Invoice.owner_user_id == owner_id)
    invoice = db.scalar(query.with_for_update() if lock else query)
    if invoice is None:
        raise HTTPException(status_code=404, detail="Invoice not found.")
    return invoice


class InvoiceWorkflowActions:
    """Connect graph steps to the existing invoice services."""

    def __init__(self, db: Session, owner_id: int) -> None:
        self.db = db
        self.owner_id = owner_id

    def extract(self, state: WorkflowState) -> dict:
        invoice = owned_invoice(self.db, self.owner_id, state["invoice_id"])
        has_fields = any([
            invoice.supplier_name, invoice.invoice_number, invoice.invoice_date, invoice.total
        ])
        if has_fields:
            self.db.commit()
            return {"extraction_status": "already_saved"}
        path = invoice.document_path
        # Release the database connection before reading the file or calling GroqCloud.
        self.db.commit()
        try:
            extracted = GroqInvoiceExtractor().extract(read_pdf_text(Path(path).read_bytes()))
        except Exception as exc:
            logger.warning("Workflow extraction failed (%s)", type(exc).__name__)
            return {"extraction_status": "failed"}
        invoice = owned_invoice(self.db, self.owner_id, state["invoice_id"])
        apply_extraction(self.db, invoice, extracted)
        self.db.commit()
        return {"extraction_status": "extracted"}

    def validate(self, state: WorkflowState) -> dict:
        invoice = owned_invoice(self.db, self.owner_id, state["invoice_id"])
        issues = []
        for field in ("supplier_name", "invoice_number", "purchase_order_number",
                      "invoice_date", "currency", "total"):
            if getattr(invoice, field) is None or getattr(invoice, field) == "":
                issues.append(f"Missing {field.replace('_', ' ')}.")
        if invoice.total is not None and invoice.total <= 0:
            issues.append("Invoice total must be greater than zero.")
        items = list(self.db.scalars(
            select(InvoiceItem).where(InvoiceItem.invoice_id == invoice.id)
        ))
        if not items:
            issues.append("No invoice line items were found.")
        for index, item in enumerate(items, start=1):
            if item.quantity is None or item.quantity <= 0 or item.unit_price is None or item.unit_price < 0:
                issues.append(f"Line {index} has a missing or invalid quantity or price.")
        if invoice.review_notes:
            issues.append("Extraction has notes that require review.")
        if state.get("extraction_status") == "failed":
            issues.append("Automatic extraction failed.")
        self.db.commit()
        return {"validation_issues": issues}

    def reconcile(self, state: WorkflowState) -> dict:
        result = reconcile_invoice(self.db, self.owner_id, state["invoice_id"])
        issues = [
            {
                "issue_type": issue.issue_type,
                "severity": issue.severity,
                "description": issue.description,
                "expected_value": issue.expected_value,
                "actual_value": issue.actual_value,
            }
            for issue in result.issues
        ]
        output = {
            "reconciliation_id": result.id,
            "reconciliation_status": result.status,
            "match_score": result.match_score,
            "issues": issues,
        }
        self.db.commit()
        return output

    def investigate(self, state: WorkflowState) -> dict:
        # Only the issue details go to the provider. No document or account credentials are sent.
        facts = {
            "validation_issues": state.get("validation_issues", []),
            "reconciliation_status": state.get("reconciliation_status"),
            "issues": state.get("issues", []),
        }
        return {"investigation": investigate_issues(facts)}


def start_workflow(db: Session, owner_id: int, invoice_id: int) -> WorkflowRun:
    # Lock the invoice while checking for an existing run to prevent duplicate starts.
    owned_invoice(db, owner_id, invoice_id, lock=True)
    active = db.scalar(
        select(WorkflowRun).where(
            WorkflowRun.invoice_id == invoice_id,
            WorkflowRun.status.in_(["running", "awaiting_review"]),
        ).order_by(WorkflowRun.id.desc()).limit(1)
    )
    if active:
        if active.status != "running" or active.updated_at > datetime.now(timezone.utc) - timedelta(minutes=15):
            db.commit()
            return active
        # A worker may have stopped while running. Permit a fresh attempt after 15 minutes.
        active.status = "failed"
    run = WorkflowRun(invoice_id=invoice_id, status="running", state={})
    db.add(run)
    db.commit()
    initial: WorkflowState = {"invoice_id": invoice_id, "run_id": run.id, "phase": "process"}
    try:
        state = build_workflow(InvoiceWorkflowActions(db, owner_id)).invoke(initial)
        # A replacement run may have been started while this worker was stalled.
        run = db.scalar(
            select(WorkflowRun).where(WorkflowRun.id == initial["run_id"])
            .with_for_update().execution_options(populate_existing=True)
        )
        if run is None or run.status != "running":
            db.rollback()
            raise HTTPException(status_code=409, detail="This workflow was replaced. Read the latest run.")
        run.state = dict(state)
        run.status = state["status"]
        db.commit()
        return run
    except Exception as exc:
        db.rollback()
        logger.error("Workflow %s failed (%s)", initial["run_id"], type(exc).__name__)
        failed = db.get(WorkflowRun, initial["run_id"])
        if isinstance(exc, HTTPException) and failed and failed.status != "running":
            raise
        if failed:
            failed.status = "failed"
            db.commit()
        raise HTTPException(status_code=500, detail="Workflow failed. You can try again.") from exc


def get_workflow(db: Session, owner_id: int, run_id: int) -> WorkflowRun:
    run = db.scalar(
        select(WorkflowRun).join(Invoice, WorkflowRun.invoice_id == Invoice.id).where(
            WorkflowRun.id == run_id, Invoice.owner_user_id == owner_id
        )
    )
    if run is None:
        raise HTTPException(status_code=404, detail="Workflow not found.")
    return run


def latest_workflow(db: Session, owner_id: int, invoice_id: int) -> WorkflowRun:
    owned_invoice(db, owner_id, invoice_id)
    run = db.scalar(
        select(WorkflowRun).where(WorkflowRun.invoice_id == invoice_id)
        .order_by(WorkflowRun.id.desc()).limit(1)
    )
    if run is None:
        raise HTTPException(status_code=404, detail="No workflow exists for this invoice.")
    return run


def decide_workflow(
    db: Session, owner_id: int, run_id: int,
    decision: Literal["approved", "rejected"], comments: str | None,
) -> WorkflowRun:
    run = get_workflow(db, owner_id, run_id)
    # Only one reviewer request may claim the saved checkpoint.
    claimed = db.execute(
        update(WorkflowRun).where(WorkflowRun.id == run_id, WorkflowRun.status == "awaiting_review")
        .values(status="deciding").execution_options(synchronize_session=False)
    )
    if claimed.rowcount != 1:
        db.rollback()
        raise HTTPException(status_code=409, detail="This workflow is not awaiting review.")
    try:
        state = dict(run.state)
        state.update({
            "phase": "decision", "decision": decision,
            "reviewer_user_id": owner_id, "decision_comments": comments,
        })
        final = build_workflow(InvoiceWorkflowActions(db, owner_id)).invoke(state)
        run.state = dict(final)
        run.status = final["status"]
        db.add(WorkflowApproval(
            workflow_run_id=run.id, reviewer_user_id=owner_id,
            decision=decision, comments=comments,
        ))
        db.commit()
        return run
    except Exception:
        db.rollback()
        raise
