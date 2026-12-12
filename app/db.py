"""Thread-safe DuckDB storage layer for Open AI Helpdesk."""

from __future__ import annotations

import json
import statistics
import threading
import uuid
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any

import duckdb

from app.config import get_db_path, get_sla_first_response_minutes, get_sla_resolution_minutes

VALID_CHANNELS = (
    "email",
    "live_chat",
    "whatsapp",
    "instagram_dm",
    "fb_ad_comment",
    "ig_ad_comment",
    "tiktok_ad_comment",
)
VALID_STATUSES = ("open", "pending", "resolved")
VALID_PRIORITIES = ("low", "normal", "high", "urgent")
VALID_INTENTS = (
    "wismo",
    "return",
    "exchange",
    "refund",
    "product_question",
    "complaint",
    "spam",
    "general",
)
VALID_SENTIMENTS = ("positive", "neutral", "negative", "urgent")

_CONN_LOCK = threading.RLock()
_CONN_CACHE: dict[str, duckdb.DuckDBPyConnection] = {}


def utc_now_iso() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat()


def _parse_iso(ts: str | None) -> datetime | None:
    if not ts:
        return None
    try:
        dt = datetime.fromisoformat(ts.replace("Z", "+00:00"))
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        return dt
    except ValueError:
        return None


def _json_load(raw: str | None, default: Any) -> Any:
    if not raw:
        return default
    try:
        return json.loads(raw)
    except (TypeError, json.JSONDecodeError):
        return default


def close_all_connections() -> None:
    """Close cached DuckDB connections (useful in tests and shutdown)."""
    with _CONN_LOCK:
        for conn in list(_CONN_CACHE.values()):
            try:
                conn.close()
            except Exception:
                pass
        _CONN_CACHE.clear()


