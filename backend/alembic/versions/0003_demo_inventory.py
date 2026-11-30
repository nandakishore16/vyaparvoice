"""Seed demonstration inventory.

Revision ID: 0003_demo_inventory
Revises: b82b8900c4f1
"""

from alembic import op
import sqlalchemy as sa


revision = "0003_demo_inventory"
down_revision = "b82b8900c4f1"
branch_labels = None
depends_on = None


def upgrade():
    connection = op.get_bind()

    products = [
        ("00000000-0000-4000-8000-000000000001", "Rice", "kg", 50, 6000),
        ("00000000-0000-4000-8000-000000000002", "Sugar", "kg", 30, 4500),
        ("00000000-0000-4000-8000-000000000003", "Milk", "litre", 20, 3000),
        ("00000000-0000-4000-8000-000000000004", "Biscuits", "piece", 100, 1000),
        ("00000000-0000-4000-8000-000000000005", "Cooking Oil", "litre", 25, 15000),
    ]

    statement = sa.text("""
        INSERT INTO products
            (id, name, unit, stock, price_paise)
        VALUES
            (:id, :name, :unit, :stock, :price)
        ON CONFLICT (name) DO NOTHING
    """)

    for product_id, name, unit, stock, price in products:
        connection.execute(statement, {
            "id": product_id,
            "name": name,
            "unit": unit,
            "stock": stock,
            "price": price,
        })


def downgrade():
    # Preserve inventory and financial history.
    pass
