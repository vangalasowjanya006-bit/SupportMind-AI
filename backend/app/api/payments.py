import json

from fastapi import APIRouter, Depends, Header, Request
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.core.exceptions import ProviderUnavailableError, ValidationAppError
from app.database.session import get_db
from app.models import User
from app.schemas.operations import PaymentProviderStatusResponse
from app.services.payment_service import (
    get_payment_provider_status,
    record_webhook_event,
    verify_webhook_signature,
)

router = APIRouter(prefix="/api/payments", tags=["Payments"])


@router.get("/status", response_model=PaymentProviderStatusResponse)
def payment_status(_user: User = Depends(get_current_user)) -> PaymentProviderStatusResponse:
    return get_payment_provider_status()


@router.post("/webhooks/{provider}")
async def handle_payment_webhook(
    provider: str,
    request: Request,
    db: Session = Depends(get_db),
    x_webhook_signature: str | None = Header(default=None),
) -> dict:
    status_info = get_payment_provider_status()
    if not status_info.configured or not status_info.webhook_configured:
        raise ProviderUnavailableError(
            "Payment webhook endpoint is inactive because no payment provider secret is configured."
        )

    raw_body = await request.body()
    verify_webhook_signature(raw_body, x_webhook_signature)

    try:
        payload = json.loads(raw_body.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise ValidationAppError("Invalid JSON webhook payload.") from exc

    event_id = str(payload.get("id") or payload.get("event_id") or "")
    event_type = str(payload.get("type") or payload.get("event_type") or "unknown")
    if not event_id:
        raise ValidationAppError("Webhook payload missing event identifier.")

    _event, created = record_webhook_event(
        db,
        provider=provider,
        event_id=event_id,
        event_type=event_type,
        payload=payload,
        signature_verified=True,
    )
    return {
        "received": True,
        "duplicate": not created,
        "event_id": event_id,
    }
