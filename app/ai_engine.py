"""AI triage, intent classification, language detection/translation, and draft engine.

Supports any OpenAI-compatible Chat Completions endpoint (OpenAI, OpenRouter, Groq,
local Ollama, etc.) with a deterministic rules-based fallback for demo/offline mode.
"""

from __future__ import annotations

import json
import logging
import re
from typing import Any

import httpx

from app.config import get_brand_name, get_env, has_live_ai

logger = logging.getLogger(__name__)

INTENT_PATTERNS: list[tuple[str, list[str]]] = [
    (
        "spam",
        [
            r"\b(crypto|bitcoin|forex|whatsapp me|dm for promo|free followers|click my bio|telegram|earn \$|cheap knockoff|buy from my store)\b",
            r"https?://(?!velorabotanicals\.example|shopify\.com|ups\.com|usps\.com|fedex\.com|dhl\.com)[^\s]+",
        ],
    ),
    (
        "wismo",
        [
            r"\b(where is my order|where's my order|wismo|tracking|track my|hasn't arrived|not arrived|still waiting|shipping status|delivery date|dónde está mi pedido|où est ma commande|wo ist meine bestellung|cadê meu pedido)\b",
        ],
    ),
    (
        "refund",
        [
            r"\b(refund|money back|charged twice|double charge|chargeback|reembolso|remboursement|rückerstattung)\b",
        ],
    ),
    (
        "exchange",
        [
            r"\b(exchange|swap|wrong size|different shade|different color|size up|size down|cambiar talla|échanger)\b",
        ],
    ),
    (
        "return",
        [
            r"\b(return|send it back|return label|rma|devolver|devolución|retourner|zurücksenden)\b",
        ],
    ),
    (
        "complaint",
        [
            r"\b(damaged|broken|leaked|leaking|scam|terrible|worst|horrible|angry|unacceptable|defective|missing item|never again|roto|dañado|cassé|beschädigt)\b",
        ],
    ),
    (
        "product_question",
        [
            r"\b(ingredients|vegan|cruelty|sensitive skin|how to use|how do i use|restock|in stock|does this work|safe for|spf|fragrance|price|how much|discount|coupon|bundle|cuánto cuesta|ingrédients|zutaten)\b",
        ],
    ),
]

LANGUAGE_SIGNALS: dict[str, list[str]] = {
    "es": [
        r"\b(hola|pedido|gracias|envío|dónde|devolver|reembolso|cuánto|quiero|ayuda|paquete|talla|por favor)\b",
        r"[¿¡ñ]",
    ],
    "fr": [
        r"\b(bonjour|commande|merci|livraison|remboursement|retourner|ingrédients|s'il vous plaît|colis|où est)\b",
        r"\b(je|vous|mon|ma)\b.*\b(commande|colis|produit)\b",
    ],
    "de": [
        r"\b(hallo|bestellung|danke|versand|rückerstattung|paket|zutaten|bitte|zurücksenden|wo ist)\b",
        r"[äöüß]",
    ],
    "pt": [
        r"\b(olá|pedido|obrigado|obrigada|entrega|reembolso|rastreamento|produto|por favor|cadê)\b",
        r"[ãõç]",
    ],
    "it": [
        r"\b(ciao|ordine|grazie|spedizione|rimborso|pacco|prodotto|per favore)\b",
    ],
    "nl": [
        r"\b(hallo|bestelling|bedankt|verzending|pakket|retour|alstublieft)\b",
    ],
}

# Lightweight deterministic phrase glossary for offline/demo auto-translation previews
_DEMO_TRANSLATIONS: dict[str, list[tuple[str, str]]] = {
    "es": [
        ("hola", "hello"),
        ("dónde está mi pedido", "where is my order"),
        ("no ha llegado todavía", "it has not arrived yet"),
        ("necesito el número de seguimiento", "I need the tracking number"),
        ("quiero devolver", "I want to return"),
        ("reembolso", "refund"),
        ("gracias", "thank you"),
        ("por favor", "please"),
        ("pedido", "order"),
        ("envío", "shipping"),
        ("paquete", "package"),
    ],
    "fr": [
        ("bonjour", "hello"),
        ("où est ma commande", "where is my order"),
        ("je n'ai pas reçu mon colis", "I have not received my package"),
        ("pouvez-vous vérifier le suivi", "can you check the tracking"),
        ("remboursement", "refund"),
        ("retourner", "return"),
        ("merci", "thank you"),
        ("commande", "order"),
        ("colis", "package"),
    ],
    "de": [
        ("hallo", "hello"),
        ("wo ist meine bestellung", "where is my order"),
        ("rückerstattung", "refund"),
        ("danke", "thank you"),
        ("bestellung", "order"),
        ("paket", "package"),
    ],
    "pt": [
        ("olá", "hello"),
        ("cadê meu pedido", "where is my order"),
        ("reembolso", "refund"),
        ("obrigado", "thank you"),
        ("pedido", "order"),
    ],
}

