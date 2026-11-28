"""FastAPI Router for Billing, Plans, Sandbox Checkout, and Idempotent Signature-Verified Webhooks."""

from __future__ import annotations

import hashlib
from datetime import datetime, timedelta, timezone
from typing import Annotated, Any

from fastapi import APIRouter, Depends, Header, HTTPException, Request, status
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from src.core.config.settings import settings
from src.domain.auth.models import User
from src.domain.billing.models import AuditLog, BillingWebhookEvent, Subscription, SubscriptionPlan
from src.infrastructure.database.dependencies import get_db_session
from src.infrastructure.database.unit_of_work import UnitOfWork
from src.modules.auth.dependencies import get_current_active_user
from src.modules.billing.entitlement_service import EntitlementService
from src.modules.billing.organization_service import OrganizationService
from src.modules.billing.provider import (
    BillingConfigurationError,
    WebhookSignatureError,
    get_billing_provider,
)
from src.repositories.billing_repository import BillingRepository

router = APIRouter()

PLAN_CATALOG: dict[str, dict[str, Any]] = {
    "FREE": {
        "name": "FREE",
        "price_cents": 0,
        "limits": {
            "ai_requests_daily": 1000,
            "ai_tokens_daily": 1000000,
            "code_executions_daily": 1000,
            "tutor_messages_daily": 1000,
        },
        "features": {"socratic_tutor": True, "multi_step_agent": False, "priority_sandbox": False},
    },
    "PRO": {
        "name": "PRO",
        "price_cents": 1900,
        "limits": {
            "ai_requests_daily": 5000,
            "ai_tokens_daily": 5000000,
            "code_executions_daily": 5000,
            "tutor_messages_daily": 5000,
        },
        "features": {"socratic_tutor": True, "multi_step_agent": True, "priority_sandbox": True},
    },
    "ENTERPRISE": {
        "name": "ENTERPRISE",
        "price_cents": 9900,
        "limits": {
            "ai_requests_daily": -1,
            "ai_tokens_daily": -1,
            "code_executions_daily": -1,
            "tutor_messages_daily": -1,
        },
        "features": {"socratic_tutor": True, "multi_step_agent": True, "priority_sandbox": True, "org_sso": True},
    },
}


class QuotaResponse(BaseModel):
    """Response schema for resolved daily resource quotas."""

    limits: dict[str, int]


class CheckoutRequest(BaseModel):
    """Request schema to initiate a checkout session for an upgrade plan."""

    plan_name: str = Field(..., pattern="^(PRO|ENTERPRISE)$")


async def _ensure_plan_exists(session: AsyncSession, plan_name: str) -> SubscriptionPlan:
    spec = PLAN_CATALOG[plan_name]
    stmt = select(SubscriptionPlan).where(SubscriptionPlan.name == plan_name)
    plan = (await session.execute(stmt)).scalar_one_or_none()
    if not plan:
        plan = SubscriptionPlan(
            name=spec["name"],
            is_active=True,
            limits=spec["limits"],
            features=spec["features"],
        )
        session.add(plan)
        await session.flush()
    return plan


@router.get("/plans", status_code=status.HTTP_200_OK)
async def list_billing_plans() -> dict[str, Any]:
    """List subscription plans and honestly report billing mode (mock vs stripe_sandbox vs stripe_live)."""
    stripe_key = (settings.stripe_secret_key or "").strip()
    return {
        "billing_mode": settings.billing_mode,
        "sandbox_configured": bool(stripe_key.startswith("sk_test_") and settings.stripe_webhook_secret.strip()),
        "production_ready": bool(
            settings.billing_mode == "stripe_live"
            and stripe_key.startswith("sk_live_")
            and settings.stripe_webhook_secret.strip()
        ),
        "plans": list(PLAN_CATALOG.values()),
    }


