"""FastAPI backend, omnichannel webhooks, live chat widget, and SPA static server for Open AI Helpdesk."""

from __future__ import annotations

import csv
import hmac
import io
import logging
import re
from contextlib import asynccontextmanager
from typing import Any, Literal

from fastapi import FastAPI, Header, HTTPException, Query, Request
from fastapi.encoders import jsonable_encoder
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse, PlainTextResponse, StreamingResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field, field_validator

from app.ai_engine import analyze_and_draft, extract_order_number, render_macro, translate_text
from app.config import (
    PROJECT_ROOT,
    get_brand_name,
    get_env,
    get_integrations_status,
    get_masked_settings,
    get_port,
    has_any_live_keys,
    save_env_settings,
)
from app.db import (
    VALID_CHANNELS,
    VALID_INTENTS,
    VALID_PRIORITIES,
    VALID_STATUSES,
    HelpdeskDB,
    close_all_connections,
)
from app.moderation import evaluate_comment_against_rules, moderate_comment_manual
from app.seed import seed_demo_database
from app.shopify_client import execute_shopify_order_action, get_shopify_sidebar_data
from app.widget import render_widget_js

logger = logging.getLogger(__name__)
WEB_DIST = PROJECT_ROOT / "web" / "dist"


def get_db() -> HelpdeskDB:
    return HelpdeskDB()


def _ensure_bootstrapped(db: HelpdeskDB) -> None:
    if db.count_tickets() == 0:
        seed_demo_database(db, reset=False)


@asynccontextmanager
async def lifespan(_app: FastAPI):
    db = get_db()
    _ensure_bootstrapped(db)
    yield
    close_all_connections()


