"""Email notification service."""

import logging
from typing import Optional
from config.settings import settings

logger = logging.getLogger(__name__)


def send_email(
    to: str,
    subject: str,
    body: str,
    html_body: Optional[str] = None,
    from_addr: str = "noreply@company.com",
) -> dict:
    """Send an email notification.

    Args:
        to: Recipient email address.
        subject: Email subject line.
        body: Plain text body.
        html_body: Optional HTML body.
        from_addr: Sender address.

    Returns:
        Dict with send status and message_id.
    """
    # In production: call SendGrid/SES API
    logger.info(f"Sending email to {to}: {subject}")

    # Simulate API call
    return {
        "status": "sent",
        "message_id": f"msg_{hash(to + subject) % 100000:05d}",
        "to": to,
        "subject": subject,
    }


def send_order_confirmation(user_email: str, order_id: str, total: float) -> dict:
    """Send order confirmation email."""
    subject = f"Order Confirmed: {order_id}"
    body = f"Your order {order_id} for ${total:.2f} has been confirmed."
    return send_email(to=user_email, subject=subject, body=body)


def send_password_reset(user_email: str, reset_token: str) -> dict:
    """Send password reset email."""
    subject = "Password Reset Request"
    body = f"Use this token to reset your password: {reset_token}"
    # BUG: Including raw token in email body — should be a link with short-lived token
    return send_email(to=user_email, subject=subject, body=body)
