"""Compare invoice facts with PO and receipt facts using exact decimal math."""

from dataclasses import dataclass, field
from decimal import Decimal, ROUND_HALF_UP


@dataclass(frozen=True)
class MatchLine:
    product_code: str | None
    description: str
    quantity: Decimal | None
    unit_price: Decimal | None = None
    line_total: Decimal | None = None


@dataclass(frozen=True)
class ReconciliationInput:
    supplier_name: str | None
    invoice_number: str | None
    invoice_po_number: str | None
    invoice_currency: str | None
    invoice_subtotal: Decimal | None
    invoice_tax: Decimal | None
    invoice_total: Decimal | None
    invoice_items: list[MatchLine]
    vendor_name: str | None
    po_number: str | None
    po_vendor_name: str | None
    po_currency: str | None
    po_items: list[MatchLine]
    received_items: list[MatchLine]
    is_duplicate: bool


@dataclass(frozen=True)
class ReconciliationIssueData:
    issue_type: str
    severity: str
    description: str
    expected_value: str | None = None
    actual_value: str | None = None


@dataclass
class ReconciliationOutcome:
    status: str
    match_score: int
    summary: str
    issues: list[ReconciliationIssueData] = field(default_factory=list)


def _clean(value: str | None) -> str:
    """Compare names and codes without case or extra-space differences."""

    return " ".join((value or "").casefold().split())


def _line_key(line: MatchLine) -> str:
    return _clean(line.product_code) or _clean(line.description)


def _money(value: Decimal) -> Decimal:
    return value.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)


