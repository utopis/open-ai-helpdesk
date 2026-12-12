"""Configuration, integration status, and safe .env management for Open AI Helpdesk."""

from __future__ import annotations

import os
import re
from pathlib import Path
from typing import Any
from urllib.parse import urlparse

from dotenv import dotenv_values, load_dotenv

PROJECT_ROOT = Path(__file__).resolve().parent.parent
DATA_DIR = PROJECT_ROOT / "data"
ENV_PATH = PROJECT_ROOT / ".env"
ENV_EXAMPLE_PATH = PROJECT_ROOT / ".env.example"

load_dotenv(ENV_PATH, override=False)

MANAGED_ENV_KEYS: list[dict[str, Any]] = [
    {
        "key": "BRAND_NAME",
        "group": "general",
        "label": "Brand Name",
        "secret": False,
        "placeholder": "Velora Botanicals",
        "help": "Used in the UI header, live chat widget, and AI draft replies.",
    },
    {
        "key": "SUPPORT_EMAIL",
        "group": "general",
        "label": "Support Email Address",
        "secret": False,
        "placeholder": "support@velorabotanicals.example",
        "help": "Outbound reply-to address shown in signatures and email webhooks.",
    },
    {
        "key": "SLA_FIRST_RESPONSE_MINUTES",
        "group": "general",
        "label": "First-Response SLA (minutes)",
        "secret": False,
        "placeholder": "60",
        "help": "Target first-response window used for SLA breach analytics (5 to 10080).",
    },
    {
        "key": "SLA_RESOLUTION_MINUTES",
        "group": "general",
        "label": "Resolution SLA (minutes)",
        "secret": False,
        "placeholder": "480",
        "help": "Target full-resolution window used for SLA breach analytics (15 to 43200).",
    },
    {
        "key": "OPENAI_API_BASE",
        "group": "ai",
        "label": "OpenAI-Compatible API Base URL",
        "secret": False,
        "placeholder": "https://api.openai.com/v1 or http://localhost:11434/v1",
        "help": "Works with OpenAI, OpenRouter, Together, Groq, or local Ollama.",
    },
    {
        "key": "OPENAI_API_KEY",
        "group": "ai",
        "label": "AI Provider API Key",
        "secret": True,
        "placeholder": "sk-... (or 'ollama' for local Ollama)",
        "help": "Stored in local .env only; never returned in API responses.",
    },
    {
        "key": "OPENAI_MODEL",
        "group": "ai",
        "label": "AI Model Name",
        "secret": False,
        "placeholder": "gpt-4o-mini",
        "help": "Model ID passed to /chat/completions (e.g. gpt-4o-mini, llama3.1).",
    },
    {
        "key": "SHOPIFY_SHOP_DOMAIN",
        "group": "shopify",
        "label": "Shopify Shop Domain",
        "secret": False,
        "placeholder": "your-store.myshopify.com",
        "help": "Your .myshopify.com domain without https://.",
    },
    {
        "key": "SHOPIFY_ACCESS_TOKEN",
        "group": "shopify",
        "label": "Shopify Admin API Access Token",
        "secret": True,
        "placeholder": "shpat_...",
        "help": "Custom app token with read_orders, write_orders, read_customers scopes.",
    },
    {
        "key": "SHOPIFY_API_VERSION",
        "group": "shopify",
        "label": "Shopify Admin API Version",
        "secret": False,
        "placeholder": "2025-01",
        "help": "Shopify GraphQL Admin API version (YYYY-MM).",
    },
    {
        "key": "META_PAGE_ID",
        "group": "meta",
        "label": "Meta Page / IG Business ID",
        "secret": False,
        "placeholder": "109876543210",
        "help": "Facebook Page ID linked to your ad account and Instagram Business profile.",
    },
    {
        "key": "META_PAGE_ACCESS_TOKEN",
        "group": "meta",
        "label": "Meta Graph API Page Token",
        "secret": True,
        "placeholder": "EAA...",
        "help": "Requires pages_manage_engagement, pages_messaging, instagram_manage_comments.",
    },
    {
        "key": "META_WEBHOOK_VERIFY_TOKEN",
        "group": "meta",
        "label": "Meta Webhook Verify Token",
        "secret": True,
        "placeholder": "verify-token-...",
        "help": "Shared token checked during GET /api/webhooks/meta challenge.",
    },
    {
        "key": "WHATSAPP_PHONE_NUMBER_ID",
        "group": "whatsapp",
        "label": "WhatsApp Cloud Phone Number ID",
        "secret": False,
        "placeholder": "102938475610",
        "help": "Meta WhatsApp Business Cloud API Phone Number ID.",
    },
    {
        "key": "WHATSAPP_ACCESS_TOKEN",
        "group": "whatsapp",
        "label": "WhatsApp Cloud API Token",
        "secret": True,
        "placeholder": "EAA...",
        "help": "System user token with whatsapp_business_messaging permission.",
    },
    {
        "key": "TIKTOK_BUSINESS_TOKEN",
        "group": "tiktok",
        "label": "TikTok Business API Token",
        "secret": True,
        "placeholder": "act...",
        "help": "Optional TikTok Business / Comment API token (partner access required).",
    },
    {
        "key": "WEBHOOK_SHARED_SECRET",
        "group": "webhooks",
        "label": "Inbound Webhook Shared Secret",
        "secret": True,
        "placeholder": "whsec_...",
        "help": "Optional X-Webhook-Secret header check for email/WhatsApp/TikTok webhooks.",
    },
]

