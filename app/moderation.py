"""Ad-comment moderation rule engine + Meta Graph API live/demo executor."""

from __future__ import annotations

import logging
import re
from typing import Any

import httpx

from app.ai_engine import classify_intent_rules, classify_sentiment_rules
from app.config import get_brand_name, get_env, has_live_meta
from app.db import HelpdeskDB

logger = logging.getLogger(__name__)


def _rule_matches(rule: dict[str, Any], text: str) -> bool:
    if not rule.get("enabled", True):
        return False
    pattern = str(rule.get("pattern") or "").strip()
    if not pattern:
        return False
    rule_type = rule.get("rule_type", "keyword")
    lowered = text.lower()

    if rule_type == "keyword":
        terms = [t.strip().lower() for t in pattern.split(",") if t.strip()]
        return any(term in lowered for term in terms)
    if rule_type == "link_domain":
        domains = [d.strip().lower() for d in pattern.split(",") if d.strip()]
        return any(dom in lowered for dom in domains)
    if rule_type == "regex":
        try:
            return bool(re.search(pattern, text, flags=re.IGNORECASE))
        except re.error:
            return False
    return False


def _meta_hide_comment(external_comment_id: str, hide: bool) -> tuple[str, str]:
    """Call Meta Graph API POST /{comment-id} with is_hidden=true|false when live keys exist."""
    if not has_live_meta() or not external_comment_id or external_comment_id.startswith("demo_"):
        verb = "Hidden" if hide else "Unhidden"
        return "demo", f"[DEMO] {verb} comment locally (configure META_PAGE_ACCESS_TOKEN for live Meta Graph API)."

    token = get_env("META_PAGE_ACCESS_TOKEN", "").strip()
    url = f"https://graph.facebook.com/v21.0/{external_comment_id}"
    try:
        with httpx.Client(timeout=15.0) as client:
            resp = client.post(url, data={"is_hidden": "true" if hide else "false", "access_token": token})
            resp.raise_for_status()
            return "live", f"Meta Graph API updated is_hidden={hide} on {external_comment_id}."
    except Exception as exc:
        logger.warning("Meta Graph API hide/unhide failed (%s); recorded locally.", exc)
        return "demo", f"Meta API call failed ({exc}); updated local queue state."


def _meta_reply_comment(external_comment_id: str, reply_text: str) -> tuple[str, str]:
    """Call Meta Graph API POST /{comment-id}/comments when live keys exist."""
    if not has_live_meta() or not external_comment_id or external_comment_id.startswith("demo_"):
        return "demo", "[DEMO] Posted public ad-comment reply locally (live Meta Graph API simulated)."

    token = get_env("META_PAGE_ACCESS_TOKEN", "").strip()
    url = f"https://graph.facebook.com/v21.0/{external_comment_id}/comments"
    try:
        with httpx.Client(timeout=15.0) as client:
            resp = client.post(url, data={"message": reply_text, "access_token": token})
            resp.raise_for_status()
            return "live", f"Posted reply via Meta Graph API on {external_comment_id}."
    except Exception as exc:
        logger.warning("Meta Graph API reply failed (%s); recorded locally.", exc)
        return "demo", f"Meta API reply failed ({exc}); stored reply locally."