def reconcile(data: ReconciliationInput) -> ReconciliationOutcome:
    """Return a rule-based result; the language model does no financial math."""

    issues: list[ReconciliationIssueData] = []
    checks = 0
    passed = 0

    def check(
        is_ok: bool,
        issue_type: str,
        description: str,
        severity: str = "high",
        expected: str | None = None,
        actual: str | None = None,
    ) -> None:
        nonlocal checks, passed
        checks += 1
        if is_ok:
            passed += 1
        else:
            issues.append(
                ReconciliationIssueData(issue_type, severity, description, expected, actual)
            )

    has_vendor = bool(data.vendor_name)
    check(
        has_vendor,
        "vendor_not_found",
        "No company vendor matches the supplier name on this invoice.",
        actual=data.supplier_name,
    )
    if has_vendor:
        check(
            _clean(data.supplier_name) == _clean(data.vendor_name),
            "vendor_name_mismatch",
            "The invoice supplier name does not match the selected vendor.",
            expected=data.vendor_name,
            actual=data.supplier_name,
        )

    has_po = bool(data.po_number)
    check(
        has_po,
        "purchase_order_not_found",
        "No company purchase order matches the number on this invoice.",
        actual=data.invoice_po_number,
    )
    if has_po:
        check(
            _clean(data.invoice_po_number) == _clean(data.po_number),
            "purchase_order_number_mismatch",
            "The invoice purchase order number does not match the selected order.",
            expected=data.po_number,
            actual=data.invoice_po_number,
        )
        if data.vendor_name and data.po_vendor_name:
            check(
                _clean(data.vendor_name) == _clean(data.po_vendor_name),
                "purchase_order_vendor_mismatch",
                "The purchase order belongs to a different vendor than the invoice.",
                expected=data.po_vendor_name,
                actual=data.vendor_name,
            )
        if not data.invoice_currency or not data.po_currency:
            check(
                False,
                "currency_unavailable",
                "The invoice or purchase order is missing its currency.",
                severity="medium",
                expected=data.po_currency,
                actual=data.invoice_currency,
            )
        else:
            check(
                data.invoice_currency.upper() == data.po_currency.upper(),
                "currency_mismatch",
                "The invoice and purchase order use different currencies.",
                expected=data.po_currency,
                actual=data.invoice_currency,
            )

    check(
        not data.is_duplicate,
        "duplicate_invoice",
        "Another invoice already uses this invoice number for the same vendor.",
        expected="A new invoice number",
        actual=data.invoice_number,
    )

    if not data.invoice_items:
        check(False, "invoice_items_missing", "The invoice has no extracted line items.", "medium")
    if has_po and not data.po_items:
        check(False, "purchase_order_items_missing", "The purchase order has no saved line items.", "medium")
    if has_po and not data.received_items:
        check(False, "goods_receipt_missing", "No goods receipt has been recorded for this purchase order.", "medium")

    po_by_key = {_line_key(item): item for item in data.po_items if _line_key(item)}
    received_by_key: dict[str, Decimal] = {}
    for item in data.received_items:
        key = _line_key(item)
        if key and item.quantity is not None:
            received_by_key[key] = received_by_key.get(key, Decimal("0")) + item.quantity

    calculated_subtotal = Decimal("0")
    all_line_amounts_known = bool(data.invoice_items)
    for item in data.invoice_items:
        key = _line_key(item)
        po_item = po_by_key.get(key)
        if item.quantity is None:
            check(
                False,
                "invoice_quantity_missing",
                f"Invoice quantity is missing for '{item.description}'.",
                severity="medium",
            )
        if item.unit_price is None:
            check(
                False,
                "invoice_unit_price_missing",
                f"Invoice unit price is missing for '{item.description}'.",
                severity="medium",
            )
        check(
            po_item is not None,
            "invoice_item_not_in_order",
            f"Invoice item '{item.description}' was not found on the purchase order.",
            actual=item.product_code or item.description,
        )
        if po_item is not None:
            if item.quantity is not None:
                check(
                    item.quantity <= po_item.quantity,
                    "quantity_exceeds_ordered",
                    f"Invoice quantity for '{item.description}' is greater than the ordered quantity.",
                    expected=str(po_item.quantity),
                    actual=str(item.quantity),
                )
            if item.unit_price is not None:
                check(
                    _money(item.unit_price) == _money(po_item.unit_price or Decimal("0")),
                    "unit_price_mismatch",
                    f"Invoice unit price for '{item.description}' differs from the purchase order.",
                    expected=str(po_item.unit_price),
                    actual=str(item.unit_price),
                )

        if data.received_items and item.quantity is not None:
            received_quantity = received_by_key.get(key, Decimal("0"))
            check(
                item.quantity <= received_quantity,
                "quantity_exceeds_received",
                f"Invoice quantity for '{item.description}' is greater than the recorded received quantity.",
                severity="high",
                expected=str(received_quantity),
                actual=str(item.quantity),
            )

        # Calculate each line ourselves whenever quantity and unit price are known.
        calculated_line_total = None
        if item.quantity is not None and item.unit_price is not None:
            calculated_line_total = _money(item.quantity * item.unit_price)
            if item.line_total is not None:
                check(
                    calculated_line_total == _money(item.line_total),
                    "line_total_mismatch",
                    f"The stated line total for '{item.description}' differs from quantity times unit price.",
                    expected=str(calculated_line_total),
                    actual=str(_money(item.line_total)),
                )
        elif item.line_total is not None:
            # Use a printed line total only when the document has no usable quantity-price pair.
            calculated_line_total = _money(item.line_total)

        if calculated_line_total is None:
            all_line_amounts_known = False
        else:
            calculated_subtotal += calculated_line_total

    if data.invoice_subtotal is not None and all_line_amounts_known:
        check(
            _money(calculated_subtotal) == _money(data.invoice_subtotal),
            "invoice_subtotal_mismatch",
            "The invoice subtotal does not equal the sum of its calculated line amounts.",
            expected=str(_money(calculated_subtotal)),
            actual=str(_money(data.invoice_subtotal)),
        )
    total_before_tax = data.invoice_subtotal
    if total_before_tax is None and all_line_amounts_known:
        total_before_tax = calculated_subtotal
    if data.invoice_total is not None and total_before_tax is not None:
        expected_total = _money(total_before_tax + (data.invoice_tax or Decimal("0")))
        check(
            expected_total == _money(data.invoice_total),
            "invoice_total_mismatch",
            "The invoice total does not equal subtotal plus tax.",
            expected=str(expected_total),
            actual=str(_money(data.invoice_total)),
        )
    elif data.invoice_total is None or total_before_tax is None:
        check(
            False,
            "invoice_total_unavailable",
            "The invoice total or subtotal is missing, so the total cannot be checked.",
            severity="medium",
            actual=str(data.invoice_total) if data.invoice_total is not None else None,
        )

    score = round((passed / checks) * 100) if checks else 0
    issue_types = {issue.issue_type for issue in issues}
    if "duplicate_invoice" in issue_types:
        result_status = "duplicate"
    elif issue_types & {
        "vendor_name_mismatch",
        "purchase_order_vendor_mismatch",
        "currency_mismatch",
        "quantity_exceeds_ordered",
        "quantity_exceeds_received",
        "unit_price_mismatch",
        "invoice_total_mismatch",
        "invoice_subtotal_mismatch",
        "line_total_mismatch",
    }:
        result_status = "discrepancy"
    elif issues:
        result_status = "needs_review"
    else:
        result_status = "matched"

    if issues:
        summary = f"Found {len(issues)} issue(s) that need review."
    else:
        summary = "Invoice, purchase order, and received quantities match."
    return ReconciliationOutcome(result_status, score, summary, issues)