_LOCALIZED_GREETINGS: dict[str, tuple[str, str]] = {
    "es": ("Hola {name},", "Quedamos atentos si necesitas algo más."),
    "fr": ("Bonjour {name},", "N'hésitez pas à nous répondre si vous avez d'autres questions."),
    "de": ("Hallo {name},", "Melde dich gerne jederzeit, falls du noch Fragen hast."),
    "pt": ("Olá {name},", "Ficamos à disposição se precisar de mais alguma ajuda."),
    "it": ("Ciao {name},", "Scrivici pure se hai bisogno di ulteriore aiuto."),
    "nl": ("Hallo {name},", "Laat het ons weten als we je verder kunnen helpen."),
    "en": ("Hi {name},", "Reply here anytime if you need anything else."),
}


def detect_language(text: str) -> str:
    """Detect customer message language using deterministic script & lexical cues."""
    if not text or not text.strip():
        return "en"
    lowered = text.lower()
    # Check Japanese (Hiragana/Katakana) and Korean (Hangul) scripts
    if re.search(r"[\u3040-\u30ff]", text):
        return "ja"
    if re.search(r"[\uac00-\ud7af]", text):
        return "ko"

    best_lang = "en"
    best_score = 0
    for lang, patterns in LANGUAGE_SIGNALS.items():
        score = 0
        for pat in patterns:
            matches = re.findall(pat, lowered)
            score += len(matches)
        if score > best_score:
            best_score = score
            best_lang = lang
    return best_lang if best_score >= 1 else "en"


def deterministic_translate_to_en(text: str, source_lang: str) -> str | None:
    """Provide a deterministic English translation hint when offline/demo."""
    if source_lang == "en" or not text.strip():
        return None
    translated = text
    for src, dst in _DEMO_TRANSLATIONS.get(source_lang, []):
        translated = re.sub(re.escape(src), dst, translated, flags=re.IGNORECASE)
    return f"[Auto-translated from {source_lang.upper()} · demo mode] {translated}"


def classify_intent_rules(text: str, subject: str = "") -> tuple[str, float]:
    combined = f"{subject} {text}".strip().lower()
    for intent, patterns in INTENT_PATTERNS:
        for pat in patterns:
            if re.search(pat, combined, flags=re.IGNORECASE):
                conf = 0.91 if intent in ("wismo", "spam", "refund") else 0.85
                return intent, conf
    return "general", 0.68


def classify_sentiment_rules(text: str, intent: str) -> str:
    lowered = text.lower()
    if any(
        w in lowered
        for w in ("asap", "urgent", "immediately", "chargeback", "lawyer", "fraud", "scam", "unacceptable")
    ):
        return "urgent"
    if intent in ("complaint", "refund") or any(
        w in lowered
        for w in ("damaged", "broken", "leaked", "late", "still waiting", "disappointed", "wrong", "never received")
    ):
        return "negative"
    if any(w in lowered for w in ("love", "amazing", "thank you", "thanks", "great", "awesome", "obsessed")):
        return "positive"
    return "neutral"


def extract_order_number(text: str) -> str | None:
    match = re.search(r"#\s?(\d{4,7})\b", text)
    if match:
        return f"#{match.group(1)}"
    match2 = re.search(r"\border\s+(?:number\s+)?(\d{4,7})\b", text, flags=re.IGNORECASE)
    if match2:
        return f"#{match2.group(1)}"
    return None


def render_macro(body: str, context: dict[str, Any]) -> str:
    """Substitute {{variable}} placeholders safely."""
    def _replace(match: re.Match[str]) -> str:
        key = match.group(1).strip()
        val = context.get(key)
        if val is None or val == "":
            return f"{{{{{key}}}}}"
        return str(val)

    return re.sub(r"\{\{\s*([a-zA-Z0-9_]+)\s*\}\}", _replace, body)


