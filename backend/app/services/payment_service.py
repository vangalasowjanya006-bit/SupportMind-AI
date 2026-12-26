"""Clean payment-provider integration boundary (honest reporting, secure HMAC webhooks).

No payment provider is invented or faked. When credentials are missing, the service
clearly reports `configured=False` and refuses fake payment-success execution.
"""

import hashlib
import hmac
import json
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.exceptions import ConflictError, ProviderUnavailableError, UnauthorizedError
from app.models import PaymentWebhookEvent
from app.schemas.operations import PaymentProviderStatusResponse


def get_payment_provider_status() -> PaymentProviderStatusResponse:
    settings = get_settings()
    provider = settings.payment_provider.strip()
    configured = bool(provider and settings.payment_api_key.strip() and settings.payment_mode != "none")
    webhook_configured = bool(settings.payment_webhook_secret.strip())

    if configured:
        msg = (
            f"Payment provider '{provider}' is configured in '{settings.payment_mode}' mode."
        )
    else:
        msg = (
            "No live or sandbox payment provider is configured. Real payment capture and "
            "external refund transfers are disabled. Approved refunds can only execute in "
            "clearly labelled simulated mode until provider credentials are supplied."
        )

    return PaymentProviderStatusResponse(
        configured=configured,
        provider=provider or None,
        mode=settings.payment_mode if configured else "none",
        simulated_execution_mode=settings.simulated_execution_mode,
        webhook_configured=webhook_configured,
        message=msg,
        required_env_vars=[
            "PAYMENT_PROVIDER",
            "PAYMENT_MODE",
            "PAYMENT_API_KEY",
            "PAYMENT_WEBHOOK_SECRET",
        ],
    )


def verify_webhook_signature(raw_body: bytes, signature_header: str | None) -> bool:
    secret = get_settings().payment_webhook_secret.strip()
    if not secret:
        raise ProviderUnavailableError(
            "Payment webhook verification is not configured (PAYMENT_WEBHOOK_SECRET is missing)."
        )
    if not signature_header:
        raise UnauthorizedError("Missing webhook signature header.")
    expected = hmac.new(secret.encode("utf-8"), raw_body, hashlib.sha256).hexdigest()
    provided = signature_header.strip().removeprefix("sha256=")
    if not hmac.compare_digest(expected, provided):
        raise UnauthorizedError("Invalid webhook signature.")
    return True


def record_webhook_event(
    db: Session,
    *,
    provider: str,
    event_id: str,
    event_type: str,
    payload: dict[str, Any],
    signature_verified: bool,
) -> tuple[PaymentWebhookEvent, bool]:
    """Idempotently persist a verified provider webhook event. Returns (event, created)."""
    existing = db.scalar(
        select(PaymentWebhookEvent).where(PaymentWebhookEvent.event_id == event_id)
    )
    if existing is not None:
        return existing, False

    event = PaymentWebhookEvent(
        provider=provider.lower().strip(),
        event_id=event_id,
        event_type=event_type,
        signature_verified=signature_verified,
        processed=True,
        payload_json=json.dumps(payload, sort_keys=True, default=str),
    )
    db.add(event)
    db.commit()
    return event, True


def require_payment_provider_if_live() -> None:
    """Block claims of real payment execution when no provider is configured."""
    settings = get_settings()
    if not settings.simulated_execution_mode:
        status = get_payment_provider_status()
        if not status.configured:
            raise ConflictError(
                "Real payment execution requested, but no payment provider is configured."
            )