ALLOWED_ENV_KEYS = {item["key"] for item in MANAGED_ENV_KEYS}
SECRET_KEYS = {item["key"] for item in MANAGED_ENV_KEYS if item["secret"]}

_SHOP_DOMAIN_RE = re.compile(r"^[a-zA-Z0-9][a-zA-Z0-9-]{0,100}\.myshopify\.com$")
_API_VERSION_RE = re.compile(r"^\d{4}-\d{2}$")
_SAFE_KEY_CONTROL_RE = re.compile(r"[\r\n\x00]")


def get_env_path() -> Path:
    custom = os.getenv("HELPDESK_ENV_PATH")
    if custom:
        return Path(custom)
    return ENV_PATH


def get_db_path() -> Path:
    custom = os.getenv("DB_PATH")
    if custom:
        return Path(custom)
    return DATA_DIR / "helpdesk.duckdb"


def get_env(key: str, default: str = "") -> str:
    """Read an env setting prioritizing process env, then local .env file."""
    val = os.getenv(key)
    if val is not None and val != "":
        return val
    env_file = get_env_path()
    if env_file.exists():
        file_vals = dotenv_values(env_file)
        fval = file_vals.get(key)
        if fval:
            return str(fval)
    return default


def get_port() -> int:
    try:
        return int(get_env("PORT", "8110"))
    except ValueError:
        return 8110


def get_brand_name() -> str:
    return get_env("BRAND_NAME", "Velora Botanicals")


def get_support_email() -> str:
    return get_env("SUPPORT_EMAIL", "support@velorabotanicals.example")


def get_sla_first_response_minutes() -> int:
    try:
        val = int(get_env("SLA_FIRST_RESPONSE_MINUTES", "60"))
        return max(5, min(val, 10080))
    except ValueError:
        return 60


def get_sla_resolution_minutes() -> int:
    try:
        val = int(get_env("SLA_RESOLUTION_MINUTES", "480"))
        return max(15, min(val, 43200))
    except ValueError:
        return 480


def mask_value(value: str, is_secret: bool) -> str:
    if not value:
        return ""
    if not is_secret:
        return value
    if len(value) <= 6:
        return "••••••"
    return f"{value[:3]}••••••{value[-4:]}"