app = FastAPI(
    title="Open AI Helpdesk",
    description="Free self-hosted AI helpdesk, omnichannel inbox, Shopify order sidebar, and ad-comment moderation.",
    version="0.1.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.exception_handler(RequestValidationError)
async def validation_exception_handler(_request: Request, exc: RequestValidationError) -> JSONResponse:
    cleaned_errors = []
    for err in exc.errors():
        item = dict(err)
        if isinstance(item.get("ctx"), dict):
            item["ctx"] = {k: str(v) for k, v in item["ctx"].items()}
        cleaned_errors.append(item)
    return JSONResponse(status_code=422, content={"detail": jsonable_encoder(cleaned_errors)})


@app.exception_handler(ValueError)
async def value_error_handler(_request: Request, exc: ValueError) -> JSONResponse:
    return JSONResponse(status_code=400, content={"detail": str(exc)})


# ── Helpers ─────────────────────────────────────────────────────────────


def _rows_to_csv_response(
    rows: list[dict[str, Any]],
    filename: str,
    default_fieldnames: list[str],
) -> StreamingResponse:
    buf = io.StringIO()
    fieldnames = list(rows[0].keys()) if rows else default_fieldnames
    writer = csv.DictWriter(buf, fieldnames=fieldnames)
    writer.writeheader()
    for r in rows:
        writer.writerow({k: r.get(k, "") for k in fieldnames})
    buf.seek(0)
    return StreamingResponse(
        iter([buf.getvalue()]),
        media_type="text/csv; charset=utf-8",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


def _verify_webhook_secret(header_secret: str | None) -> None:
    expected = get_env("WEBHOOK_SHARED_SECRET", "").strip()
    if not expected:
        return
    if not header_secret or not hmac.compare_digest(header_secret.strip(), expected):
        raise HTTPException(status_code=401, detail="Invalid or missing X-Webhook-Secret header.")


def _create_ingested_ticket(
    db: HelpdeskDB,
    *,
    channel: str,
    subject: str,
    body: str,
    customer_name: str,
    customer_email: str | None = None,
    customer_handle: str | None = None,
    order_number: str | None = None,
    priority: str = "normal",
    assignee: str | None = None,
    tags: list[str] | None = None,
    external_id: str | None = None,
    is_demo: bool = False,
) -> dict[str, Any]:
    detected_order_num = order_number or extract_order_number(f"{subject} {body}")
    matched_orders = db.find_demo_orders(customer_email=customer_email, order_number=detected_order_num)
    matched_order = matched_orders[0] if matched_orders else None
    if not detected_order_num and matched_order:
        detected_order_num = matched_order["order_number"]

    ai_config = db.get_ai_config()
    triage = analyze_and_draft(
        subject=subject,
        body=body,
        customer_name=customer_name,
        ai_config=ai_config,
        order=matched_order,
    )

    resolved_priority = priority
    if resolved_priority == "normal" and triage["sentiment"] == "urgent":
        resolved_priority = "urgent"

    ticket = db.create_ticket(
        {
            "external_id": external_id,
            "channel": channel,
            "subject": subject,
            "status": "open",
            "priority": resolved_priority,
            "assignee": assignee,
            "customer_name": customer_name,
            "customer_email": customer_email,
            "customer_handle": customer_handle,
            "order_number": detected_order_num,
            "tags": tags or [triage["intent"]],
            "intent": triage["intent"],
            "sentiment": triage["sentiment"],
            "language": triage["language"],
            "ai_draft": triage["draft"],
            "ai_draft_translated": triage["draft_translated"],
            "ai_confidence": triage["confidence"],
            "ai_deflected": False,
            "is_demo": is_demo,
        }
    )

    db.add_message(
        ticket["id"],
        sender_type="customer",
        sender_name=customer_name,
        body=body,
        translated_body=triage["translated_body"],
        language=triage["language"],
        is_internal=False,
        ai_generated=False,
    )

    if triage["should_auto_send"] and triage["draft"]:
        db.add_message(
            ticket["id"],
            sender_type="ai",
            sender_name="AI Auto-Reply",
            body=triage["draft"],
            translated_body=triage["draft_translated"],
            language=triage["language"],
            is_internal=False,
            ai_generated=True,
        )
        db.update_ticket(
            ticket["id"],
            {
                "status": "pending",
                "ai_deflected": True,
                "assignee": assignee or "AI Agent",
            },
        )

    return db.get_ticket(ticket["id"])  # type: ignore[return-value]


# ── Pydantic Request Models ─────────────────────────────────────────────


class TicketCreateRequest(BaseModel):
    channel: Literal[
        "email",
        "live_chat",
        "whatsapp",
        "instagram_dm",
        "fb_ad_comment",
        "ig_ad_comment",
        "tiktok_ad_comment",
    ]
    subject: str = Field(..., min_length=1, max_length=240)
    body: str = Field(..., min_length=1, max_length=8000)
    customer_name: str = Field(..., min_length=1, max_length=120)
    customer_email: str | None = Field(default=None, max_length=200)
    customer_handle: str | None = Field(default=None, max_length=120)
    order_number: str | None = Field(default=None, max_length=40)
    priority: Literal["low", "normal", "high", "urgent"] = "normal"
    assignee: str | None = Field(default=None, max_length=80)
    tags: list[str] = Field(default_factory=list)

    @field_validator("subject", "body", "customer_name")
    @classmethod
    def _strip_required(cls, v: str) -> str:
        s = v.strip()
        if not s:
            raise ValueError("Field cannot be blank.")
        return s


class TicketUpdateRequest(BaseModel):
    subject: str | None = Field(default=None, min_length=1, max_length=240)
    status: Literal["open", "pending", "resolved"] | None = None
    priority: Literal["low", "normal", "high", "urgent"] | None = None
    assignee: str | None = Field(default=None, max_length=80)
    order_number: str | None = Field(default=None, max_length=40)
    intent: Literal[
        "wismo", "return", "exchange", "refund", "product_question", "complaint", "spam", "general"
    ] | None = None
    tags: list[str] | None = None
    ai_draft: str | None = None


class MessageCreateRequest(BaseModel):
    sender_type: Literal["agent", "customer", "ai"] = "agent"
    sender_name: str = Field(default="Support Agent", min_length=1, max_length=100)
    body: str = Field(..., min_length=1, max_length=8000)
    is_internal: bool = False
    ai_generated: bool = False
    mark_status: Literal["open", "pending", "resolved"] | None = None

    @field_validator("body", "sender_name")
    @classmethod
    def _strip_text(cls, v: str) -> str:
        s = v.strip()
        if not s:
            raise ValueError("Field cannot be blank.")
        return s


class ApproveDraftRequest(BaseModel):
    body: str | None = Field(default=None, max_length=8000)
    sender_name: str = Field(default="Support Agent", min_length=1, max_length=100)
    mark_resolved: bool = False


class ShopifyOrderActionRequest(BaseModel):
    action_type: Literal["refund", "cancel", "edit_address"]
    ticket_id: str | None = None
    actor: str = Field(default="Support Agent", min_length=1, max_length=100)
    confirmed: bool = False
    amount: float | None = Field(default=None, gt=0)
    reason: str | None = Field(default=None, max_length=300)
    restock: bool = True
    name: str | None = Field(default=None, max_length=120)
    address1: str | None = Field(default=None, max_length=200)
    city: str | None = Field(default=None, max_length=100)
    province: str | None = Field(default=None, max_length=100)
    zip: str | None = Field(default=None, max_length=30)
    country: str | None = Field(default=None, max_length=60)
    order_number: str | None = Field(default=None, max_length=40)


class MacroCreateRequest(BaseModel):
    name: str = Field(..., min_length=1, max_length=120)
    shortcut: str = Field(..., min_length=1, max_length=40)
    intent: Literal[
        "wismo", "return", "exchange", "refund", "product_question", "complaint", "spam", "general"
    ] = "general"
    body: str = Field(..., min_length=1, max_length=5000)

    @field_validator("name", "shortcut", "body")
    @classmethod
    def _non_empty(cls, v: str) -> str:
        s = v.strip()
        if not s:
            raise ValueError("Field cannot be blank.")
        return s


class MacroUpdateRequest(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=120)
    shortcut: str | None = Field(default=None, min_length=1, max_length=40)
    intent: Literal[
        "wismo", "return", "exchange", "refund", "product_question", "complaint", "spam", "general"
    ] | None = None
    body: str | None = Field(default=None, min_length=1, max_length=5000)


class MacroRenderRequest(BaseModel):
    ticket_id: str | None = None
    context: dict[str, Any] = Field(default_factory=dict)


class AIConfigUpdateRequest(BaseModel):
    brand_voice: str = Field(..., min_length=5, max_length=1500)
    tone: Literal["friendly_concise", "luxury_concierge", "direct_operational", "playful_dtc"] = "friendly_concise"
    return_window_days: int = Field(default=30, ge=0, le=365)
    signature: str = Field(..., min_length=1, max_length=160)
    policy_notes: str = Field(..., min_length=5, max_length=2500)
    auto_send_intents: list[
        Literal["wismo", "return", "exchange", "refund", "product_question", "complaint", "general"]
    ] = Field(default_factory=list)
    auto_translate_enabled: bool = True


class TranslateRequest(BaseModel):
    text: str = Field(..., min_length=1, max_length=6000)
    target_language: str = Field(default="en", min_length=2, max_length=5)


class ModerationRuleCreateRequest(BaseModel):
    name: str = Field(..., min_length=1, max_length=120)
    rule_type: Literal["keyword", "regex", "link_domain"]
    pattern: str = Field(..., min_length=1, max_length=500)
    action: Literal["auto_hide", "auto_reply", "flag"]
    reply_template: str | None = Field(default=None, max_length=1000)
    enabled: bool = True

    @field_validator("pattern")
    @classmethod
    def _validate_pattern(cls, v: str, info) -> str:
        s = v.strip()
        if not s:
            raise ValueError("Pattern cannot be blank.")
        if info.data.get("rule_type") == "regex":
            try:
                re.compile(s)
            except re.error as exc:
                raise ValueError(f"Invalid regular expression: {exc}") from exc
        return s


class ModerationRuleUpdateRequest(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=120)
    rule_type: Literal["keyword", "regex", "link_domain"] | None = None
    pattern: str | None = Field(default=None, min_length=1, max_length=500)
    action: Literal["auto_hide", "auto_reply", "flag"] | None = None
    reply_template: str | None = Field(default=None, max_length=1000)
    enabled: bool | None = None


class ModerationActionRequest(BaseModel):
    action: Literal["approve", "hide", "unhide", "reply"]
    actor: str = Field(default="Support Agent", min_length=1, max_length=100)
    reply_text: str | None = Field(default=None, max_length=2000)


class AdCommentCreateRequest(BaseModel):
    platform: Literal["facebook", "instagram", "tiktok"]
    ad_name: str = Field(default="Active Ad Creative", min_length=1, max_length=160)
    campaign_name: str = Field(default="Prospecting", min_length=1, max_length=160)
    post_id: str = Field(default="post_live_001", min_length=1, max_length=120)
    author_name: str = Field(..., min_length=1, max_length=120)
    author_handle: str = Field(..., min_length=1, max_length=120)
    body: str = Field(..., min_length=1, max_length=3000)
    external_comment_id: str | None = Field(default=None, max_length=120)
    create_ticket: bool = True


class EmailWebhookPayload(BaseModel):
    from_email: str = Field(..., min_length=3, max_length=200)
    from_name: str | None = Field(default=None, max_length=120)
    subject: str = Field(..., min_length=1, max_length=240)
    body: str = Field(..., min_length=1, max_length=10000)
    message_id: str | None = Field(default=None, max_length=160)

    @field_validator("from_email")
    @classmethod
    def _valid_email(cls, v: str) -> str:
        s = v.strip()
        if "@" not in s or "." not in s.split("@")[-1]:
            raise ValueError("from_email must be a valid email address.")
        return s


class WhatsAppWebhookPayload(BaseModel):
    from_phone: str = Field(..., min_length=5, max_length=40)
    profile_name: str = Field(default="WhatsApp Customer", min_length=1, max_length=120)
    body: str = Field(..., min_length=1, max_length=5000)
    message_id: str | None = Field(default=None, max_length=160)


class MetaWebhookPayload(BaseModel):
    event_type: Literal["instagram_dm", "fb_ad_comment", "ig_ad_comment"]
    sender_name: str = Field(..., min_length=1, max_length=120)
    sender_handle: str = Field(..., min_length=1, max_length=120)
    body: str = Field(..., min_length=1, max_length=5000)
    external_id: str | None = Field(default=None, max_length=120)
    ad_name: str = Field(default="Meta Ad Creative", max_length=160)
    campaign_name: str = Field(default="Meta Paid Social", max_length=160)
    post_id: str = Field(default="meta_post_001", max_length=120)


class TikTokWebhookPayload(BaseModel):
    author_name: str = Field(..., min_length=1, max_length=120)
    author_handle: str = Field(..., min_length=1, max_length=120)
    body: str = Field(..., min_length=1, max_length=3000)
    comment_id: str | None = Field(default=None, max_length=120)
    ad_name: str = Field(default="TikTok Spark Ad", max_length=160)
    campaign_name: str = Field(default="TikTok Prospecting", max_length=160)
    video_id: str = Field(default="tt_video_001", max_length=120)


class LiveChatWebhookPayload(BaseModel):
    ticket_id: str | None = Field(default=None, max_length=60)
    customer_name: str = Field(default="Store Visitor", min_length=1, max_length=120)
    customer_email: str | None = Field(default=None, max_length=200)
    body: str = Field(..., min_length=1, max_length=5000)


class SettingsUpdateRequest(BaseModel):
    values: dict[str, Any]


# ── Health & Widget ─────────────────────────────────────────────────────


@app.get("/api/health")
def health() -> dict[str, Any]:
    db = get_db()
    live_keys = has_any_live_keys()
    return {
        "status": "ok",
        "app": "Open AI Helpdesk",
        "version": "0.1.0",
        "port": get_port(),
        "brand_name": get_brand_name(),
        "is_demo_data": not live_keys,
        "has_live_keys": live_keys,
        "ticket_count": db.count_tickets(),
        "integrations": get_integrations_status(),
    }


@app.get("/widget.js")
def serve_widget_js() -> PlainTextResponse:
    js = render_widget_js(get_brand_name())
    return PlainTextResponse(
        js,
        media_type="application/javascript; charset=utf-8",
        headers={"Cache-Control": "no-cache"},
    )


@app.get("/api/widget/thread/{ticket_id}")
def widget_thread(ticket_id: str) -> dict[str, Any]:
    db = get_db()
    ticket = db.get_ticket(ticket_id)
    if not ticket:
        raise HTTPException(status_code=404, detail="Chat session not found.")
    public_messages = [m for m in ticket.get("messages", []) if not m.get("is_internal")]
    return {"ticket_id": ticket["id"], "status": ticket["status"], "messages": public_messages}


# ── Unified Omnichannel Inbox ───────────────────────────────────────────


@app.get("/api/tickets")
def list_tickets(
    channel: str | None = Query(default=None),
    status: str | None = Query(default=None),
    assignee: str | None = Query(default=None),
    priority: str | None = Query(default=None),
    intent: str | None = Query(default=None),
    tag: str | None = Query(default=None),
    q: str | None = Query(default=None),
    limit: int = Query(default=100, ge=1, le=500),
) -> dict[str, Any]:
    if channel and channel not in VALID_CHANNELS:
        raise HTTPException(status_code=400, detail=f"Invalid channel '{channel}'.")
    if status and status not in VALID_STATUSES:
        raise HTTPException(status_code=400, detail=f"Invalid status '{status}'.")
    if priority and priority not in VALID_PRIORITIES:
        raise HTTPException(status_code=400, detail=f"Invalid priority '{priority}'.")
    if intent and intent not in VALID_INTENTS:
        raise HTTPException(status_code=400, detail=f"Invalid intent '{intent}'.")

    db = get_db()
    tickets = db.list_tickets(
        channel=channel,
        status=status,
        assignee=assignee,
        priority=priority,
        intent=intent,
        tag=tag,
        q=q,
        limit=limit,
    )
    all_tickets = db.list_tickets(limit=500)
    channel_counts: dict[str, int] = {}
    status_counts: dict[str, int] = {"open": 0, "pending": 0, "resolved": 0}
    assignees: set[str] = set()
    for t in all_tickets:
        channel_counts[t["channel"]] = channel_counts.get(t["channel"], 0) + 1
        status_counts[t["status"]] = status_counts.get(t["status"], 0) + 1
        if t.get("assignee"):
            assignees.add(t["assignee"])

    return {
        "tickets": tickets,
        "total": len(tickets),
        "facets": {
            "channels": channel_counts,
            "statuses": status_counts,
            "assignees": sorted(assignees),
        },
    }


@app.post("/api/tickets", status_code=201)
def create_ticket(req: TicketCreateRequest) -> dict[str, Any]:
    db = get_db()
    ticket = _create_ingested_ticket(
        db,
        channel=req.channel,
        subject=req.subject,
        body=req.body,
        customer_name=req.customer_name,
        customer_email=req.customer_email,
        customer_handle=req.customer_handle,
        order_number=req.order_number,
        priority=req.priority,
        assignee=req.assignee,
        tags=req.tags or None,
        is_demo=not has_any_live_keys(),
    )
    return {"ticket": ticket}


@app.get("/api/tickets/{ticket_id}")
def get_ticket(ticket_id: str) -> dict[str, Any]:
    db = get_db()
    ticket = db.get_ticket(ticket_id)
    if not ticket:
        raise HTTPException(status_code=404, detail="Ticket not found.")
    shopify = get_shopify_sidebar_data(db, ticket)
    return {"ticket": ticket, "shopify": shopify}


@app.patch("/api/tickets/{ticket_id}")
def update_ticket(ticket_id: str, req: TicketUpdateRequest) -> dict[str, Any]:
    db = get_db()
    updates = req.model_dump(exclude_unset=True)
    updated = db.update_ticket(ticket_id, updates)
    if not updated:
        raise HTTPException(status_code=404, detail="Ticket not found.")
    return {"ticket": updated}


@app.delete("/api/tickets/{ticket_id}")
def delete_ticket(ticket_id: str) -> dict[str, Any]:
    db = get_db()
    deleted = db.delete_ticket(ticket_id)
    if not deleted:
        raise HTTPException(status_code=404, detail="Ticket not found.")
    return {"status": "deleted", "ticket_id": ticket_id}


@app.post("/api/tickets/{ticket_id}/messages", status_code=201)
def post_message(ticket_id: str, req: MessageCreateRequest) -> dict[str, Any]:
    db = get_db()
    ticket = db.get_ticket(ticket_id)
    if not ticket:
        raise HTTPException(status_code=404, detail="Ticket not found.")
    msg = db.add_message(
        ticket_id,
        sender_type=req.sender_type,
        sender_name=req.sender_name,
        body=req.body,
        is_internal=req.is_internal,
        ai_generated=req.ai_generated,
    )
    if req.mark_status:
        db.update_ticket(ticket_id, {"status": req.mark_status})
    updated = db.get_ticket(ticket_id)
    return {"message": msg, "ticket": updated}


@app.post("/api/tickets/{ticket_id}/ai-draft")
def regenerate_ai_draft(ticket_id: str) -> dict[str, Any]:
    db = get_db()
    ticket = db.get_ticket(ticket_id)
    if not ticket:
        raise HTTPException(status_code=404, detail="Ticket not found.")
    customer_msgs = [m for m in ticket.get("messages", []) if m["sender_type"] == "customer"]
    latest_body = customer_msgs[-1]["body"] if customer_msgs else ticket["subject"]
    shopify = get_shopify_sidebar_data(db, ticket)
    order = shopify["orders"][0] if shopify["orders"] else None
    triage = analyze_and_draft(
        subject=ticket["subject"],
        body=latest_body,
        customer_name=ticket["customer_name"],
        ai_config=db.get_ai_config(),
        order=order,
    )
    updated = db.update_ticket(
        ticket_id,
        {
            "intent": triage["intent"],
            "sentiment": triage["sentiment"],
            "language": triage["language"],
            "ai_draft": triage["draft"],
            "ai_draft_translated": triage["draft_translated"],
            "ai_confidence": triage["confidence"],
        },
    )
    return {"ticket": updated, "triage": triage}


@app.post("/api/tickets/{ticket_id}/approve-draft")
def approve_ai_draft(ticket_id: str, req: ApproveDraftRequest) -> dict[str, Any]:
    db = get_db()
    ticket = db.get_ticket(ticket_id)
    if not ticket:
        raise HTTPException(status_code=404, detail="Ticket not found.")
    draft_text = (req.body or ticket.get("ai_draft") or "").strip()
    if not draft_text:
        raise HTTPException(status_code=400, detail="No draft reply available to approve and send.")

    msg = db.add_message(
        ticket_id,
        sender_type="ai",
        sender_name=f"{req.sender_name} (AI Approved)",
        body=draft_text,
        translated_body=ticket.get("ai_draft_translated"),
        language=ticket.get("language", "en"),
        is_internal=False,
        ai_generated=True,
    )
    next_status = "resolved" if req.mark_resolved else "pending"
    updated = db.update_ticket(
        ticket_id,
        {"status": next_status, "ai_deflected": True, "ai_draft": None},
    )
    return {"message": msg, "ticket": updated}


# ── Shopify Sidebar & Order Actions ─────────────────────────────────────


@app.get("/api/tickets/{ticket_id}/shopify")
def ticket_shopify_sidebar(ticket_id: str) -> dict[str, Any]:
    db = get_db()
    ticket = db.get_ticket(ticket_id)
    if not ticket:
        raise HTTPException(status_code=404, detail="Ticket not found.")
    return get_shopify_sidebar_data(db, ticket)


@app.post("/api/shopify/orders/{order_id:path}/action")
def shopify_order_action(order_id: str, req: ShopifyOrderActionRequest) -> dict[str, Any]:
    if not req.confirmed:
        raise HTTPException(
            status_code=400,
            detail="Shopify order actions require explicit confirmation (confirmed=true).",
        )
    db = get_db()
    payload = req.model_dump(exclude={"action_type", "ticket_id", "actor", "confirmed"}, exclude_none=True)
    try:
        result = execute_shopify_order_action(
            db,
            order_id=order_id,
            action_type=req.action_type,
            ticket_id=req.ticket_id,
            actor=req.actor,
            payload=payload,
        )
    except LookupError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except RuntimeError as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from exc

    if req.ticket_id and db.get_ticket(req.ticket_id):
        db.add_message(
            req.ticket_id,
            sender_type="agent",
            sender_name=req.actor,
            body=f"Shopify action logged: {result['message']}",
            is_internal=True,
            ai_generated=False,
        )
    return result


@app.get("/api/shopify/audit-logs")
def list_shopify_audit_logs(
    ticket_id: str | None = Query(default=None),
    limit: int = Query(default=50, ge=1, le=200),
) -> dict[str, Any]:
    db = get_db()
    return {"logs": db.list_order_action_logs(ticket_id=ticket_id, limit=limit)}


# ── Inbound Omnichannel Webhooks ────────────────────────────────────────


@app.post("/api/webhooks/email", status_code=201)
def webhook_email(
    payload: EmailWebhookPayload,
    x_webhook_secret: str | None = Header(default=None),
) -> dict[str, Any]:
    _verify_webhook_secret(x_webhook_secret)
    db = get_db()
    name = (payload.from_name or payload.from_email.split("@")[0]).strip()
    ticket = _create_ingested_ticket(
        db,
        channel="email",
        subject=payload.subject,
        body=payload.body,
        customer_name=name,
        customer_email=payload.from_email,
        external_id=payload.message_id,
        is_demo=not has_any_live_keys(),
    )
    return {"status": "received", "ticket": ticket}


@app.post("/api/webhooks/whatsapp", status_code=201)
def webhook_whatsapp(
    payload: WhatsAppWebhookPayload,
    x_webhook_secret: str | None = Header(default=None),
) -> dict[str, Any]:
    _verify_webhook_secret(x_webhook_secret)
    db = get_db()
    ticket = _create_ingested_ticket(
        db,
        channel="whatsapp",
        subject=f"WhatsApp from {payload.profile_name}",
        body=payload.body,
        customer_name=payload.profile_name,
        customer_handle=payload.from_phone,
        external_id=payload.message_id,
        is_demo=not has_any_live_keys(),
    )
    return {"status": "received", "ticket": ticket}


@app.get("/api/webhooks/meta")
def webhook_meta_verify(
    hub_mode: str | None = Query(default=None, alias="hub.mode"),
    hub_verify_token: str | None = Query(default=None, alias="hub.verify_token"),
    hub_challenge: str | None = Query(default=None, alias="hub.challenge"),
) -> PlainTextResponse:
    expected = get_env("META_WEBHOOK_VERIFY_TOKEN", "").strip()
    if hub_mode != "subscribe" or not hub_challenge:
        raise HTTPException(status_code=400, detail="Missing Meta hub.mode=subscribe or hub.challenge.")
    if expected and (not hub_verify_token or not hmac.compare_digest(hub_verify_token, expected)):
        raise HTTPException(status_code=403, detail="Meta webhook verify token mismatch.")
    return PlainTextResponse(hub_challenge)


@app.post("/api/webhooks/meta", status_code=201)
def webhook_meta(
    payload: MetaWebhookPayload,
    x_webhook_secret: str | None = Header(default=None),
) -> dict[str, Any]:
    _verify_webhook_secret(x_webhook_secret)
    db = get_db()
    ticket = _create_ingested_ticket(
        db,
        channel=payload.event_type,
        subject=f"{payload.event_type.replace('_', ' ').title()}: {payload.body[:72]}",
        body=payload.body,
        customer_name=payload.sender_name,
        customer_handle=payload.sender_handle,
        external_id=payload.external_id,
        is_demo=not has_any_live_keys(),
    )

    comment = None
    if payload.event_type in ("fb_ad_comment", "ig_ad_comment"):
        platform = "facebook" if payload.event_type == "fb_ad_comment" else "instagram"
        created = db.create_ad_comment(
            {
                "external_comment_id": payload.external_id,
                "platform": platform,
                "ad_name": payload.ad_name,
                "campaign_name": payload.campaign_name,
                "post_id": payload.post_id,
                "author_name": payload.sender_name,
                "author_handle": payload.sender_handle,
                "body": payload.body,
                "ticket_id": ticket["id"],
                "is_demo": not has_any_live_keys(),
            }
        )
        comment = evaluate_comment_against_rules(db, created)

    return {"status": "received", "ticket": ticket, "ad_comment": comment}


@app.post("/api/webhooks/tiktok", status_code=201)
def webhook_tiktok(
    payload: TikTokWebhookPayload,
    x_webhook_secret: str | None = Header(default=None),
) -> dict[str, Any]:
    _verify_webhook_secret(x_webhook_secret)
    db = get_db()
    ticket = _create_ingested_ticket(
        db,
        channel="tiktok_ad_comment",
        subject=f"TikTok Ad Comment: {payload.body[:72]}",
        body=payload.body,
        customer_name=payload.author_name,
        customer_handle=payload.author_handle,
        external_id=payload.comment_id,
        is_demo=not has_any_live_keys(),
    )
    created = db.create_ad_comment(
        {
            "external_comment_id": payload.comment_id,
            "platform": "tiktok",
            "ad_name": payload.ad_name,
            "campaign_name": payload.campaign_name,
            "post_id": payload.video_id,
            "author_name": payload.author_name,
            "author_handle": payload.author_handle,
            "body": payload.body,
            "ticket_id": ticket["id"],
            "is_demo": not has_any_live_keys(),
        }
    )
    comment = evaluate_comment_against_rules(db, created)
    return {"status": "received", "ticket": ticket, "ad_comment": comment}


@app.post("/api/webhooks/live-chat", status_code=201)
def webhook_live_chat(payload: LiveChatWebhookPayload) -> dict[str, Any]:
    db = get_db()
    if payload.ticket_id:
        existing = db.get_ticket(payload.ticket_id)
        if existing:
            db.add_message(
                existing["id"],
                sender_type="customer",
                sender_name=payload.customer_name,
                body=payload.body,
                is_internal=False,
                ai_generated=False,
            )
            shopify = get_shopify_sidebar_data(db, existing)
            order = shopify["orders"][0] if shopify["orders"] else None
            triage = analyze_and_draft(
                subject=existing["subject"],
                body=payload.body,
                customer_name=existing["customer_name"],
                ai_config=db.get_ai_config(),
                order=order,
            )
            db.update_ticket(
                existing["id"],
                {
                    "status": "open",
                    "intent": triage["intent"],
                    "sentiment": triage["sentiment"],
                    "ai_draft": triage["draft"],
                    "ai_confidence": triage["confidence"],
                },
            )
            return {"status": "appended", "ticket": db.get_ticket(existing["id"])}

    ticket = _create_ingested_ticket(
        db,
        channel="live_chat",
        subject=f"Live Chat: {payload.body[:72]}",
        body=payload.body,
        customer_name=payload.customer_name,
        customer_email=payload.customer_email,
        is_demo=not has_any_live_keys(),
    )
    return {"status": "received", "ticket": ticket}


# ── AI Config, Translate, & Macros ──────────────────────────────────────


@app.get("/api/ai/config")
def get_ai_config() -> dict[str, Any]:
    db = get_db()
    return {"config": db.get_ai_config()}


@app.put("/api/ai/config")
def update_ai_config(req: AIConfigUpdateRequest) -> dict[str, Any]:
    db = get_db()
    saved = db.save_ai_config(req.model_dump())
    return {"config": saved}


@app.post("/api/ai/translate")
def ai_translate(req: TranslateRequest) -> dict[str, Any]:
    return translate_text(req.text, target_lang=req.target_language.lower())


@app.get("/api/macros")
def list_macros() -> dict[str, Any]:
    db = get_db()
    return {"macros": db.list_macros()}


@app.post("/api/macros", status_code=201)
def create_macro(req: MacroCreateRequest) -> dict[str, Any]:
    db = get_db()
    variables = sorted(set(re.findall(r"\{\{\s*([a-zA-Z0-9_]+)\s*\}\}", req.body)))
    macro = db.create_macro({**req.model_dump(), "variables": variables})
    return {"macro": macro}


@app.patch("/api/macros/{macro_id}")
def update_macro(macro_id: str, req: MacroUpdateRequest) -> dict[str, Any]:
    db = get_db()
    updates = req.model_dump(exclude_unset=True)
    if "body" in updates:
        updates["variables"] = sorted(set(re.findall(r"\{\{\s*([a-zA-Z0-9_]+)\s*\}\}", updates["body"])))
    macro = db.update_macro(macro_id, updates)
    if not macro:
        raise HTTPException(status_code=404, detail="Macro not found.")
    return {"macro": macro}


@app.delete("/api/macros/{macro_id}")
def delete_macro(macro_id: str) -> dict[str, Any]:
    db = get_db()
    if not db.delete_macro(macro_id):
        raise HTTPException(status_code=404, detail="Macro not found.")
    return {"status": "deleted", "macro_id": macro_id}


@app.post("/api/macros/{macro_id}/render")
def render_macro_endpoint(macro_id: str, req: MacroRenderRequest) -> dict[str, Any]:
    db = get_db()
    macro = db.get_macro(macro_id)
    if not macro:
        raise HTTPException(status_code=404, detail="Macro not found.")

    ai_cfg = db.get_ai_config()
    ctx: dict[str, Any] = {
        "brand_name": get_brand_name(),
        "return_window": ai_cfg.get("return_window_days", 30),
    }
    if req.ticket_id:
        ticket = db.get_ticket(req.ticket_id)
        if not ticket:
            raise HTTPException(status_code=404, detail="Ticket not found.")
        ctx["customer_name"] = ticket["customer_name"].split()[0] if ticket["customer_name"] else "there"
        ctx["order_number"] = ticket.get("order_number") or ""
        shopify = get_shopify_sidebar_data(db, ticket)
        if shopify["orders"]:
            ord0 = shopify["orders"][0]
            ctx["order_number"] = ctx["order_number"] or ord0.get("order_number", "")
            ctx["tracking_number"] = ord0.get("tracking_number") or ""
            ctx["tracking_url"] = ord0.get("tracking_url") or ""
    ctx.update(req.context)
    return {"rendered": render_macro(macro["body"], ctx), "context": ctx}


# ── Ad-Comment Moderation Queue & Rules ─────────────────────────────────


@app.get("/api/moderation/comments")
def list_moderation_comments(
    platform: str | None = Query(default=None),
    status: str | None = Query(default=None),
    q: str | None = Query(default=None),
) -> dict[str, Any]:
    if platform and platform not in ("facebook", "instagram", "tiktok"):
        raise HTTPException(status_code=400, detail="Invalid platform. Use facebook, instagram, or tiktok.")
    if status and status not in ("pending", "approved", "hidden", "replied"):
        raise HTTPException(status_code=400, detail="Invalid moderation status.")
    db = get_db()
    comments = db.list_ad_comments(platform=platform, status=status, q=q)
    return {"comments": comments, "total": len(comments)}


@app.post("/api/moderation/comments", status_code=201)
def ingest_moderation_comment(req: AdCommentCreateRequest) -> dict[str, Any]:
    db = get_db()
    ticket_id = None
    if req.create_ticket:
        ch_map = {
            "facebook": "fb_ad_comment",
            "instagram": "ig_ad_comment",
            "tiktok": "tiktok_ad_comment",
        }
        ticket = _create_ingested_ticket(
            db,
            channel=ch_map[req.platform],
            subject=f"{req.platform.title()} Ad Comment: {req.body[:72]}",
            body=req.body,
            customer_name=req.author_name,
            customer_handle=req.author_handle,
            external_id=req.external_comment_id,
            is_demo=not has_any_live_keys(),
        )
        ticket_id = ticket["id"]

    created = db.create_ad_comment(
        {
            "external_comment_id": req.external_comment_id,
            "platform": req.platform,
            "ad_name": req.ad_name,
            "campaign_name": req.campaign_name,
            "post_id": req.post_id,
            "author_name": req.author_name,
            "author_handle": req.author_handle,
            "body": req.body,
            "ticket_id": ticket_id,
            "is_demo": not has_any_live_keys(),
        }
    )
    evaluated = evaluate_comment_against_rules(db, created)
    return {"comment": evaluated}


@app.post("/api/moderation/comments/{comment_id}/action")
def moderate_comment(comment_id: str, req: ModerationActionRequest) -> dict[str, Any]:
    db = get_db()
    try:
        result = moderate_comment_manual(
            db,
            comment_id=comment_id,
            action=req.action,
            actor=req.actor,
            reply_text=req.reply_text,
        )
    except LookupError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    return result


@app.post("/api/moderation/run-rules")
def run_moderation_rules() -> dict[str, Any]:
    db = get_db()
    pending = db.list_ad_comments(status="pending")
    updated = [evaluate_comment_against_rules(db, c) for c in pending]
    return {"evaluated": len(updated), "comments": updated}


@app.get("/api/moderation/rules")
def list_moderation_rules() -> dict[str, Any]:
    db = get_db()
    return {"rules": db.list_moderation_rules()}


@app.post("/api/moderation/rules", status_code=201)
def create_moderation_rule(req: ModerationRuleCreateRequest) -> dict[str, Any]:
    db = get_db()
    rule = db.create_moderation_rule(req.model_dump())
    return {"rule": rule}


@app.patch("/api/moderation/rules/{rule_id}")
def update_moderation_rule(rule_id: str, req: ModerationRuleUpdateRequest) -> dict[str, Any]:
    db = get_db()
    existing = db.get_moderation_rule(rule_id)
    if not existing:
        raise HTTPException(status_code=404, detail="Moderation rule not found.")
    updates = req.model_dump(exclude_unset=True)
    effective_type = updates.get("rule_type", existing["rule_type"])
    effective_pattern = updates.get("pattern", existing["pattern"])
    if effective_type == "regex":
        try:
            re.compile(effective_pattern)
        except re.error as exc:
            raise HTTPException(status_code=400, detail=f"Invalid regular expression: {exc}") from exc
    rule = db.update_moderation_rule(rule_id, updates)
    return {"rule": rule}


@app.delete("/api/moderation/rules/{rule_id}")
def delete_moderation_rule(rule_id: str) -> dict[str, Any]:
    db = get_db()
    if not db.delete_moderation_rule(rule_id):
        raise HTTPException(status_code=404, detail="Moderation rule not found.")
    return {"status": "deleted", "rule_id": rule_id}


@app.get("/api/moderation/audit-logs")
def list_moderation_audit_logs(limit: int = Query(default=100, ge=1, le=300)) -> dict[str, Any]:
    db = get_db()
    return {"logs": db.list_moderation_audit_logs(limit=limit)}


# ── Analytics & CSV Exports ─────────────────────────────────────────────


@app.get("/api/analytics")
def get_analytics(days: int = Query(default=30, ge=0, le=365)) -> dict[str, Any]:
    db = get_db()
    return db.compute_analytics(days=days if days > 0 else None)


@app.get("/api/exports/tickets.csv")
def export_tickets_csv(
    channel: str | None = Query(default=None),
    status: str | None = Query(default=None),
    intent: str | None = Query(default=None),
) -> StreamingResponse:
    if channel and channel not in VALID_CHANNELS:
        raise HTTPException(status_code=400, detail=f"Invalid channel '{channel}'.")
    if status and status not in VALID_STATUSES:
        raise HTTPException(status_code=400, detail=f"Invalid status '{status}'.")
    if intent and intent not in VALID_INTENTS:
        raise HTTPException(status_code=400, detail=f"Invalid intent '{intent}'.")

    db = get_db()
    tickets = db.list_tickets(channel=channel, status=status, intent=intent, limit=500)
    rows = [
        {
            "id": t["id"],
            "channel": t["channel"],
            "status": t["status"],
            "priority": t["priority"],
            "assignee": t.get("assignee") or "",
            "customer_name": t["customer_name"],
            "customer_email": t.get("customer_email") or "",
            "order_number": t.get("order_number") or "",
            "subject": t["subject"],
            "intent": t["intent"],
            "sentiment": t["sentiment"],
            "language": t["language"],
            "tags": ";".join(t.get("tags") or []),
            "ai_deflected": t["ai_deflected"],
            "is_demo": t["is_demo"],
            "created_at": t["created_at"],
            "first_response_at": t.get("first_response_at") or "",
            "resolved_at": t.get("resolved_at") or "",
        }
        for t in tickets
    ]
    return _rows_to_csv_response(
        rows,
        "open-ai-helpdesk-tickets.csv",
        [
            "id",
            "channel",
            "status",
            "priority",
            "assignee",
            "customer_name",
            "customer_email",
            "order_number",
            "subject",
            "intent",
            "sentiment",
            "language",
            "tags",
            "ai_deflected",
            "is_demo",
            "created_at",
            "first_response_at",
            "resolved_at",
        ],
    )


@app.get("/api/exports/analytics.csv")
def export_analytics_csv(days: int = Query(default=30, ge=0, le=365)) -> StreamingResponse:
    db = get_db()
    report = db.compute_analytics(days=days if days > 0 else None)
    return _rows_to_csv_response(
        report["daily_series"],
        "open-ai-helpdesk-analytics.csv",
        ["date", "tickets", "resolved", "ai_deflected", "sla_breaches"],
    )


@app.get("/api/exports/moderation.csv")
def export_moderation_csv() -> StreamingResponse:
    db = get_db()
    comments = db.list_ad_comments(limit=500)
    rows = [
        {
            "id": c["id"],
            "platform": c["platform"],
            "campaign_name": c["campaign_name"],
            "ad_name": c["ad_name"],
            "author_handle": c["author_handle"],
            "body": c["body"],
            "intent": c["intent"],
            "sentiment": c["sentiment"],
            "status": c["status"],
            "matched_rule": c.get("matched_rule") or "",
            "reply_text": c.get("reply_text") or "",
            "created_at": c["created_at"],
        }
        for c in comments
    ]
    return _rows_to_csv_response(
        rows,
        "open-ai-helpdesk-moderation.csv",
        [
            "id",
            "platform",
            "campaign_name",
            "ad_name",
            "author_handle",
            "body",
            "intent",
            "sentiment",
            "status",
            "matched_rule",
            "reply_text",
            "created_at",
        ],
    )


# ── Settings & Demo Reset ───────────────────────────────────────────────


@app.get("/api/settings")
def get_settings() -> dict[str, Any]:
    return {
        "settings": get_masked_settings(),
        "integrations": get_integrations_status(),
        "is_demo_data": not has_any_live_keys(),
    }


@app.post("/api/settings")
def update_settings(req: SettingsUpdateRequest) -> dict[str, Any]:
    try:
        res = save_env_settings(req.values)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    return {
        "status": "ok",
        **res,
        "settings": get_masked_settings(),
        "integrations": get_integrations_status(),
        "is_demo_data": not has_any_live_keys(),
    }


@app.post("/api/demo/reset")
def reset_demo_data() -> dict[str, Any]:
    db = get_db()
    counts = seed_demo_database(db, reset=True)
    return {"status": "ok", "seeded": counts}


# ── SPA Static Serving ──────────────────────────────────────────────────

if (WEB_DIST / "assets").exists():
    app.mount("/assets", StaticFiles(directory=str(WEB_DIST / "assets")), name="assets")


@app.get("/{full_path:path}")
def serve_spa(full_path: str):
    if full_path == "api" or full_path.startswith("api/"):
        raise HTTPException(status_code=404, detail="API endpoint not found.")
    index_file = WEB_DIST / "index.html"
    if full_path:
        candidate = (WEB_DIST / full_path).resolve()
        if candidate.is_relative_to(WEB_DIST.resolve()) and candidate.is_file():
            return FileResponse(candidate)
    if index_file.is_file():
        return FileResponse(index_file)
    return PlainTextResponse(
        "Frontend not built yet. Run `cd web && npm install && npm run build` or `./start.sh`.",
        status_code=503,
    )
