"""Order data models."""

from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Optional


@dataclass
class OrderItem:
    """A single item in an order."""

    product_id: str
    name: str
    quantity: int
    unit_price: float

    @property
    def total_price(self) -> float:
        return self.quantity * self.unit_price


@dataclass
class Order:
    """Represents a customer order."""

    id: str
    user_id: str
    items: list[OrderItem]
    status: str = "pending"  # pending, confirmed, shipped, delivered, cancelled
    created_at: datetime = field(default_factory=lambda: datetime.now(timezone.utc))
    updated_at: Optional[datetime] = None
    payment_id: Optional[str] = None
    shipping_address: Optional[str] = None

    @property
    def total_amount(self) -> float:
        return sum(item.total_price for item in self.items)

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "user_id": self.user_id,
            "items": [
                {"product_id": i.product_id, "name": i.name,
                 "quantity": i.quantity, "unit_price": i.unit_price}
                for i in self.items
            ],
            "status": self.status,
            "total_amount": self.total_amount,
            "created_at": self.created_at.isoformat(),
            "payment_id": self.payment_id,
        }
