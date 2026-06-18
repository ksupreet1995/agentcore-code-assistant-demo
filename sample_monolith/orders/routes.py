"""Order REST API endpoints."""

from auth.middleware import require_auth
from . import service


class router:
    """Order routes."""

    @staticmethod
    @require_auth
    def list_orders(request):
        """GET /api/orders — List orders for current user (or all for admin)."""
        user_id = request.query_params.get("user_id")
        status = request.query_params.get("status")

        # Non-admin users can only see their own orders
        if request.user.get("role") != "admin" and not user_id:
            user_id = request.user["sub"]

        orders = service.list_orders(user_id=user_id, status=status)
        return {"orders": orders, "total": len(orders)}

    @staticmethod
    @require_auth
    def get_order(request, order_id: str):
        """GET /api/orders/{id} — Get order details."""
        order = service.get_order(order_id)
        if not order:
            return {"error": "Order not found"}, 404

        # Users can only view their own orders
        if (request.user.get("role") != "admin"
                and order["user_id"] != request.user["sub"]):
            return {"error": "Forbidden"}, 403

        return order

    @staticmethod
    @require_auth
    def create_order(request):
        """POST /api/orders — Create a new order."""
        body = request.json
        user_id = body.get("user_id", request.user["sub"])
        items = body.get("items", [])

        if not items:
            return {"error": "Order must contain at least one item"}, 400

        try:
            order = service.create_order(user_id=user_id, items=items)
            return order, 201
        except Exception as e:
            # BUG: Catches all exceptions silently
            return {"error": str(e)}, 500
