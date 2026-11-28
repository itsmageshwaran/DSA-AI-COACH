"""Billing Provider abstraction with Mock and Stripe Sandbox adapters."""

from __future__ import annotations

import hashlib
import hmac
import json
import time
from typing import Any, Protocol

import httpx

from src.core.config.settings import settings
from src.core.logging.logger import logger


class BillingConfigurationError(Exception):
    """Raised when billing provider mode lacks required or valid credentials."""


class WebhookSignatureError(Exception):
    """Raised when payment provider webhook signature verification fails."""


def verify_stripe_signature(
    raw_body: bytes,
    sig_header: str,
    webhook_secret: str,
    tolerance_seconds: int = 300,
) -> dict[str, Any]:
    """Verify Stripe-Signature (t=...,v1=...) HMAC-SHA256 header and parse JSON payload."""
    if not webhook_secret:
        msg = "Stripe webhook secret is not configured."
        raise WebhookSignatureError(msg)
    if not sig_header:
        msg = "Missing Stripe-Signature header."
        raise WebhookSignatureError(msg)

    parts: dict[str, list[str]] = {}
    for item in sig_header.split(","):
        if "=" not in item:
            continue
        k, v = item.strip().split("=", 1)
        parts.setdefault(k, []).append(v)

    timestamps = parts.get("t", [])
    signatures = parts.get("v1", [])
    if not timestamps or not signatures:
        msg = "Malformed Stripe-Signature header."
        raise WebhookSignatureError(msg)

    try:
        ts = int(timestamps[0])
    except ValueError as exc:
        msg = "Invalid timestamp in Stripe-Signature header."
        raise WebhookSignatureError(msg) from exc

    if abs(int(time.time()) - ts) > tolerance_seconds:
        msg = "Stripe webhook timestamp outside tolerance window."
        raise WebhookSignatureError(msg)

    signed_payload = f"{ts}.{raw_body.decode()}".encode()
    expected_sig = hmac.new(webhook_secret.encode(), signed_payload, hashlib.sha256).hexdigest()

    if not any(hmac.compare_digest(expected_sig, s) for s in signatures):
        msg = "Stripe webhook signature mismatch."
        raise WebhookSignatureError(msg)

    parsed: dict[str, Any] = json.loads(raw_body.decode())
    return parsed


class BillingProvider(Protocol):
    """Protocol defining required billing provider capabilities."""

    async def create_customer(self, user_id: str, email: str, name: str | None = None) -> str:
        """Create customer record with billing provider."""
        ...

    async def create_subscription(self, customer_id: str, plan_id: str) -> str:
        """Create subscription with billing provider."""
        ...

    async def cancel_subscription(self, subscription_id: str) -> bool:
        """Cancel active subscription with billing provider."""
        ...

    async def change_plan(self, subscription_id: str, new_plan_id: str) -> bool:
        """Switch subscription tier with billing provider."""
        ...

    async def create_checkout_session(
        self, user_id: str, email: str, plan_name: str, price_cents: int
    ) -> dict[str, Any]:
        """Create hosted checkout session for plan upgrade."""
        ...

    async def verify_and_parse_webhook(self, raw_body: bytes, signature: str) -> dict[str, Any]:
        """Verify webhook signature and decode event payload."""
        ...


class MockBillingProvider:
    """Explicitly labeled local mock billing provider (never makes real charges)."""

    async def create_customer(self, user_id: str, email: str, name: str | None = None) -> str:
        """Create synthetic customer ID in mock mode."""
        logger.info("MockBillingProvider: Creating customer", user_id=user_id)
        return f"cus_mock_{user_id[:8]}"

    async def create_subscription(self, customer_id: str, plan_id: str) -> str:
        """Create synthetic subscription ID in mock mode."""
        return f"sub_mock_{customer_id[:8]}_{plan_id[:8]}"

    async def cancel_subscription(self, subscription_id: str) -> bool:
        """Simulate cancellation in mock mode."""
        return True

    async def change_plan(self, subscription_id: str, new_plan_id: str) -> bool:
        """Simulate plan change in mock mode."""
        return True

    async def create_checkout_session(
        self, user_id: str, email: str, plan_name: str, price_cents: int
    ) -> dict[str, Any]:
        """Return synthetic checkout session payload labeled as mock."""
        session_id = f"cs_mock_{user_id[:8]}_{plan_name.lower()}"
        return {
            "mode": "mock",
            "sandbox": True,
            "session_id": session_id,
            "checkout_url": f"{settings.stripe_success_url}&session_id={session_id}&mode=mock",
            "plan": plan_name,
            "price_cents": price_cents,
            "note": "Mock mode active; set DSA_BILLING_MODE=stripe_sandbox and test keys for Stripe sandbox.",
        }

    async def verify_and_parse_webhook(self, raw_body: bytes, signature: str) -> dict[str, Any]:
        """Verify signed test/mock webhook payloads using configured webhook secret."""
        if settings.environment.lower() == "production":
            msg = "Mock billing webhooks are forbidden in production."
            raise WebhookSignatureError(msg)
        secret = settings.stripe_webhook_secret.strip() or "mock_dev_webhook_secret"
        return verify_stripe_signature(raw_body, signature, secret)