def build_deterministic_draft(
    *,
    intent: str,
    customer_name: str,
    language: str,
    ai_config: dict[str, Any],
    order: dict[str, Any] | None = None,
) -> tuple[str, str | None]:
    """Generate a high-signal e-commerce reply draft without requiring an external LLM."""
    first_name = (customer_name.split()[0] if customer_name else "there").strip() or "there"
    brand = get_brand_name()
    return_days = ai_config.get("return_window_days", 30)
    signature = ai_config.get("signature", f"— {brand} Support")

    order_num = order.get("order_number") if order else None
    tracking = order.get("tracking_number") if order else None
    carrier = order.get("carrier") if order else None
    tracking_url = order.get("tracking_url") if order else None
    fulfillment = order.get("fulfillment_status") if order else None

    if intent == "wismo":
        if order and tracking:
            core = (
                f"I checked order {order_num} — it is currently marked as {fulfillment} via {carrier or 'our carrier'}. "
                f"Your tracking number is {tracking}"
                + (f" ({tracking_url})" if tracking_url else "")
                + ". If tracking hasn't moved within 48 hours, reply here and we will send a priority replacement right away."
            )
        elif order:
            core = (
                f"I checked order {order_num} — it is currently {fulfillment} at our fulfillment center. "
                f"As soon as the carrier scans the label, tracking will be emailed automatically."
            )
        else:
            core = (
                "I'd be happy to check your shipment status right away. "
                "Could you share your order number (for example #1042) or the email address used at checkout?"
            )
    elif intent == "return":
        core = (
            f"We're happy to help with a return under our {return_days}-day return guarantee. "
            + (
                f"I see order {order_num} on your account — confirm which item(s) you'd like to send back and I will issue your prepaid return label immediately."
                if order
                else "Share your order number and the item(s) you'd like to return so I can generate a prepaid return label."
            )
        )
    elif intent == "exchange":
        core = (
            f"We can process a fast exchange for you at no extra shipping cost within our {return_days}-day window. "
            + (
                f"For order {order_num}, let me know the exact shade/size you prefer and we'll reserve your replacement right away."
                if order
                else "Let me know your order number and the variant you'd like to swap into, and we'll get it queued."
            )
        )
    elif intent == "refund":
        core = (
            f"I've flagged your refund request for immediate review"
            + (f" on order {order_num}" if order else "")
            + ". Once processed, refunds post back to your original payment method within 3–5 business days. "
            "Please confirm if you prefer a full refund or store credit with a 15% bonus."
        )
    elif intent == "complaint":
        core = (
            "I'm really sorry this arrived in less than perfect condition — that's not the experience we stand behind. "
            + (
                f"I've pulled up order {order_num} and can either ship a free expedited replacement today or issue a full refund."
                if order
                else "Share your order number and a quick photo if handy, and we'll ship a free replacement or issue a full refund today."
            )
        )
    elif intent == "product_question":
        core = (
            f"Great question! All {brand} formulas are dermatologist-tested, vegan, and fragrance-free for sensitive skin. "
            f"Every purchase is also backed by our {return_days}-day guarantee. Let me know which SKU or routine step you're eyeing and I'll tailor a recommendation."
        )
    elif intent == "spam":
        core = "Flagged as likely spam/promotional message — recommend archiving or hiding without replying."
    else:
        core = (
            f"Thanks for reaching out to {brand}! I'm reviewing your message now"
            + (f" along with order {order_num}" if order else "")
            + " and will make sure we get this sorted out quickly."
        )

    en_draft = f"Hi {first_name},\n\n{core}\n\nReply here anytime if you need anything else.\n{signature}"

    if language != "en" and ai_config.get("auto_translate_enabled", True):
        greet_tpl, closing = _LOCALIZED_GREETINGS.get(language, _LOCALIZED_GREETINGS["en"])
        localized_intro = greet_tpl.format(name=first_name)
        localized_draft = f"{localized_intro}\n\n[{language.upper()} draft ready for review] {core}\n\n{closing}\n{signature}"
        return localized_draft, en_draft

    return en_draft, None


def _call_openai_compatible(messages: list[dict[str, str]]) -> str | None:
    """Call an OpenAI-compatible /chat/completions endpoint if configured."""
    if not has_live_ai():
        return None
    base = get_env("OPENAI_API_BASE", "https://api.openai.com/v1").rstrip("/")
    api_key = get_env("OPENAI_API_KEY", "ollama") or "ollama"
    model = get_env("OPENAI_MODEL", "gpt-4o-mini") or "gpt-4o-mini"

    url = f"{base}/chat/completions"
    headers = {"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"}
    payload = {
        "model": model,
        "temperature": 0.2,
        "messages": messages,
    }
    try:
        with httpx.Client(timeout=20.0) as client:
            resp = client.post(url, headers=headers, json=payload)
            resp.raise_for_status()
            data = resp.json()
            return data["choices"][0]["message"]["content"]
    except Exception as exc:
        logger.warning("Live AI endpoint failed (%s); falling back to deterministic engine.", exc)
        return None