class HelpdeskDB:
    """Thread-safe DuckDB data access object."""

    def __init__(self, db_path: Path | str | None = None) -> None:
        self.db_path = Path(db_path) if db_path is not None else get_db_path()
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._key = str(self.db_path.resolve())
        self._init_schema()

    def _conn(self) -> duckdb.DuckDBPyConnection:
        conn = _CONN_CACHE.get(self._key)
        if conn is None:
            conn = duckdb.connect(str(self.db_path))
            _CONN_CACHE[self._key] = conn
        return conn

    def _fetchall_dicts(self, sql: str, params: list[Any] | tuple[Any, ...] = ()) -> list[dict[str, Any]]:
        with _CONN_LOCK:
            cur = self._conn().execute(sql, params)
            cols = [desc[0] for desc in cur.description] if cur.description else []
            rows = cur.fetchall()
            return [dict(zip(cols, row)) for row in rows]

    def _fetchone_dict(self, sql: str, params: list[Any] | tuple[Any, ...] = ()) -> dict[str, Any] | None:
        rows = self._fetchall_dicts(sql, params)
        return rows[0] if rows else None

    def _execute(self, sql: str, params: list[Any] | tuple[Any, ...] = ()) -> None:
        with _CONN_LOCK:
            self._conn().execute(sql, params)

    def _init_schema(self) -> None:
        with _CONN_LOCK:
            conn = self._conn()
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS tickets (
                    id VARCHAR PRIMARY KEY,
                    external_id VARCHAR,
                    channel VARCHAR NOT NULL,
                    subject VARCHAR NOT NULL,
                    status VARCHAR NOT NULL DEFAULT 'open',
                    priority VARCHAR NOT NULL DEFAULT 'normal',
                    assignee VARCHAR,
                    customer_name VARCHAR NOT NULL,
                    customer_email VARCHAR,
                    customer_handle VARCHAR,
                    order_number VARCHAR,
                    tags_json VARCHAR NOT NULL DEFAULT '[]',
                    intent VARCHAR NOT NULL DEFAULT 'general',
                    sentiment VARCHAR NOT NULL DEFAULT 'neutral',
                    language VARCHAR NOT NULL DEFAULT 'en',
                    ai_draft VARCHAR,
                    ai_draft_translated VARCHAR,
                    ai_confidence DOUBLE NOT NULL DEFAULT 0.0,
                    ai_deflected BOOLEAN NOT NULL DEFAULT FALSE,
                    is_demo BOOLEAN NOT NULL DEFAULT FALSE,
                    created_at VARCHAR NOT NULL,
                    updated_at VARCHAR NOT NULL,
                    first_response_at VARCHAR,
                    resolved_at VARCHAR
                );

                CREATE TABLE IF NOT EXISTS messages (
                    id VARCHAR PRIMARY KEY,
                    ticket_id VARCHAR NOT NULL,
                    sender_type VARCHAR NOT NULL,
                    sender_name VARCHAR NOT NULL,
                    body VARCHAR NOT NULL,
                    translated_body VARCHAR,
                    language VARCHAR NOT NULL DEFAULT 'en',
                    is_internal BOOLEAN NOT NULL DEFAULT FALSE,
                    ai_generated BOOLEAN NOT NULL DEFAULT FALSE,
                    created_at VARCHAR NOT NULL
                );

                CREATE TABLE IF NOT EXISTS demo_orders (
                    id VARCHAR PRIMARY KEY,
                    order_number VARCHAR NOT NULL,
                    customer_email VARCHAR NOT NULL,
                    customer_name VARCHAR NOT NULL,
                    financial_status VARCHAR NOT NULL,
                    fulfillment_status VARCHAR NOT NULL,
                    total_price DOUBLE NOT NULL,
                    currency VARCHAR NOT NULL DEFAULT 'USD',
                    carrier VARCHAR,
                    tracking_number VARCHAR,
                    tracking_url VARCHAR,
                    shipping_address_json VARCHAR NOT NULL DEFAULT '{}',
                    line_items_json VARCHAR NOT NULL DEFAULT '[]',
                    created_at VARCHAR NOT NULL,
                    updated_at VARCHAR NOT NULL,
                    is_demo BOOLEAN NOT NULL DEFAULT TRUE
                );

                CREATE TABLE IF NOT EXISTS order_action_logs (
                    id VARCHAR PRIMARY KEY,
                    ticket_id VARCHAR,
                    order_id VARCHAR NOT NULL,
                    order_number VARCHAR NOT NULL,
                    action_type VARCHAR NOT NULL,
                    mode VARCHAR NOT NULL,
                    actor VARCHAR NOT NULL,
                    payload_json VARCHAR NOT NULL DEFAULT '{}',
                    result_status VARCHAR NOT NULL,
                    result_message VARCHAR NOT NULL,
                    created_at VARCHAR NOT NULL
                );

                CREATE TABLE IF NOT EXISTS macros (
                    id VARCHAR PRIMARY KEY,
                    name VARCHAR NOT NULL,
                    shortcut VARCHAR NOT NULL,
                    intent VARCHAR NOT NULL DEFAULT 'general',
                    body VARCHAR NOT NULL,
                    variables_json VARCHAR NOT NULL DEFAULT '[]',
                    created_at VARCHAR NOT NULL,
                    updated_at VARCHAR NOT NULL
                );

                CREATE TABLE IF NOT EXISTS ai_config (
                    id VARCHAR PRIMARY KEY,
                    brand_voice VARCHAR NOT NULL,
                    tone VARCHAR NOT NULL,
                    return_window_days INTEGER NOT NULL DEFAULT 30,
                    signature VARCHAR NOT NULL,
                    policy_notes VARCHAR NOT NULL,
                    auto_send_intents_json VARCHAR NOT NULL DEFAULT '[]',
                    auto_translate_enabled BOOLEAN NOT NULL DEFAULT TRUE,
                    updated_at VARCHAR NOT NULL
                );

                CREATE TABLE IF NOT EXISTS ad_comments (
                    id VARCHAR PRIMARY KEY,
                    external_comment_id VARCHAR,
                    platform VARCHAR NOT NULL,
                    ad_name VARCHAR NOT NULL,
                    campaign_name VARCHAR NOT NULL,
                    post_id VARCHAR NOT NULL,
                    author_name VARCHAR NOT NULL,
                    author_handle VARCHAR NOT NULL,
                    body VARCHAR NOT NULL,
                    intent VARCHAR NOT NULL DEFAULT 'general',
                    sentiment VARCHAR NOT NULL DEFAULT 'neutral',
                    status VARCHAR NOT NULL DEFAULT 'pending',
                    matched_rule VARCHAR,
                    reply_text VARCHAR,
                    ticket_id VARCHAR,
                    is_demo BOOLEAN NOT NULL DEFAULT FALSE,
                    created_at VARCHAR NOT NULL,
                    updated_at VARCHAR NOT NULL
                );

                CREATE TABLE IF NOT EXISTS moderation_rules (
                    id VARCHAR PRIMARY KEY,
                    name VARCHAR NOT NULL,
                    rule_type VARCHAR NOT NULL,
                    pattern VARCHAR NOT NULL,
                    action VARCHAR NOT NULL,
                    reply_template VARCHAR,
                    enabled BOOLEAN NOT NULL DEFAULT TRUE,
                    hits_count INTEGER NOT NULL DEFAULT 0,
                    created_at VARCHAR NOT NULL,
                    updated_at VARCHAR NOT NULL
                );

                CREATE TABLE IF NOT EXISTS moderation_audit_logs (
                    id VARCHAR PRIMARY KEY,
                    comment_id VARCHAR NOT NULL,
                    action VARCHAR NOT NULL,
                    actor VARCHAR NOT NULL,
                    mode VARCHAR NOT NULL,
                    rule_name VARCHAR,
                    detail VARCHAR NOT NULL,
                    created_at VARCHAR NOT NULL
                );
                """
            )

    def clear_all(self) -> None:
        with _CONN_LOCK:
            conn = self._conn()
            for table in (
                "messages",
                "tickets",
                "demo_orders",
                "order_action_logs",
                "macros",
                "ai_config",
                "ad_comments",
                "moderation_rules",
                "moderation_audit_logs",
            ):
                conn.execute(f"DELETE FROM {table}")

    def count_tickets(self) -> int:
        row = self._fetchone_dict("SELECT COUNT(*) AS cnt FROM tickets")
        return int(row["cnt"]) if row else 0

    def has_demo_data(self) -> bool:
        row = self._fetchone_dict("SELECT COUNT(*) AS cnt FROM tickets WHERE is_demo = TRUE")
        return bool(row and int(row["cnt"]) > 0)

    # ── Tickets & Messages ──────────────────────────────────────────────

    def _hydrate_ticket(self, row: dict[str, Any], include_messages: bool = False) -> dict[str, Any]:
        ticket = dict(row)
        ticket["tags"] = _json_load(ticket.pop("tags_json", "[]"), [])
        if include_messages:
            ticket["messages"] = self.list_messages(ticket["id"])
        else:
            count_row = self._fetchone_dict(
                "SELECT COUNT(*) AS cnt, MAX(body) AS last_preview FROM messages WHERE ticket_id = ?",
                [ticket["id"]],
            )
            last_msg = self._fetchone_dict(
                "SELECT body, sender_type, created_at FROM messages WHERE ticket_id = ? ORDER BY created_at DESC LIMIT 1",
                [ticket["id"]],
            )
            ticket["message_count"] = int(count_row["cnt"]) if count_row else 0
            ticket["last_message_preview"] = (last_msg["body"][:160] if last_msg else "")
            ticket["last_sender_type"] = last_msg["sender_type"] if last_msg else "customer"
        return ticket

    def list_tickets(
        self,
        *,
        channel: str | None = None,
        status: str | None = None,
        assignee: str | None = None,
        priority: str | None = None,
        intent: str | None = None,
        tag: str | None = None,
        q: str | None = None,
        limit: int = 100,
    ) -> list[dict[str, Any]]:
        clauses: list[str] = []
        params: list[Any] = []
        if channel:
            clauses.append("channel = ?")
            params.append(channel)
        if status:
            clauses.append("status = ?")
            params.append(status)
        if assignee:
            if assignee == "__unassigned__":
                clauses.append("(assignee IS NULL OR assignee = '')")
            else:
                clauses.append("assignee = ?")
                params.append(assignee)
        if priority:
            clauses.append("priority = ?")
            params.append(priority)
        if intent:
            clauses.append("intent = ?")
            params.append(intent)
        if tag:
            clauses.append("LOWER(tags_json) LIKE ?")
            params.append(f'%"{tag.lower()}"%')
        if q:
            like = f"%{q.strip().lower()}%"
            clauses.append(
                "(LOWER(subject) LIKE ? OR LOWER(customer_name) LIKE ? "
                "OR LOWER(COALESCE(customer_email, '')) LIKE ? "
                "OR LOWER(COALESCE(order_number, '')) LIKE ? "
                "OR LOWER(COALESCE(customer_handle, '')) LIKE ? "
                "OR EXISTS (SELECT 1 FROM messages m WHERE m.ticket_id = tickets.id AND LOWER(m.body) LIKE ?))"
            )
            params.extend([like, like, like, like, like, like])

        where = f"WHERE {' AND '.join(clauses)}" if clauses else ""
        sql = f"SELECT * FROM tickets {where} ORDER BY updated_at DESC LIMIT ?"
        params.append(max(1, min(limit, 500)))
        rows = self._fetchall_dicts(sql, params)
        return [self._hydrate_ticket(r, include_messages=False) for r in rows]

    def get_ticket(self, ticket_id: str) -> dict[str, Any] | None:
        row = self._fetchone_dict("SELECT * FROM tickets WHERE id = ?", [ticket_id])
        if not row:
            return None
        return self._hydrate_ticket(row, include_messages=True)

    def create_ticket(self, data: dict[str, Any]) -> dict[str, Any]:
        now = data.get("created_at") or utc_now_iso()
        updated = data.get("updated_at") or now
        tid = data.get("id") or f"tkt_{uuid.uuid4().hex[:10]}"
        tags = data.get("tags") or []
        self._execute(
            """
            INSERT INTO tickets (
                id, external_id, channel, subject, status, priority, assignee,
                customer_name, customer_email, customer_handle, order_number,
                tags_json, intent, sentiment, language, ai_draft, ai_draft_translated,
                ai_confidence, ai_deflected, is_demo, created_at, updated_at,
                first_response_at, resolved_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            [
                tid,
                data.get("external_id"),
                data["channel"],
                data["subject"],
                data.get("status", "open"),
                data.get("priority", "normal"),
                data.get("assignee"),
                data["customer_name"],
                data.get("customer_email"),
                data.get("customer_handle"),
                data.get("order_number"),
                json.dumps(tags),
                data.get("intent", "general"),
                data.get("sentiment", "neutral"),
                data.get("language", "en"),
                data.get("ai_draft"),
                data.get("ai_draft_translated"),
                float(data.get("ai_confidence", 0.0)),
                bool(data.get("ai_deflected", False)),
                bool(data.get("is_demo", False)),
                now,
                updated,
                data.get("first_response_at"),
                data.get("resolved_at"),
            ],
        )
        return self.get_ticket(tid)  # type: ignore[return-value]

    def update_ticket(self, ticket_id: str, updates: dict[str, Any]) -> dict[str, Any] | None:
        existing = self.get_ticket(ticket_id)
        if not existing:
            return None

        allowed_fields = {
            "subject",
            "status",
            "priority",
            "assignee",
            "order_number",
            "intent",
            "sentiment",
            "language",
            "ai_draft",
            "ai_draft_translated",
            "ai_confidence",
            "ai_deflected",
            "first_response_at",
            "resolved_at",
        }
        set_parts: list[str] = []
        params: list[Any] = []
        now = utc_now_iso()

        for key, val in updates.items():
            if key == "tags" and isinstance(val, list):
                set_parts.append("tags_json = ?")
                params.append(json.dumps([str(t).strip() for t in val if str(t).strip()]))
            elif key in allowed_fields:
                set_parts.append(f"{key} = ?")
                params.append(val)

        if updates.get("status") == "resolved" and not existing.get("resolved_at") and "resolved_at" not in updates:
            set_parts.append("resolved_at = ?")
            params.append(now)
        elif updates.get("status") in ("open", "pending") and "resolved_at" not in updates:
            set_parts.append("resolved_at = ?")
            params.append(None)

        if not set_parts:
            return existing

        set_parts.append("updated_at = ?")
        params.append(now)
        params.append(ticket_id)
        self._execute(f"UPDATE tickets SET {', '.join(set_parts)} WHERE id = ?", params)
        return self.get_ticket(ticket_id)

    def delete_ticket(self, ticket_id: str) -> bool:
        existing = self.get_ticket(ticket_id)
        if not existing:
            return False
        with _CONN_LOCK:
            conn = self._conn()
            conn.execute("DELETE FROM messages WHERE ticket_id = ?", [ticket_id])
            conn.execute("DELETE FROM tickets WHERE id = ?", [ticket_id])
        return True

    def list_messages(self, ticket_id: str) -> list[dict[str, Any]]:
        return self._fetchall_dicts(
            "SELECT * FROM messages WHERE ticket_id = ? ORDER BY created_at ASC",
            [ticket_id],
        )

    def add_message(
        self,
        ticket_id: str,
        *,
        sender_type: str,
        sender_name: str,
        body: str,
        translated_body: str | None = None,
        language: str = "en",
        is_internal: bool = False,
        ai_generated: bool = False,
        created_at: str | None = None,
    ) -> dict[str, Any]:
        mid = f"msg_{uuid.uuid4().hex[:10]}"
        ts = created_at or utc_now_iso()
        self._execute(
            """
            INSERT INTO messages (
                id, ticket_id, sender_type, sender_name, body,
                translated_body, language, is_internal, ai_generated, created_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            [
                mid,
                ticket_id,
                sender_type,
                sender_name,
                body,
                translated_body,
                language,
                bool(is_internal),
                bool(ai_generated),
                ts,
            ],
        )
        # Update ticket timestamps & first_response_at when an agent/AI sends an external reply
        ticket = self._fetchone_dict("SELECT first_response_at FROM tickets WHERE id = ?", [ticket_id])
        if ticket is not None:
            if sender_type in ("agent", "ai") and not is_internal and not ticket.get("first_response_at"):
                self._execute(
                    "UPDATE tickets SET first_response_at = ?, updated_at = ? WHERE id = ?",
                    [ts, ts, ticket_id],
                )
            else:
                self._execute("UPDATE tickets SET updated_at = ? WHERE id = ?", [ts, ticket_id])

        return self._fetchone_dict("SELECT * FROM messages WHERE id = ?", [mid])  # type: ignore[return-value]

    # ── Demo Shopify Orders & Order Action Audit Logs ───────────────────

    def _hydrate_order(self, row: dict[str, Any]) -> dict[str, Any]:
        order = dict(row)
        order["shipping_address"] = _json_load(order.pop("shipping_address_json", "{}"), {})
        order["line_items"] = _json_load(order.pop("line_items_json", "[]"), [])
        return order

    def upsert_demo_order(self, data: dict[str, Any]) -> dict[str, Any]:
        now = data.get("created_at") or utc_now_iso()
        updated = data.get("updated_at") or now
        oid = data.get("id") or f"ord_{uuid.uuid4().hex[:10]}"
        existing = self._fetchone_dict("SELECT id FROM demo_orders WHERE id = ?", [oid])
        if existing:
            self._execute(
                """
                UPDATE demo_orders SET
                    financial_status = ?, fulfillment_status = ?, total_price = ?,
                    carrier = ?, tracking_number = ?, tracking_url = ?,
                    shipping_address_json = ?, line_items_json = ?, updated_at = ?
                WHERE id = ?
                """,
                [
                    data["financial_status"],
                    data["fulfillment_status"],
                    float(data["total_price"]),
                    data.get("carrier"),
                    data.get("tracking_number"),
                    data.get("tracking_url"),
                    json.dumps(data.get("shipping_address") or {}),
                    json.dumps(data.get("line_items") or []),
                    updated,
                    oid,
                ],
            )
        else:
            self._execute(
                """
                INSERT INTO demo_orders (
                    id, order_number, customer_email, customer_name,
                    financial_status, fulfillment_status, total_price, currency,
                    carrier, tracking_number, tracking_url,
                    shipping_address_json, line_items_json, created_at, updated_at, is_demo
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                [
                    oid,
                    data["order_number"],
                    data["customer_email"],
                    data["customer_name"],
                    data["financial_status"],
                    data["fulfillment_status"],
                    float(data["total_price"]),
                    data.get("currency", "USD"),
                    data.get("carrier"),
                    data.get("tracking_number"),
                    data.get("tracking_url"),
                    json.dumps(data.get("shipping_address") or {}),
                    json.dumps(data.get("line_items") or []),
                    now,
                    updated,
                    bool(data.get("is_demo", True)),
                ],
            )
        row = self._fetchone_dict("SELECT * FROM demo_orders WHERE id = ?", [oid])
        return self._hydrate_order(row)  # type: ignore[arg-type]

    def get_demo_order(self, order_id: str) -> dict[str, Any] | None:
        row = self._fetchone_dict(
            "SELECT * FROM demo_orders WHERE id = ? OR order_number = ?",
            [order_id, order_id],
        )
        return self._hydrate_order(row) if row else None

    def find_demo_orders(
        self,
        *,
        customer_email: str | None = None,
        order_number: str | None = None,
    ) -> list[dict[str, Any]]:
        rows: list[dict[str, Any]] = []
        if customer_email:
            rows = self._fetchall_dicts(
                "SELECT * FROM demo_orders WHERE LOWER(customer_email) = LOWER(?) ORDER BY created_at DESC",
                [customer_email],
            )
        if not rows and order_number:
            rows = self._fetchall_dicts(
                "SELECT * FROM demo_orders WHERE LOWER(order_number) = LOWER(?) ORDER BY created_at DESC",
                [order_number],
            )
        return [self._hydrate_order(r) for r in rows]

    def log_order_action(
        self,
        *,
        ticket_id: str | None,
        order_id: str,
        order_number: str,
        action_type: str,
        mode: str,
        actor: str,
        payload: dict[str, Any],
        result_status: str,
        result_message: str,
    ) -> dict[str, Any]:
        lid = f"oal_{uuid.uuid4().hex[:10]}"
        ts = utc_now_iso()
        self._execute(
            """
            INSERT INTO order_action_logs (
                id, ticket_id, order_id, order_number, action_type, mode,
                actor, payload_json, result_status, result_message, created_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            [
                lid,
                ticket_id,
                order_id,
                order_number,
                action_type,
                mode,
                actor,
                json.dumps(payload),
                result_status,
                result_message,
                ts,
            ],
        )
        row = self._fetchone_dict("SELECT * FROM order_action_logs WHERE id = ?", [lid])
        assert row is not None
        row["payload"] = _json_load(row.pop("payload_json", "{}"), {})
        return row

    def list_order_action_logs(
        self,
        *,
        ticket_id: str | None = None,
        order_id: str | None = None,
        limit: int = 50,
    ) -> list[dict[str, Any]]:
        clauses: list[str] = []
        params: list[Any] = []
        if ticket_id:
            clauses.append("ticket_id = ?")
            params.append(ticket_id)
        if order_id:
            clauses.append("order_id = ?")
            params.append(order_id)
        where = f"WHERE {' AND '.join(clauses)}" if clauses else ""
        params.append(max(1, min(limit, 200)))
        rows = self._fetchall_dicts(
            f"SELECT * FROM order_action_logs {where} ORDER BY created_at DESC LIMIT ?",
            params,
        )
        for r in rows:
            r["payload"] = _json_load(r.pop("payload_json", "{}"), {})
        return rows

    # ── Macros & AI Config ──────────────────────────────────────────────

    def list_macros(self) -> list[dict[str, Any]]:
        rows = self._fetchall_dicts("SELECT * FROM macros ORDER BY name ASC")
        for r in rows:
            r["variables"] = _json_load(r.pop("variables_json", "[]"), [])
        return rows

    def get_macro(self, macro_id: str) -> dict[str, Any] | None:
        row = self._fetchone_dict("SELECT * FROM macros WHERE id = ?", [macro_id])
        if not row:
            return None
        row["variables"] = _json_load(row.pop("variables_json", "[]"), [])
        return row

    def create_macro(self, data: dict[str, Any]) -> dict[str, Any]:
        mid = data.get("id") or f"mac_{uuid.uuid4().hex[:10]}"
        now = utc_now_iso()
        variables = data.get("variables") or []
        self._execute(
            """
            INSERT INTO macros (id, name, shortcut, intent, body, variables_json, created_at, updated_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """,
            [
                mid,
                data["name"],
                data["shortcut"],
                data.get("intent", "general"),
                data["body"],
                json.dumps(variables),
                now,
                now,
            ],
        )
        return self.get_macro(mid)  # type: ignore[return-value]

    def update_macro(self, macro_id: str, updates: dict[str, Any]) -> dict[str, Any] | None:
        existing = self.get_macro(macro_id)
        if not existing:
            return None
        now = utc_now_iso()
        name = updates.get("name", existing["name"])
        shortcut = updates.get("shortcut", existing["shortcut"])
        intent = updates.get("intent", existing["intent"])
        body = updates.get("body", existing["body"])
        variables = updates.get("variables", existing["variables"])
        self._execute(
            """
            UPDATE macros SET name = ?, shortcut = ?, intent = ?, body = ?, variables_json = ?, updated_at = ?
            WHERE id = ?
            """,
            [name, shortcut, intent, body, json.dumps(variables), now, macro_id],
        )
        return self.get_macro(macro_id)

    def delete_macro(self, macro_id: str) -> bool:
        if not self.get_macro(macro_id):
            return False
        self._execute("DELETE FROM macros WHERE id = ?", [macro_id])
        return True

    def get_ai_config(self) -> dict[str, Any]:
        row = self._fetchone_dict("SELECT * FROM ai_config WHERE id = 'default'")
        if not row:
            return self.save_ai_config(
                {
                    "brand_voice": "Warm, direct, and helpful DTC concierge. Keep answers concise, lead with tracking or resolution details, and avoid corporate filler.",
                    "tone": "friendly_concise",
                    "return_window_days": 30,
                    "signature": "— Support Team",
                    "policy_notes": "Free 30-day returns and exchanges on unopened or gently tested items. Orders ship within 24 business hours from Austin, TX.",
                    "auto_send_intents": ["wismo"],
                    "auto_translate_enabled": True,
                }
            )
        row["auto_send_intents"] = _json_load(row.pop("auto_send_intents_json", "[]"), [])
        return row

    def save_ai_config(self, data: dict[str, Any]) -> dict[str, Any]:
        existing = self._fetchone_dict("SELECT * FROM ai_config WHERE id = 'default'")
        now = utc_now_iso()
        if existing:
            auto_intents = data.get(
                "auto_send_intents",
                _json_load(existing.get("auto_send_intents_json"), []),
            )
            self._execute(
                """
                UPDATE ai_config SET
                    brand_voice = ?, tone = ?, return_window_days = ?,
                    signature = ?, policy_notes = ?, auto_send_intents_json = ?,
                    auto_translate_enabled = ?, updated_at = ?
                WHERE id = 'default'
                """,
                [
                    data.get("brand_voice", existing["brand_voice"]),
                    data.get("tone", existing["tone"]),
                    int(data.get("return_window_days", existing["return_window_days"])),
                    data.get("signature", existing["signature"]),
                    data.get("policy_notes", existing["policy_notes"]),
                    json.dumps(auto_intents),
                    bool(data.get("auto_translate_enabled", existing["auto_translate_enabled"])),
                    now,
                ],
            )
        else:
            self._execute(
                """
                INSERT INTO ai_config (
                    id, brand_voice, tone, return_window_days, signature,
                    policy_notes, auto_send_intents_json, auto_translate_enabled, updated_at
                ) VALUES ('default', ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                [
                    data["brand_voice"],
                    data["tone"],
                    int(data.get("return_window_days", 30)),
                    data["signature"],
                    data["policy_notes"],
                    json.dumps(data.get("auto_send_intents", [])),
                    bool(data.get("auto_translate_enabled", True)),
                    now,
                ],
            )
        return self.get_ai_config()

    # ── Ad-Comment Moderation Queue, Rules, & Audit Logs ────────────────

    def list_ad_comments(
        self,
        *,
        platform: str | None = None,
        status: str | None = None,
        q: str | None = None,
        limit: int = 150,
    ) -> list[dict[str, Any]]:
        clauses: list[str] = []
        params: list[Any] = []
        if platform:
            clauses.append("platform = ?")
            params.append(platform)
        if status:
            clauses.append("status = ?")
            params.append(status)
        if q:
            like = f"%{q.strip().lower()}%"
            clauses.append(
                "(LOWER(body) LIKE ? OR LOWER(ad_name) LIKE ? OR LOWER(author_handle) LIKE ? OR LOWER(campaign_name) LIKE ?)"
            )
            params.extend([like, like, like, like])
        where = f"WHERE {' AND '.join(clauses)}" if clauses else ""
        params.append(max(1, min(limit, 500)))
        return self._fetchall_dicts(
            f"SELECT * FROM ad_comments {where} ORDER BY created_at DESC LIMIT ?",
            params,
        )

    def get_ad_comment(self, comment_id: str) -> dict[str, Any] | None:
        return self._fetchone_dict("SELECT * FROM ad_comments WHERE id = ?", [comment_id])

    def create_ad_comment(self, data: dict[str, Any]) -> dict[str, Any]:
        cid = data.get("id") or f"cmt_{uuid.uuid4().hex[:10]}"
        now = data.get("created_at") or utc_now_iso()
        updated = data.get("updated_at") or now
        self._execute(
            """
            INSERT INTO ad_comments (
                id, external_comment_id, platform, ad_name, campaign_name, post_id,
                author_name, author_handle, body, intent, sentiment, status,
                matched_rule, reply_text, ticket_id, is_demo, created_at, updated_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            [
                cid,
                data.get("external_comment_id"),
                data["platform"],
                data.get("ad_name", "Active Ad Creative"),
                data.get("campaign_name", "Prospecting"),
                data.get("post_id", "post_001"),
                data.get("author_name", "Shopper"),
                data.get("author_handle", "@shopper"),
                data["body"],
                data.get("intent", "general"),
                data.get("sentiment", "neutral"),
                data.get("status", "pending"),
                data.get("matched_rule"),
                data.get("reply_text"),
                data.get("ticket_id"),
                bool(data.get("is_demo", False)),
                now,
                updated,
            ],
        )
        return self.get_ad_comment(cid)  # type: ignore[return-value]

    def update_ad_comment(self, comment_id: str, updates: dict[str, Any]) -> dict[str, Any] | None:
        existing = self.get_ad_comment(comment_id)
        if not existing:
            return None
        allowed = {"status", "matched_rule", "reply_text", "intent", "sentiment"}
        parts: list[str] = []
        params: list[Any] = []
        for k, v in updates.items():
            if k in allowed:
                parts.append(f"{k} = ?")
                params.append(v)
        if not parts:
            return existing
        parts.append("updated_at = ?")
        params.append(utc_now_iso())
        params.append(comment_id)
        self._execute(f"UPDATE ad_comments SET {', '.join(parts)} WHERE id = ?", params)
        return self.get_ad_comment(comment_id)

    def list_moderation_rules(self) -> list[dict[str, Any]]:
        return self._fetchall_dicts("SELECT * FROM moderation_rules ORDER BY created_at ASC")

    def get_moderation_rule(self, rule_id: str) -> dict[str, Any] | None:
        return self._fetchone_dict("SELECT * FROM moderation_rules WHERE id = ?", [rule_id])

    def create_moderation_rule(self, data: dict[str, Any]) -> dict[str, Any]:
        rid = data.get("id") or f"rul_{uuid.uuid4().hex[:10]}"
        now = utc_now_iso()
        self._execute(
            """
            INSERT INTO moderation_rules (
                id, name, rule_type, pattern, action, reply_template, enabled, hits_count, created_at, updated_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            [
                rid,
                data["name"],
                data["rule_type"],
                data["pattern"],
                data["action"],
                data.get("reply_template"),
                bool(data.get("enabled", True)),
                int(data.get("hits_count", 0)),
                now,
                now,
            ],
        )
        return self.get_moderation_rule(rid)  # type: ignore[return-value]

    def update_moderation_rule(self, rule_id: str, updates: dict[str, Any]) -> dict[str, Any] | None:
        existing = self.get_moderation_rule(rule_id)
        if not existing:
            return None
        now = utc_now_iso()
        self._execute(
            """
            UPDATE moderation_rules SET
                name = ?, rule_type = ?, pattern = ?, action = ?,
                reply_template = ?, enabled = ?, updated_at = ?
            WHERE id = ?
            """,
            [
                updates.get("name", existing["name"]),
                updates.get("rule_type", existing["rule_type"]),
                updates.get("pattern", existing["pattern"]),
                updates.get("action", existing["action"]),
                updates.get("reply_template", existing["reply_template"]),
                bool(updates.get("enabled", existing["enabled"])),
                now,
                rule_id,
            ],
        )
        return self.get_moderation_rule(rule_id)

    def increment_rule_hits(self, rule_id: str) -> None:
        self._execute(
            "UPDATE moderation_rules SET hits_count = hits_count + 1, updated_at = ? WHERE id = ?",
            [utc_now_iso(), rule_id],
        )

    def delete_moderation_rule(self, rule_id: str) -> bool:
        if not self.get_moderation_rule(rule_id):
            return False
        self._execute("DELETE FROM moderation_rules WHERE id = ?", [rule_id])
        return True

    def log_moderation_action(
        self,
        *,
        comment_id: str,
        action: str,
        actor: str,
        mode: str,
        rule_name: str | None,
        detail: str,
    ) -> dict[str, Any]:
        lid = f"mal_{uuid.uuid4().hex[:10]}"
        ts = utc_now_iso()
        self._execute(
            """
            INSERT INTO moderation_audit_logs (
                id, comment_id, action, actor, mode, rule_name, detail, created_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """,
            [lid, comment_id, action, actor, mode, rule_name, detail, ts],
        )
        return self._fetchone_dict("SELECT * FROM moderation_audit_logs WHERE id = ?", [lid])  # type: ignore[return-value]

    def list_moderation_audit_logs(self, limit: int = 100) -> list[dict[str, Any]]:
        return self._fetchall_dicts(
            "SELECT * FROM moderation_audit_logs ORDER BY created_at DESC LIMIT ?",
            [max(1, min(limit, 300))],
        )

    # ── SLA & Deflection Analytics ──────────────────────────────────────

    def compute_analytics(self, days: int | None = 30) -> dict[str, Any]:
        tickets = self._fetchall_dicts("SELECT * FROM tickets ORDER BY created_at ASC")
        comments = self._fetchall_dicts("SELECT * FROM ad_comments ORDER BY created_at ASC")

        if days is not None and days > 0:
            cutoff = datetime.now(timezone.utc) - timedelta(days=days)
            tickets = [t for t in tickets if (_parse_iso(t["created_at"]) or cutoff) >= cutoff]
            comments = [c for c in comments if (_parse_iso(c["created_at"]) or cutoff) >= cutoff]

        sla_frt_target = get_sla_first_response_minutes()
        sla_res_target = get_sla_resolution_minutes()

        frt_minutes: list[float] = []
        res_minutes: list[float] = []
        breached = 0
        evaluated_sla = 0
        deflected_count = 0

        by_channel: dict[str, int] = {}
        by_intent: dict[str, int] = {}
        by_status: dict[str, int] = {"open": 0, "pending": 0, "resolved": 0}
        by_priority_frt: dict[str, list[float]] = {p: [] for p in VALID_PRIORITIES}
        daily_map: dict[str, dict[str, Any]] = {}

        for t in tickets:
            ch = t["channel"]
            intent = t["intent"]
            st = t["status"]
            prio = t["priority"]
            by_channel[ch] = by_channel.get(ch, 0) + 1
            by_intent[intent] = by_intent.get(intent, 0) + 1
            by_status[st] = by_status.get(st, 0) + 1

            created = _parse_iso(t["created_at"])
            first_resp = _parse_iso(t["first_response_at"])
            resolved = _parse_iso(t["resolved_at"])

            day_key = (created.date().isoformat() if created else t["created_at"][:10])
            bucket = daily_map.setdefault(
                day_key,
                {"date": day_key, "tickets": 0, "resolved": 0, "ai_deflected": 0, "sla_breaches": 0},
            )
            bucket["tickets"] += 1
            if st == "resolved":
                bucket["resolved"] += 1
            if t.get("ai_deflected"):
                deflected_count += 1
                bucket["ai_deflected"] += 1

            is_breach = False
            if created and first_resp:
                diff = max(0.0, (first_resp - created).total_seconds() / 60.0)
                frt_minutes.append(diff)
                by_priority_frt.setdefault(prio, []).append(diff)
                evaluated_sla += 1
                if diff > sla_frt_target:
                    is_breach = True
            elif created and st != "resolved":
                # Open ticket waiting past SLA target
                elapsed = max(0.0, (datetime.now(timezone.utc) - created).total_seconds() / 60.0)
                evaluated_sla += 1
                if elapsed > sla_frt_target:
                    is_breach = True

            if created and resolved:
                res_diff = max(0.0, (resolved - created).total_seconds() / 60.0)
                res_minutes.append(res_diff)
                if res_diff > sla_res_target:
                    is_breach = True

            if is_breach:
                breached += 1
                bucket["sla_breaches"] += 1

        total_tickets = len(tickets)
        avg_frt = round(sum(frt_minutes) / len(frt_minutes), 1) if frt_minutes else 0.0
        median_frt = round(statistics.median(frt_minutes), 1) if frt_minutes else 0.0
        avg_res = round(sum(res_minutes) / len(res_minutes), 1) if res_minutes else 0.0
        sla_breach_rate = round((breached / evaluated_sla) * 100.0, 1) if evaluated_sla else 0.0
        ai_deflection_rate = round((deflected_count / total_tickets) * 100.0, 1) if total_tickets else 0.0

        priority_targets = {
            "urgent": max(10, round(sla_frt_target * 0.25)),
            "high": max(15, round(sla_frt_target * 0.5)),
            "normal": sla_frt_target,
            "low": round(sla_frt_target * 2.0),
        }
        sla_by_priority = [
            {
                "priority": p,
                "avg_first_response_min": round(sum(vals) / len(vals), 1) if vals else 0.0,
                "target_min": priority_targets[p],
                "count": len(vals),
            }
            for p, vals in by_priority_frt.items()
        ]

        hidden_comments = sum(1 for c in comments if c["status"] == "hidden")
        replied_comments = sum(1 for c in comments if c["status"] == "replied")
        pending_comments = sum(1 for c in comments if c["status"] == "pending")

        return {
            "window_days": days,
            "kpis": {
                "total_tickets": total_tickets,
                "open_tickets": by_status.get("open", 0),
                "pending_tickets": by_status.get("pending", 0),
                "resolved_tickets": by_status.get("resolved", 0),
                "avg_first_response_min": avg_frt,
                "median_first_response_min": median_frt,
                "avg_resolution_min": avg_res,
                "sla_frt_target_min": sla_frt_target,
                "sla_resolution_target_min": sla_res_target,
                "sla_breach_rate_pct": sla_breach_rate,
                "sla_breaches": breached,
                "ai_deflection_rate_pct": ai_deflection_rate,
                "ai_deflected_count": deflected_count,
                "ad_comments_total": len(comments),
                "ad_comments_hidden": hidden_comments,
                "ad_comments_replied": replied_comments,
                "ad_comments_pending": pending_comments,
            },
            "volume_by_channel": [
                {"channel": ch, "count": cnt}
                for ch, cnt in sorted(by_channel.items(), key=lambda x: (-x[1], x[0]))
            ],
            "volume_by_intent": [
                {"intent": intent, "count": cnt}
                for intent, cnt in sorted(by_intent.items(), key=lambda x: (-x[1], x[0]))
            ],
            "sla_by_priority": sla_by_priority,
            "daily_series": [daily_map[k] for k in sorted(daily_map.keys())],
        }
