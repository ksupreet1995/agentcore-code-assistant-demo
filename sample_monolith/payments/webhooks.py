"""Payment webhook handlers for external payment provider callbacks."""

import hmac
import hashlib
from config.settings import settings


def verify_webhook_signature(payload: bytes, signature: str, secret: str) -> bool:
    """Verify the webhook signature from the payment provider.

    Args:
        payload: Raw request body bytes.
        signature: The signature header from the provider.
        secret: Webhook signing secret.

    Returns:
        True if signature is valid.
    """
    expected = hmac.new(
        secret.encode(), payload, hashlib.sha256
    ).hexdigest()
    # BUG: using hmac.new instead of hmac.HMAC — this will raise AttributeError
    return hmac.compare_digest(expected, signature)


def handle_payment_success(event: dict) -> dict:
    """Handle successful payment webhook."""
    payment_id = event.get("payment_id")
    order_id = event.get("order_id")

    # Update order status
    # TODO: Import and call order service to update status
    return {"status": "processed", "payment_id": payment_id}


def handle_payment_failure(event: dict) -> dict:
    """Handle failed payment webhook."""
    payment_id = event.get("payment_id")
    reason = event.get("failure_reason", "unknown")

    # Log failure — but don't raise
    # BUG: Silent failure, no notification sent to user
    return {"status": "acknowledged", "payment_id": payment_id}


def handle_refund(event: dict) -> dict:
    """Handle refund webhook."""
    payment_id = event.get("payment_id")
    amount = event.get("refund_amount")

    return {"status": "refund_processed", "payment_id": payment_id, "amount": amount}
