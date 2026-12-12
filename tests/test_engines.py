"""Unit tests for AI triage fallback, moderation rules, and .env injection protection."""

from __future__ import annotations

import pytest

from app.ai_engine import (
    analyze_and_draft,
    classify_intent_rules,
    detect_language,
    extract_order_number,
    render_macro,
    translate_text,
)
from app.config import mask_value, validate_env_updates


def test_intent_classification_fallback():
    assert classify_intent_rules("Where is my order #1042? Still waiting on tracking")[0] == "wismo"
    assert classify_intent_rules("I want to return this bottle and get a return label")[0] == "return"
    assert classify_intent_rules("Can I exchange for a lighter shade?")[0] == "exchange"
    assert classify_intent_rules("I was charged twice, please issue a refund")[0] == "refund"
    assert classify_intent_rules("Is this vegan and safe for sensitive skin?")[0] == "product_question"
    assert classify_intent_rules("The bottle arrived broken and leaked everywhere")[0] == "complaint"
    assert classify_intent_rules("DM for promo & whatsapp me for free crypto signals")[0] == "spam"


def test_language_detection_and_translation():
    assert detect_language("Hola! Dónde está mi pedido #1049?") == "es"
    assert detect_language("Bonjour, où est ma commande #1033?") == "fr"
    assert detect_language("Hallo, wo ist meine Bestellung?") == "de"
    assert detect_language("Where is my package?") == "en"

    res = translate_text("Hola! Dónde está mi pedido?", target_lang="en")
    assert res["source_language"] == "es"
    assert "where is my order" in res["translated_text"].lower()


def test_extract_order_number_and_macro_render():
    assert extract_order_number("Checking on order #1042 please") == "#1042"
    assert extract_order_number("My order number 88211 hasn't moved") == "#88211"
    rendered = render_macro(
        "Hi {{customer_name}}, order {{order_number}} via {{brand_name}} ({{unknown_var}})",
        {"customer_name": "Maya", "order_number": "#1042", "brand_name": "Velora"},
    )
    assert rendered == "Hi Maya, order #1042 via Velora ({{unknown_var}})"


def test_analyze_and_draft_deterministic():
    cfg = {
        "brand_voice": "Concise",
        "tone": "friendly_concise",
        "return_window_days": 30,
        "signature": "— Support",
        "policy_notes": "30-day returns",
        "auto_send_intents": ["wismo"],
        "auto_translate_enabled": True,
    }
    out = analyze_and_draft(
        subject="Where is my order #1042?",
        body="Tracking has not moved yet.",
        customer_name="Maya Patel",
        ai_config=cfg,
        order={
            "order_number": "#1042",
            "fulfillment_status": "in_transit",
            "carrier": "UPS",
            "tracking_number": "1Z999",
            "tracking_url": "https://ups.example/1Z999",
        },
    )
    assert out["intent"] == "wismo"
    assert out["should_auto_send"] is True
    assert "1Z999" in out["draft"]


def test_settings_masking_and_injection_rejection():
    assert mask_value("shpat_1234567890abcdef", True) == "shp••••••cdef"
    assert mask_value("short", True) == "••••••"
    assert mask_value("Velora", False) == "Velora"

    with pytest.raises(ValueError):
        validate_env_updates({"OPENAI_API_KEY": "sk-123\nMALICIOUS=1"})
    with pytest.raises(ValueError):
        validate_env_updates({"OPENAI_API_KEY": "sk-123\r\nPORT=9999"})
    with pytest.raises(ValueError):
        validate_env_updates({"UNKNOWN_SECRET": "abc"})
    with pytest.raises(ValueError):
        validate_env_updates({"SHOPIFY_SHOP_DOMAIN": "not-a-shopify-domain.com"})
    with pytest.raises(ValueError):
        validate_env_updates({"OPENAI_API_BASE": "ftp://invalid.example"})
    with pytest.raises(ValueError):
        validate_env_updates({"BRAND_NAME": "$(whoami)"})
