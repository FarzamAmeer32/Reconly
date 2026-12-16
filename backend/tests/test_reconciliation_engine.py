"""Unit tests for exact, repeatable reconciliation rules."""

from decimal import Decimal

from app.services.reconciliation_engine import MatchLine, ReconciliationInput, reconcile


def complete_match(**changes) -> ReconciliationInput:
    values = {
        "supplier_name": "Northwind Supplies",
        "invoice_number": "INV-100",
        "invoice_po_number": "PO-100",
        "invoice_currency": "USD",
        "invoice_subtotal": Decimal("20.00"),
        "invoice_tax": Decimal("0.00"),
        "invoice_total": Decimal("20.00"),
        "invoice_items": [
            MatchLine("SKU-1", "Paper", Decimal("2"), Decimal("10.00"), Decimal("20.00"))
        ],
        "vendor_name": "Northwind Supplies",
        "po_number": "PO-100",
        "po_vendor_name": "Northwind Supplies",
        "po_currency": "USD",
        "po_items": [
            MatchLine("SKU-1", "Paper", Decimal("3"), Decimal("10.00"), Decimal("30.00"))
        ],
        "received_items": [MatchLine("SKU-1", "Paper", Decimal("2"))],
        "is_duplicate": False,
    }
    values.update(changes)
    return ReconciliationInput(**values)


def test_reconcile_returns_full_match_for_matching_records() -> None:
    result = reconcile(complete_match())
    assert result.status == "matched"
    assert result.match_score == 100
    assert result.issues == []


def test_reconcile_flags_quantity_above_received_amount() -> None:
    invoice_line = MatchLine(
        "SKU-1", "Paper", Decimal("3"), Decimal("10.00"), Decimal("30.00")
    )
    result = reconcile(
        complete_match(
            invoice_subtotal=Decimal("30.00"),
            invoice_total=Decimal("30.00"),
            invoice_items=[invoice_line],
            received_items=[MatchLine("SKU-1", "Paper", Decimal("2"))],
        )
    )
    assert result.status == "discrepancy"
    assert "quantity_exceeds_received" in {issue.issue_type for issue in result.issues}


def test_reconcile_marks_duplicate_invoice_for_review() -> None:
    result = reconcile(complete_match(is_duplicate=True))
    assert result.status == "duplicate"
    assert "duplicate_invoice" in {issue.issue_type for issue in result.issues}


def test_reconcile_checks_reported_line_total_against_calculated_amount() -> None:
    invoice_line = MatchLine(
        "SKU-1", "Paper", Decimal("2"), Decimal("10.00"), Decimal("19.00")
    )
    result = reconcile(complete_match(invoice_items=[invoice_line]))
    assert result.status == "discrepancy"
    assert "line_total_mismatch" in {issue.issue_type for issue in result.issues}


def test_reconcile_checks_price_and_both_quantity_limits() -> None:
    invoice_line = MatchLine(
        "SKU-1", "Paper", Decimal("4"), Decimal("11.00"), Decimal("44.00")
    )
    result = reconcile(
        complete_match(
            invoice_subtotal=Decimal("44.00"),
            invoice_total=Decimal("44.00"),
            invoice_items=[invoice_line],
        )
    )
    issue_types = {issue.issue_type for issue in result.issues}
    assert result.status == "discrepancy"
    assert "unit_price_mismatch" in issue_types
    assert "quantity_exceeds_ordered" in issue_types
    assert "quantity_exceeds_received" in issue_types


def test_reconcile_adds_tax_to_the_subtotal_for_total_check() -> None:
    result = reconcile(
        complete_match(invoice_tax=Decimal("2.00"), invoice_total=Decimal("22.00"))
    )
    assert result.status == "matched"
    assert result.match_score == 100


def test_reconcile_uses_needs_review_when_order_reference_is_missing() -> None:
    result = reconcile(complete_match(invoice_po_number=None, po_number=None, po_items=[]))
    assert result.status == "needs_review"
    assert "purchase_order_not_found" in {issue.issue_type for issue in result.issues}