def get_masked_settings() -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    for item in MANAGED_ENV_KEYS:
        raw = get_env(item["key"], "").strip()
        rows.append(
            {
                **item,
                "configured": bool(raw),
                "masked_value": mask_value(raw, item["secret"]),
            }
        )
    return rows


def has_live_ai() -> bool:
    base = get_env("OPENAI_API_BASE", "").strip()
    key = get_env("OPENAI_API_KEY", "").strip()
    if key:
        return True
    # Local Ollama endpoints often work without a real key if base URL is set
    if base and ("localhost" in base or "127.0.0.1" in base):
        return True
    return False


def has_live_shopify() -> bool:
    return bool(get_env("SHOPIFY_SHOP_DOMAIN", "").strip() and get_env("SHOPIFY_ACCESS_TOKEN", "").strip())


def has_live_meta() -> bool:
    return bool(get_env("META_PAGE_ID", "").strip() and get_env("META_PAGE_ACCESS_TOKEN", "").strip())


def has_live_whatsapp() -> bool:
    return bool(get_env("WHATSAPP_PHONE_NUMBER_ID", "").strip() and get_env("WHATSAPP_ACCESS_TOKEN", "").strip())


def has_live_tiktok() -> bool:
    return bool(get_env("TIKTOK_BUSINESS_TOKEN", "").strip())


def has_any_live_keys() -> bool:
    return any(
        [
            has_live_ai(),
            has_live_shopify(),
            has_live_meta(),
            has_live_whatsapp(),
            has_live_tiktok(),
        ]
    )


def get_integrations_status() -> list[dict[str, Any]]:
    return [
        {
            "id": "shopify",
            "name": "Shopify Admin GraphQL",
            "mode": "live" if has_live_shopify() else "demo",
            "configured": has_live_shopify(),
            "detail": (
                f"Connected to {get_env('SHOPIFY_SHOP_DOMAIN')}"
                if has_live_shopify()
                else "Using clearly-labeled demo orders & simulated order actions."
            ),
        },
        {
            "id": "ai",
            "name": "AI Triage & Draft Engine",
            "mode": "live" if has_live_ai() else "demo",
            "configured": has_live_ai(),
            "detail": (
                f"OpenAI-compatible ({get_env('OPENAI_MODEL', 'gpt-4o-mini')})"
                if has_live_ai()
                else "Using deterministic rules-based classifier & draft fallback."
            ),
        },
        {
            "id": "meta",
            "name": "Meta (FB / IG Comments & DMs)",
            "mode": "live" if has_live_meta() else "demo",
            "configured": has_live_meta(),
            "detail": (
                f"Graph API ready for Page {get_env('META_PAGE_ID')}"
                if has_live_meta()
                else "Simulating ad-comment hide/reply locally; webhook receiver active."
            ),
        },
        {
            "id": "whatsapp",
            "name": "WhatsApp Cloud API",
            "mode": "live" if has_live_whatsapp() else "demo",
            "configured": has_live_whatsapp(),
            "detail": (
                f"Phone ID {get_env('WHATSAPP_PHONE_NUMBER_ID')} configured"
                if has_live_whatsapp()
                else "Inbound webhook ready; outbound replies stored locally."
            ),
        },
        {
            "id": "tiktok",
            "name": "TikTok Ad Comments",
            "mode": "live" if has_live_tiktok() else "demo",
            "configured": has_live_tiktok(),
            "detail": (
                "TikTok Business token configured"
                if has_live_tiktok()
                else "Inbound webhook ready; live comment hide requires TikTok partner access."
            ),
        },
    ]


