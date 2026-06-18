"""Order business logic / service layer."""

from typing import Optional
from .models import Order, OrderItem
import uuid


# In-memory orders store
_orders_db: dict[str, Order] = {
    "ord_001": Order(
        id="ord_001", user_id="usr_002",
        items=[OrderItem("prod_1", "Widget Pro", 2, 29.99)],
        status="delivered", payment_id="pay_001"
    ),
    "ord_002": Order(
        id="ord_002", user_id="usr_002",
        items=[
            OrderItem("prod_2", "Gadget X", 1, 149.99),
            OrderItem("prod_3", "Cable USB-C", 3, 9.99),
        ],
        status="shipped", payment_id="pay_002"
    ),
    "ord_003": Order(
        id="ord_003", user_id="usr_003",
        items=[OrderItem("prod_1", "Widget Pro", 5, 29.99)],
        status="pending"
    ),
}


def list_orders(user_id: Optional[str] = None, status: Optional[str] = None) -> list[dict]:
    """List orders with optional filtering."""
    orders = list(_orders_db.values())

    if user_id:
        orders = [o for o in orders if o.user_id == user_id]
    if status:
        orders = [o for o in orders if o.status == status]

    return [o.to_dict() for o in orders]


def get_order(order_id: str) -> Optional[dict]:
    """Get a single order by ID."""
    order = _orders_db.get(order_id)
    return order.to_dict() if order else None


def create_order(user_id: str, items: list[dict]) -> dict:
    """Create a new order."""
    order_id = f"ord_{uuid.uuid4().hex[:8]}"
    order_items = [
        OrderItem(
            product_id=item["product_id"],
            name=item.get("name", "Unknown"),
            quantity=item.get("quantity", 1),
            unit_price=item.get("unit_price", 0.0),
        )
        for item in items
    ]
    order = Order(id=order_id, user_id=user_id, items=order_items)
    _orders_db[order_id] = order
    return order.to_dict()


def cancel_order(order_id: str) -> Optional[dict]:
    """Cancel an order (only if pending)."""
    order = _orders_db.get(order_id)
    if not order:
        return None
    if order.status != "pending":
        raise ValueError(f"Cannot cancel order in '{order.status}' status")
    order.status = "cancelled"
    return order.to_dict()