def analyze_and_draft(
    *,
    subject: str,
    body: str,
    customer_name: str,
    ai_config: dict[str, Any],
    order: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Run triage (intent, sentiment, language, translation) and draft generation.

    Uses live OpenAI-compatible API when configured; falls back cleanly to
    deterministic rules-based engine in demo mode or on upstream error.
    """
    lang = detect_language(body)
    intent, confidence = classify_intent_rules(body, subject)
    sentiment = classify_sentiment_rules(body, intent)
    translated_body = (
        deterministic_translate_to_en(body, lang)
        if lang != "en" and ai_config.get("auto_translate_enabled", True)
        else None
    )
    draft, draft_en = build_deterministic_draft(
        intent=intent,
        customer_name=customer_name,
        language=lang,
        ai_config=ai_config,
        order=order,
    )
    mode = "deterministic"

    if has_live_ai():
        brand = get_brand_name()
        order_summary = json.dumps(order, default=str) if order else "No matched order"
        system_prompt = (
            f"You are an e-commerce customer support triage & drafting engine for {brand}. "
            f"Brand voice: {ai_config.get('brand_voice', '')}. "
            f"Policy notes: {ai_config.get('policy_notes', '')}. "
            f"Signature: {ai_config.get('signature', '')}. "
            "Respond strictly as compact JSON with keys: "
            "intent (one of wismo, return, exchange, refund, product_question, complaint, spam, general), "
            "sentiment (positive, neutral, negative, urgent), "
            "language (2-letter ISO code), "
            "translated_body (English translation if language != en, else null), "
            "confidence (0.0 to 1.0), "
            "draft_reply (ready-to-send customer reply in customer's language), "
            "draft_reply_en (English version of draft_reply if language != en, else null)."
        )
        user_prompt = (
            f"Customer: {customer_name}\n"
            f"Subject: {subject}\n"
            f"Message: {body}\n"
            f"Matched Shopify Order: {order_summary}"
        )
        raw = _call_openai_compatible(
            [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt},
            ]
        )
        if raw:
            try:
                cleaned = raw.strip()
                if cleaned.startswith("```"):
                    cleaned = re.sub(r"^```(?:json)?\s*|\s*```$", "", cleaned, flags=re.DOTALL)
                parsed = json.loads(cleaned)
                if parsed.get("intent") in (
                    "wismo",
                    "return",
                    "exchange",
                    "refund",
                    "product_question",
                    "complaint",
                    "spam",
                    "general",
                ):
                    intent = parsed["intent"]
                if parsed.get("sentiment") in ("positive", "neutral", "negative", "urgent"):
                    sentiment = parsed["sentiment"]
                if isinstance(parsed.get("language"), str) and len(parsed["language"]) == 2:
                    lang = parsed["language"].lower()
                if parsed.get("translated_body"):
                    translated_body = str(parsed["translated_body"])
                if parsed.get("draft_reply"):
                    draft = str(parsed["draft_reply"])
                if parsed.get("draft_reply_en"):
                    draft_en = str(parsed["draft_reply_en"])
                if isinstance(parsed.get("confidence"), (int, float)):
                    confidence = max(0.0, min(1.0, float(parsed["confidence"])))
                mode = "live_llm"
            except (ValueError, KeyError, TypeError) as exc:
                logger.warning("Failed to parse LLM JSON output (%s); keeping deterministic fallback.", exc)

    should_auto_send = intent in (ai_config.get("auto_send_intents") or []) and intent != "spam"
    return {
        "mode": mode,
        "intent": intent,
        "sentiment": sentiment,
        "language": lang,
        "translated_body": translated_body,
        "confidence": round(confidence, 2),
        "draft": draft,
        "draft_translated": draft_en,
        "should_auto_send": should_auto_send,
    }


def translate_text(text: str, target_lang: str = "en") -> dict[str, Any]:
    """Translate arbitrary message text to target language (live LLM or demo fallback)."""
    source_lang = detect_language(text)
    if source_lang == target_lang:
        return {
            "source_language": source_lang,
            "target_language": target_lang,
            "translated_text": text,
            "mode": "noop",
        }

    if has_live_ai():
        res = _call_openai_compatible(
            [
                {
                    "role": "system",
                    "content": f"Translate the user text cleanly into ISO language '{target_lang}'. Return only the translated text.",
                },
                {"role": "user", "content": text},
            ]
        )
        if res:
            return {
                "source_language": source_lang,
                "target_language": target_lang,
                "translated_text": res.strip(),
                "mode": "live_llm",
            }

    fallback = deterministic_translate_to_en(text, source_lang) if target_lang == "en" else f"[{target_lang.upper()} demo translation] {text}"
    return {
        "source_language": source_lang,
        "target_language": target_lang,
        "translated_text": fallback or text,
        "mode": "deterministic",
    }