def validate_env_updates(updates: dict[str, Any]) -> dict[str, str]:
    """Validate and sanitize managed .env updates, blocking injection and invalid values."""
    if not isinstance(updates, dict):
        raise ValueError("Settings payload must be a JSON object.")

    cleaned: dict[str, str] = {}
    for k, v in updates.items():
        if k not in ALLOWED_ENV_KEYS:
            raise ValueError(f"Unsupported setting key '{k}'.")
        if not isinstance(v, str):
            raise ValueError(f"Setting '{k}' must be a string.")
        if _SAFE_KEY_CONTROL_RE.search(v):
            raise ValueError(f"Setting '{k}' contains forbidden newline or control characters.")

        val = v.strip()
        # Ignore unchanged masked placeholders sent back by the UI
        if "••••••" in val:
            continue

        # Block .env injection patterns (comments/exports/quotes trying to split lines)
        if any(tok in val for tok in ("$(", "`")):
            raise ValueError(f"Setting '{k}' contains forbidden shell substitution characters.")

        if k == "BRAND_NAME" and len(val) > 100:
            raise ValueError("BRAND_NAME must be 100 characters or fewer.")

        if k == "SUPPORT_EMAIL" and val:
            if "@" not in val or "." not in val.split("@")[-1] or " " in val:
                raise ValueError("SUPPORT_EMAIL must be a valid email address.")

        if k == "SLA_FIRST_RESPONSE_MINUTES" and val:
            try:
                num = int(val)
            except ValueError as exc:
                raise ValueError("SLA_FIRST_RESPONSE_MINUTES must be an integer.") from exc
            if not (5 <= num <= 10080):
                raise ValueError("SLA_FIRST_RESPONSE_MINUTES must be between 5 and 10080.")

        if k == "SLA_RESOLUTION_MINUTES" and val:
            try:
                num = int(val)
            except ValueError as exc:
                raise ValueError("SLA_RESOLUTION_MINUTES must be an integer.") from exc
            if not (15 <= num <= 43200):
                raise ValueError("SLA_RESOLUTION_MINUTES must be between 15 and 43200.")

        if k == "OPENAI_API_BASE" and val:
            parsed = urlparse(val)
            if parsed.scheme not in ("http", "https") or not parsed.netloc:
                raise ValueError("OPENAI_API_BASE must be a valid http:// or https:// URL.")

        if k == "SHOPIFY_SHOP_DOMAIN" and val:
            if not _SHOP_DOMAIN_RE.match(val):
                raise ValueError("SHOPIFY_SHOP_DOMAIN must look like 'your-store.myshopify.com'.")

        if k == "SHOPIFY_API_VERSION" and val:
            if not _API_VERSION_RE.match(val):
                raise ValueError("SHOPIFY_API_VERSION must match YYYY-MM (e.g. 2025-01).")

        if len(val) > 512:
            raise ValueError(f"Setting '{k}' exceeds maximum length (512 characters).")

        cleaned[k] = val

    return cleaned


def save_env_settings(updates: dict[str, Any]) -> dict[str, Any]:
    """Persist validated settings to local .env and refresh os.environ."""
    cleaned = validate_env_updates(updates)
    env_file = get_env_path()

    if not env_file.exists() and ENV_EXAMPLE_PATH.exists():
        env_file.parent.mkdir(parents=True, exist_ok=True)
        env_file.write_text(ENV_EXAMPLE_PATH.read_text(encoding="utf-8"), encoding="utf-8")

    existing_lines: list[str] = []
    if env_file.exists():
        existing_lines = env_file.read_text(encoding="utf-8").splitlines()

    seen: set[str] = set()
    new_lines: list[str] = []
    for line in existing_lines:
        stripped = line.strip()
        if stripped and not stripped.startswith("#") and "=" in stripped:
            key = stripped.split("=", 1)[0].strip()
            if key in cleaned:
                new_lines.append(f"{key}={cleaned[key]}")
                seen.add(key)
                continue
        new_lines.append(line)

    for key, val in cleaned.items():
        if key not in seen:
            new_lines.append(f"{key}={val}")

    env_file.parent.mkdir(parents=True, exist_ok=True)
    env_file.write_text("\n".join(new_lines) + "\n", encoding="utf-8")

    for key, val in cleaned.items():
        if val:
            os.environ[key] = val
        else:
            os.environ.pop(key, None)

    return {"updated_keys": sorted(cleaned.keys()), "count": len(cleaned)}
