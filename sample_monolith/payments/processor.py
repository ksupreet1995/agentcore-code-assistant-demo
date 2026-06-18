"""Payment processing logic."""

import uuid
from datetime import datetime, timezone
from typing import Optional
from config.settings import settings


# In-memory payment records
_payments_db: dict = {
    "pay_001": {
        "id": "pay_001", "order_id": "ord_001", "amount": 59.98,
        "status": "completed", "method": "card", "created_at": "2024-01-15T10:00:00Z"
    },
    "pay_002": {
        "id": "pay_002", "order_id": "ord_002", "amount": 179.96,
        "status": "completed", "method": "card", "created_at": "2024-02-20T14:30:00Z"
    },
}


def process_payment(order_id: str, amount: float, method: str = "card") -> dict:
    """Process a payment for an order.

    Args:
        order_id: The order to charge for.
        amount: Amount to charge.
        method: Payment method (card, bank_transfer, wallet).

    Returns:
        Payment record with status.
    """
    payment_id = f"pay_{uuid.uuid4().hex[:8]}"

    # In production: call external payment gateway (Stripe, etc.)
    # For now, simulate success
    payment = {
        "id": payment_id,
        "order_id": order_id,
        "amount": amount,
        "status": "completed",
        "method": method,
        "created_at": datetime.now(timezone.utc).isoformat(),
    }

    _payments_db[payment_id] = payment
    return payment


def get_payment_status(payment_id: str) -> Optional[dict]:
    """Get payment status by ID."""
    return _payments_db.get(payment_id)


def refund_payment(payment_id: str) -> Optional[dict]:
    """Refund a completed payment."""
    payment = _payments_db.get(payment_id)
    if not payment:
        return None
    if payment["status"] != "completed":
        raise ValueError(f"Cannot refund payment in '{payment['status']}' status")
    payment["status"] = "refunded"
    return payment