@router.get("/subscription", status_code=status.HTTP_200_OK)
async def get_current_subscription(
    current_user: Annotated[User, Depends(get_current_active_user)],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> dict[str, Any]:
    """Return user's active subscription tier and billing mode."""
    repo = BillingRepository(db)
    sub = await repo.get_active_subscription_for_user(current_user.id)
    uow = UnitOfWork(session=db)
    limits = await EntitlementService(uow).resolve_limits(current_user.id)
    return {
        "billing_mode": settings.billing_mode,
        "plan": sub.plan.name if sub and sub.plan else "FREE",
        "status": sub.status if sub else "active",
        "provider_subscription_id": sub.provider_subscription_id if sub else None,
        "limits": limits,
    }


@router.post("/checkout", status_code=status.HTTP_200_OK)
async def create_checkout_session(
    payload: CheckoutRequest,
    current_user: Annotated[User, Depends(get_current_active_user)],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> dict[str, Any]:
    """Create a sandbox/mock checkout session (never charges real money in sandbox or mock mode)."""
    spec = PLAN_CATALOG.get(payload.plan_name.upper())
    if not spec:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Invalid plan name")
    provider = get_billing_provider()
    try:
        return await provider.create_checkout_session(
            user_id=current_user.id,
            email=current_user.email,
            plan_name=spec["name"],
            price_cents=spec["price_cents"],
        )
    except BillingConfigurationError as exc:
        raise HTTPException(status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail=str(exc)) from exc


@router.get(
    "/quota",
    name="billing-quota",
    response_model=QuotaResponse,
    status_code=status.HTTP_200_OK,
)
async def get_user_quota(
    current_user: Annotated[User, Depends(get_current_active_user)],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> QuotaResponse:
    """Get the current user's daily limits."""
    uow = UnitOfWork(session=db)
    entitlement_service = EntitlementService(uow)
    limits = await entitlement_service.resolve_limits(current_user.id)
    return QuotaResponse(limits=limits)


@router.get(
    "/organizations",
    name="billing-organizations",
    status_code=status.HTTP_200_OK,
)
async def list_user_organizations(
    current_user: Annotated[User, Depends(get_current_active_user)],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> list[dict[str, Any]]:
    """List organizations the user belongs to."""
    uow = UnitOfWork(session=db)
    org_service = OrganizationService(uow)
    orgs = await org_service.get_user_organizations(current_user.id)

    return [
        {
            "id": org.id,
            "name": org.name,
            "tier": org.subscription.plan.name if org.subscription and org.subscription.plan else "free",
        }
        for org in orgs
    ]


def _validate_webhook_event(event: dict[str, Any]) -> tuple[str, str, datetime | None]:
    """Validate required webhook fields and parse business event creation timestamp.

    HTTP header signature timestamp tolerance (300s) is enforced in provider verification;
    delayed provider retries can carry an older ``event.created`` and are ordered against
    existing subscription state in ``_apply_webhook_entitlement``.
    """
    event_id = str(event.get("id") or "")
    event_type = str(event.get("type") or "")
    if not event_id or not event_type:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Webhook event missing id or type")

    event_created_ts = event.get("created")
    event_created_dt: datetime | None = None
    if event_created_ts is not None:
        try:
            event_created_dt = datetime.fromtimestamp(int(event_created_ts), tz=timezone.utc)
        except (TypeError, ValueError, OSError) as exc:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST, detail="Invalid event created timestamp"
            ) from exc
    return event_id, event_type, event_created_dt


async def _apply_webhook_entitlement(
    db: AsyncSession,
    event: dict[str, Any],
    event_id: str,
    event_type: str,
    now: datetime,
    event_created_dt: datetime | None,
) -> dict[str, Any] | None:
    if event_type not in (
        "checkout.session.completed",
        "customer.subscription.updated",
        "customer.subscription.deleted",
    ):
        return None
    obj = event.get("data", {}).get("object", {})
    metadata = obj.get("metadata", {}) or {}
    user_id = obj.get("client_reference_id") or metadata.get("user_id")
    target_plan_name = (
        "FREE" if event_type == "customer.subscription.deleted" else str(metadata.get("plan_name") or "PRO").upper()
    )
    target_status = "canceled" if event_type == "customer.subscription.deleted" else "active"

    if not user_id or target_plan_name not in PLAN_CATALOG:
        return None

    plan = await _ensure_plan_exists(db, target_plan_name)
    sub_stmt = select(Subscription).where(Subscription.user_id == user_id)
    sub = (await db.execute(sub_stmt)).scalar_one_or_none()
    effective_dt = event_created_dt or now
    if sub and sub.current_period_start:
        existing_start = (
            sub.current_period_start.replace(tzinfo=timezone.utc)
            if sub.current_period_start.tzinfo is None
            else sub.current_period_start
        )
        if effective_dt < existing_start:
            return {"status": "stale_event_ignored", "event_id": event_id}

    if not sub:
        sub = Subscription(
            plan_id=plan.id,
            user_id=user_id,
            status=target_status,
            current_period_start=effective_dt,
            current_period_end=effective_dt + timedelta(days=30),
            provider_customer_id=obj.get("customer"),
            provider_subscription_id=obj.get("subscription") or obj.get("id"),
        )
        db.add(sub)
    else:
        sub.plan_id = plan.id
        sub.status = target_status
        sub.current_period_start = effective_dt
        sub.current_period_end = effective_dt + timedelta(days=30)
        if obj.get("customer"):
            sub.provider_customer_id = str(obj.get("customer"))
        sub.provider_subscription_id = obj.get("subscription") or obj.get("id") or sub.provider_subscription_id

    db.add(
        AuditLog(
            actor_id=user_id,
            action="billing.entitlement_updated",
            resource=f"plan:{target_plan_name}",
            metadata_info={"event_id": event_id, "billing_mode": settings.billing_mode},
        )
    )
    return None


@router.post(
    "/webhook",
    name="billing-webhook",
    status_code=status.HTTP_200_OK,
)
async def billing_webhook(
    request: Request,
    db: Annotated[AsyncSession, Depends(get_db_session)],
    stripe_signature: Annotated[str | None, Header(alias="Stripe-Signature")] = None,
) -> dict[str, Any]:
    """Signature-verified, idempotent billing webhook handler updating server-side entitlements."""
    raw_body = await request.body()
    try:
        provider = get_billing_provider()
        event = await provider.verify_and_parse_webhook(raw_body, stripe_signature or "")
    except BillingConfigurationError as exc:
        raise HTTPException(status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail=str(exc)) from exc
    except WebhookSignatureError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc

    now = datetime.now(timezone.utc)
    event_id, event_type, event_created_dt = _validate_webhook_event(event)

    existing_stmt = select(BillingWebhookEvent).where(BillingWebhookEvent.event_id == event_id)
    existing = (await db.execute(existing_stmt)).scalar_one_or_none()
    if existing:
        return {"status": "duplicate_ignored", "event_id": event_id}

    payload_hash = hashlib.sha256(raw_body).hexdigest()
    ledger = BillingWebhookEvent(
        provider=settings.billing_mode,
        event_id=event_id,
        event_type=event_type,
        payload_hash=payload_hash,
        status="processed",
        processed_at=now,
    )
    db.add(ledger)

    stale_result = await _apply_webhook_entitlement(db, event, event_id, event_type, now, event_created_dt)
    if stale_result is not None:
        return stale_result

    try:
        await db.commit()
    except IntegrityError:
        await db.rollback()
        return {"status": "duplicate_ignored", "event_id": event_id}

    return {"status": "processed", "event_id": event_id, "event_type": event_type}