def evaluate_comment_against_rules(
    db: HelpdeskDB,
    comment: dict[str, Any],
    *,
    actor: str = "moderation_engine",
) -> dict[str, Any]:
    """Evaluate a single ad comment against enabled rules and apply matching action."""
    rules = db.list_moderation_rules()
    body = comment["body"]
    intent, _ = classify_intent_rules(body)
    sentiment = classify_sentiment_rules(body, intent)

    matched_rule: dict[str, Any] | None = None
    for rule in rules:
        if _rule_matches(rule, body):
            matched_rule = rule
            break

    if not matched_rule:
        updated = db.update_ad_comment(comment["id"], {"intent": intent, "sentiment": sentiment})
        return updated or comment

    db.increment_rule_hits(matched_rule["id"])
    action = matched_rule["action"]
    brand = get_brand_name()

    if action == "auto_hide":
        mode, detail = _meta_hide_comment(comment.get("external_comment_id") or "", hide=True)
        updated = db.update_ad_comment(
            comment["id"],
            {
                "status": "hidden",
                "matched_rule": matched_rule["name"],
                "intent": intent,
                "sentiment": sentiment,
            },
        )
        db.log_moderation_action(
            comment_id=comment["id"],
            action="auto_hide",
            actor=actor,
            mode=mode,
            rule_name=matched_rule["name"],
            detail=detail,
        )
        return updated or comment

    if action == "auto_reply":
        reply_tpl = matched_rule.get("reply_template") or (
            f"Thanks for asking! Check the product details link on this post or send us a DM and our {brand} team will help right away."
        )
        reply_text = reply_tpl.replace("{{brand_name}}", brand).replace(
            "{{author_handle}}", comment.get("author_handle", "")
        )
        mode, detail = _meta_reply_comment(comment.get("external_comment_id") or "", reply_text)
        updated = db.update_ad_comment(
            comment["id"],
            {
                "status": "replied",
                "matched_rule": matched_rule["name"],
                "reply_text": reply_text,
                "intent": intent,
                "sentiment": sentiment,
            },
        )
        db.log_moderation_action(
            comment_id=comment["id"],
            action="auto_reply",
            actor=actor,
            mode=mode,
            rule_name=matched_rule["name"],
            detail=detail,
        )
        return updated or comment

    # flag
    updated = db.update_ad_comment(
        comment["id"],
        {
            "status": "pending",
            "matched_rule": matched_rule["name"],
            "intent": intent,
            "sentiment": sentiment,
        },
    )
    db.log_moderation_action(
        comment_id=comment["id"],
        action="flag",
        actor=actor,
        mode="demo",
        rule_name=matched_rule["name"],
        detail=f"Flagged for manual agent review by rule '{matched_rule['name']}'.",
    )
    return updated or comment


def moderate_comment_manual(
    db: HelpdeskDB,
    *,
    comment_id: str,
    action: str,
    actor: str = "agent",
    reply_text: str | None = None,
) -> dict[str, Any]:
    """Perform manual approve, hide, unhide, or reply on an ad comment with audit logging."""
    comment = db.get_ad_comment(comment_id)
    if not comment:
        raise LookupError(f"Ad comment '{comment_id}' not found.")

    if action == "approve":
        updated = db.update_ad_comment(comment_id, {"status": "approved"})
        log = db.log_moderation_action(
            comment_id=comment_id,
            action="approve",
            actor=actor,
            mode="live" if has_live_meta() else "demo",
            rule_name=comment.get("matched_rule"),
            detail="Comment approved to remain visible on ad creative.",
        )
        return {"comment": updated, "log": log}

    if action == "hide":
        mode, detail = _meta_hide_comment(comment.get("external_comment_id") or "", hide=True)
        updated = db.update_ad_comment(comment_id, {"status": "hidden"})
        log = db.log_moderation_action(
            comment_id=comment_id,
            action="hide",
            actor=actor,
            mode=mode,
            rule_name=comment.get("matched_rule"),
            detail=detail,
        )
        return {"comment": updated, "log": log}

    if action == "unhide":
        mode, detail = _meta_hide_comment(comment.get("external_comment_id") or "", hide=False)
        updated = db.update_ad_comment(comment_id, {"status": "approved"})
        log = db.log_moderation_action(
            comment_id=comment_id,
            action="unhide",
            actor=actor,
            mode=mode,
            rule_name=comment.get("matched_rule"),
            detail=detail,
        )
        return {"comment": updated, "log": log}

    if action == "reply":
        if not reply_text or not reply_text.strip():
            raise ValueError("reply_text is required when action is 'reply'.")
        cleaned = reply_text.strip()
        mode, detail = _meta_reply_comment(comment.get("external_comment_id") or "", cleaned)
        updated = db.update_ad_comment(comment_id, {"status": "replied", "reply_text": cleaned})
        log = db.log_moderation_action(
            comment_id=comment_id,
            action="reply",
            actor=actor,
            mode=mode,
            rule_name=comment.get("matched_rule"),
            detail=detail,
        )
        return {"comment": updated, "log": log}

    raise ValueError("Unsupported moderation action. Use approve, hide, unhide, or reply.")
