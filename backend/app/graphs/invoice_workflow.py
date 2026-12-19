"""The order of steps for an invoice, including the human review checkpoint."""

from typing import Any, Literal, Protocol, TypedDict

from langgraph.graph import END, START, StateGraph


class WorkflowState(TypedDict, total=False):
    invoice_id: int
    run_id: int
    phase: Literal["process", "decision"]
    status: str
    extraction_status: str
    validation_issues: list[str]
    reconciliation_id: int
    reconciliation_status: str
    match_score: int
    issues: list[dict[str, Any]]
    investigation: dict[str, Any] | None
    decision: Literal["approved", "rejected"]
    reviewer_user_id: int
    decision_comments: str | None


class WorkflowActions(Protocol):
    def extract(self, state: WorkflowState) -> dict: ...
    def validate(self, state: WorkflowState) -> dict: ...
    def reconcile(self, state: WorkflowState) -> dict: ...
    def investigate(self, state: WorkflowState) -> dict: ...


def build_workflow(actions: WorkflowActions):
    """Build a graph whose business steps are supplied by the service."""
    graph = StateGraph(WorkflowState)
    graph.add_node("extract", actions.extract)
    graph.add_node("validate", actions.validate)
    graph.add_node("reconcile", actions.reconcile)
    graph.add_node("investigate", actions.investigate)

    def human_review(state: WorkflowState) -> dict:
        # Stop here. A person must submit a decision through the API.
        return {"status": "awaiting_review"}

    def finalize(state: WorkflowState) -> dict:
        if state.get("decision") not in ("approved", "rejected"):
            raise ValueError("A valid human decision is required.")
        return {"status": state["decision"]}

    graph.add_node("human_review", human_review)
    graph.add_node("finalize", finalize)
    # A later decision starts from the saved state and never repeats extraction.
    graph.add_conditional_edges(
        START, lambda state: state["phase"],
        {"process": "extract", "decision": "finalize"},
    )
    graph.add_edge("extract", "validate")
    graph.add_conditional_edges(
        "validate",
        lambda state: "investigate" if state["validation_issues"] else "reconcile",
        {"investigate": "investigate", "reconcile": "reconcile"},
    )
    graph.add_conditional_edges(
        "reconcile",
        lambda state: "review" if state["reconciliation_status"] == "matched" else "investigate",
        {"review": "human_review", "investigate": "investigate"},
    )
    graph.add_edge("investigate", "human_review")
    graph.add_edge("human_review", END)
    graph.add_edge("finalize", END)
    return graph.compile()