class StripeBillingProvider:
    """Stripe Billing Adapter enforcing sandbox/live separation and real HMAC webhook verification."""

    API_BASE = "https://api.stripe.com/v1"

    def __init__(self, sandbox: bool = True) -> None:
        self.sandbox = sandbox

    def _get_api_key(self) -> str:
        key = (settings.stripe_secret_key or "").strip()
        if not key:
            msg = "Stripe API key missing. Set DSA_STRIPE_SECRET_KEY (sk_test_... for sandbox)."
            raise BillingConfigurationError(msg)
        if self.sandbox and key.startswith("sk_live_"):
            msg = "Refusing live Stripe key (sk_live_*) while in stripe_sandbox mode."
            raise BillingConfigurationError(msg)
        if not self.sandbox and key.startswith("sk_test_"):
            msg = "Refusing test Stripe key (sk_test_*) while in stripe_live mode."
            raise BillingConfigurationError(msg)
        return key

    async def create_customer(self, user_id: str, email: str, name: str | None = None) -> str:
        """Create Stripe customer in configured mode."""
        key = self._get_api_key()
        async with httpx.AsyncClient(timeout=10.0) as client:
            res = await client.post(
                f"{self.API_BASE}/customers",
                auth=(key, ""),
                data={"email": email, "metadata[user_id]": user_id, **({"name": name} if name else {})},
            )
            res.raise_for_status()
            return str(res.json()["id"])

    async def create_subscription(self, customer_id: str, plan_id: str) -> str:
        """Return placeholder identifier prior to Checkout completion."""
        return f"sub_stripe_pending_{customer_id[:8]}"

    async def cancel_subscription(self, subscription_id: str) -> bool:
        """Cancel Stripe subscription via REST API."""
        key = self._get_api_key()
        async with httpx.AsyncClient(timeout=10.0) as client:
            res = await client.delete(f"{self.API_BASE}/subscriptions/{subscription_id}", auth=(key, ""))
            return res.status_code == 200

    async def change_plan(self, subscription_id: str, new_plan_id: str) -> bool:
        """Indicate plan switch intent (handled via Checkout/Portal)."""
        return True

    async def create_checkout_session(
        self, user_id: str, email: str, plan_name: str, price_cents: int
    ) -> dict[str, Any]:
        """Create Stripe Checkout session in sandbox or live mode."""
        key = self._get_api_key()
        payload = {
            "mode": "subscription",
            "success_url": settings.stripe_success_url,
            "cancel_url": settings.stripe_cancel_url,
            "customer_email": email,
            "client_reference_id": user_id,
            "metadata[user_id]": user_id,
            "metadata[plan_name]": plan_name,
            "line_items[0][price_data][currency]": "usd",
            "line_items[0][price_data][product_data][name]": f"DSA AI Coach {plan_name}",
            "line_items[0][price_data][recurring][interval]": "month",
            "line_items[0][price_data][unit_amount]": str(price_cents),
            "line_items[0][quantity]": "1",
        }
        async with httpx.AsyncClient(timeout=10.0) as client:
            res = await client.post(f"{self.API_BASE}/checkout/sessions", auth=(key, ""), data=payload)
            if res.status_code >= 400:
                err_msg = f"Stripe sandbox checkout failed (HTTP {res.status_code})."
                raise BillingConfigurationError(err_msg)
            data = res.json()
            return {
                "mode": "stripe_sandbox" if self.sandbox else "stripe_live",
                "sandbox": self.sandbox,
                "session_id": data["id"],
                "checkout_url": data.get("url"),
                "plan": plan_name,
                "price_cents": price_cents,
            }

    async def verify_and_parse_webhook(self, raw_body: bytes, signature: str) -> dict[str, Any]:
        """Verify Stripe webhook signature using configured signing secret."""
        return verify_stripe_signature(raw_body, signature, settings.stripe_webhook_secret.strip())


def get_billing_provider() -> BillingProvider:
    """Resolve active billing provider enforcing production non-mock isolation."""
    if settings.billing_mode == "stripe_sandbox":
        return StripeBillingProvider(sandbox=True)
    if settings.billing_mode == "stripe_live":
        return StripeBillingProvider(sandbox=False)
    if settings.environment.lower() == "production":
        msg = "Mock billing provider cannot be used in production."
        raise BillingConfigurationError(msg)
    return MockBillingProvider()
