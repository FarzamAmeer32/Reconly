"""Add PO and receipt lines plus saved reconciliation results."""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = "20261216_0004"
down_revision: Union[str, None] = "20261215_0003"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column(
        "purchase_orders",
        sa.Column("currency", sa.String(length=3), nullable=False, server_default="USD"),
    )
    op.add_column("invoices", sa.Column("purchase_order_number", sa.String(length=80)))
    op.add_column("invoices", sa.Column("vendor_id", sa.Integer()))
    op.add_column("invoices", sa.Column("purchase_order_id", sa.Integer()))
    op.add_column("invoice_items", sa.Column("product_code", sa.String(length=100)))
    op.create_index("ix_invoices_vendor_id", "invoices", ["vendor_id"])
    op.create_index("ix_invoices_purchase_order_id", "invoices", ["purchase_order_id"])
    op.create_foreign_key(
        "fk_invoices_vendor_id_vendors", "invoices", "vendors", ["vendor_id"], ["id"], ondelete="SET NULL"
    )
    op.create_foreign_key(
        "fk_invoices_purchase_order_id_purchase_orders",
        "invoices",
        "purchase_orders",
        ["purchase_order_id"],
        ["id"],
        ondelete="SET NULL",
    )

    op.create_table(
        "purchase_order_items",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("purchase_order_id", sa.Integer(), nullable=False),
        sa.Column("product_code", sa.String(length=100), nullable=False),
        sa.Column("description", sa.String(length=500), nullable=False),
        sa.Column("quantity", sa.Numeric(12, 3), nullable=False),
        sa.Column("unit_price", sa.Numeric(14, 2), nullable=False),
        sa.Column("total_price", sa.Numeric(14, 2), nullable=False),
        sa.ForeignKeyConstraint(["purchase_order_id"], ["purchase_orders.id"], ondelete="CASCADE"),
    )
    op.create_index(
        "ix_purchase_order_items_purchase_order_id", "purchase_order_items", ["purchase_order_id"]
    )
    op.create_table(
        "goods_receipts",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("owner_user_id", sa.Integer(), nullable=False),
        sa.Column("purchase_order_id", sa.Integer(), nullable=False),
        sa.Column("receipt_number", sa.String(length=100), nullable=False),
        sa.Column("received_date", sa.Date(), nullable=False),
        sa.Column("status", sa.String(length=30), nullable=False, server_default="received"),
        sa.Column(
            "created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()
        ),
        sa.ForeignKeyConstraint(["owner_user_id"], ["users.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["purchase_order_id"], ["purchase_orders.id"], ondelete="CASCADE"),
        sa.UniqueConstraint("owner_user_id", "receipt_number", name="uq_receipts_owner_number"),
    )
    op.create_index("ix_goods_receipts_owner_user_id", "goods_receipts", ["owner_user_id"])
    op.create_index("ix_goods_receipts_purchase_order_id", "goods_receipts", ["purchase_order_id"])
    op.create_table(
        "goods_receipt_items",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("goods_receipt_id", sa.Integer(), nullable=False),
        sa.Column("product_code", sa.String(length=100), nullable=False),
        sa.Column("description", sa.String(length=500), nullable=False),
        sa.Column("received_quantity", sa.Numeric(12, 3), nullable=False),
        sa.ForeignKeyConstraint(["goods_receipt_id"], ["goods_receipts.id"], ondelete="CASCADE"),
    )
    op.create_index(
        "ix_goods_receipt_items_goods_receipt_id", "goods_receipt_items", ["goods_receipt_id"]
    )
    op.create_table(
        "reconciliation_results",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("invoice_id", sa.Integer(), nullable=False),
        sa.Column("status", sa.String(length=30), nullable=False),
        sa.Column("match_score", sa.Integer(), nullable=False),
        sa.Column("summary", sa.Text(), nullable=False),
        sa.Column(
            "created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()
        ),
        sa.ForeignKeyConstraint(["invoice_id"], ["invoices.id"], ondelete="CASCADE"),
    )
    op.create_index("ix_reconciliation_results_invoice_id", "reconciliation_results", ["invoice_id"])
    op.create_table(
        "reconciliation_issues",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("reconciliation_id", sa.Integer(), nullable=False),
        sa.Column("issue_type", sa.String(length=50), nullable=False),
        sa.Column("severity", sa.String(length=20), nullable=False),
        sa.Column("description", sa.Text(), nullable=False),
        sa.Column("expected_value", sa.String(length=255)),
        sa.Column("actual_value", sa.String(length=255)),
        sa.ForeignKeyConstraint(
            ["reconciliation_id"], ["reconciliation_results.id"], ondelete="CASCADE"
        ),
    )
    op.create_index(
        "ix_reconciliation_issues_reconciliation_id",
        "reconciliation_issues",
        ["reconciliation_id"],
    )


def downgrade() -> None:
    op.drop_index("ix_reconciliation_issues_reconciliation_id", table_name="reconciliation_issues")
    op.drop_table("reconciliation_issues")
    op.drop_index("ix_reconciliation_results_invoice_id", table_name="reconciliation_results")
    op.drop_table("reconciliation_results")
    op.drop_index("ix_goods_receipt_items_goods_receipt_id", table_name="goods_receipt_items")
    op.drop_table("goods_receipt_items")
    op.drop_index("ix_goods_receipts_purchase_order_id", table_name="goods_receipts")
    op.drop_index("ix_goods_receipts_owner_user_id", table_name="goods_receipts")
    op.drop_table("goods_receipts")
    op.drop_index("ix_purchase_order_items_purchase_order_id", table_name="purchase_order_items")
    op.drop_table("purchase_order_items")
    op.drop_constraint("fk_invoices_purchase_order_id_purchase_orders", "invoices", type_="foreignkey")
    op.drop_constraint("fk_invoices_vendor_id_vendors", "invoices", type_="foreignkey")
    op.drop_index("ix_invoices_purchase_order_id", table_name="invoices")
    op.drop_index("ix_invoices_vendor_id", table_name="invoices")
    op.drop_column("invoice_items", "product_code")
    op.drop_column("invoices", "purchase_order_id")
    op.drop_column("invoices", "vendor_id")
    op.drop_column("invoices", "purchase_order_number")
    op.drop_column("purchase_orders", "currency")
