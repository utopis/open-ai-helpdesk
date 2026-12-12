"""End-to-end API route tests covering CRUD, webhooks, Shopify actions, moderation, exports, and 4xx validation."""

from __future__ import annotations

from fastapi.testclient import TestClient


def test_health_and_widget(client: TestClient):
    res = client.get("/api/health")
    assert res.status_code == 200
    data = res.json()
    assert data["status"] == "ok"
    assert data["app"] == "Open AI Helpdesk"
    assert data["is_demo_data"] is True
    assert data["ticket_count"] >= 10

    widget = client.get("/widget.js")
    assert widget.status_code == 200
    assert "javascript" in widget.headers["content-type"]
    assert "/api/webhooks/live-chat" in widget.text


def test_tickets_crud_filters_and_messages(client: TestClient):
    # List & filter
    r = client.get("/api/tickets?channel=email&status=open")
    assert r.status_code == 200
    assert r.json()["total"] >= 1

    # Invalid filter returns 400 (never 500)
    bad = client.get("/api/tickets?channel=carrier_pigeon")
    assert bad.status_code == 400

    # Create
    create_res = client.post(
        "/api/tickets",
        json={
            "channel": "email",
            "subject": "Return request for order #1042",
            "body": "Hi, I need a return label for my serum.",
            "customer_name": "Maya Patel",
            "customer_email": "maya.patel@example.com",
            "order_number": "#1042",
            "priority": "high",
            "tags": ["vip"],
        },
    )
    assert create_res.status_code == 201
    ticket = create_res.json()["ticket"]
    tid = ticket["id"]
    assert ticket["intent"] == "return"
    assert ticket["ai_draft"]

    # Get detail with Shopify sidebar
    detail = client.get(f"/api/tickets/{tid}")
    assert detail.status_code == 200
    assert detail.json()["shopify"]["is_demo"] is True
    assert len(detail.json()["shopify"]["orders"]) >= 1

    # Patch ticket
    patch = client.patch(
        f"/api/tickets/{tid}",
        json={"status": "pending", "assignee": "Sofia R.", "tags": ["vip", "rma"]},
    )
    assert patch.status_code == 200
    assert patch.json()["ticket"]["assignee"] == "Sofia R."
    assert "rma" in patch.json()["ticket"]["tags"]

    # Post agent reply & internal note
    msg_res = client.post(
        f"/api/tickets/{tid}/messages",
        json={
            "sender_type": "agent",
            "sender_name": "Sofia R.",
            "body": "Checking warehouse stock.",
            "is_internal": True,
        },
    )
    assert msg_res.status_code == 201
    assert any(m["is_internal"] for m in msg_res.json()["ticket"]["messages"])

    # Regenerate & approve AI draft
    regen = client.post(f"/api/tickets/{tid}/ai-draft")
    assert regen.status_code == 200
    assert regen.json()["ticket"]["ai_draft"]

    approve = client.post(
        f"/api/tickets/{tid}/approve-draft",
        json={"sender_name": "Sofia R.", "mark_resolved": True},
    )
    assert approve.status_code == 200
    assert approve.json()["ticket"]["status"] == "resolved"
    assert approve.json()["ticket"]["ai_deflected"] is True

    # Delete
    deleted = client.delete(f"/api/tickets/{tid}")
    assert deleted.status_code == 200
    assert client.get(f"/api/tickets/{tid}").status_code == 404
    assert client.delete(f"/api/tickets/{tid}").status_code == 404


def test_tickets_bad_input_returns_4xx(client: TestClient):
    r1 = client.post("/api/tickets", json={"channel": "invalid", "subject": "x", "body": "y", "customer_name": "z"})
    assert 400 <= r1.status_code < 500

    r2 = client.post("/api/tickets", json={"channel": "email", "subject": "   ", "body": "y", "customer_name": "z"})
    assert 400 <= r2.status_code < 500

    r3 = client.post("/api/tickets/tkt_missing/messages", json={"body": "hi"})
    assert r3.status_code == 404


def test_shopify_order_actions_require_confirm_and_log(client: TestClient):
    # Without confirmed=true -> 400
    unconfirmed = client.post(
        "/api/shopify/orders/ord_demo_1051/action",
        json={"action_type": "edit_address", "confirmed": False, "address1": "100 Main St", "city": "Austin"},
    )
    assert unconfirmed.status_code == 400

    # Edit address confirmed
    edit_res = client.post(
        "/api/shopify/orders/ord_demo_1051/action",
        json={
            "action_type": "edit_address",
            "ticket_id": "tkt_demo_003",
            "confirmed": True,
            "address1": "219 Mercer Street, Suite 9",
            "city": "New York",
            "province": "NY",
            "zip": "10012",
            "country": "US",
        },
    )
    assert edit_res.status_code == 200
    assert edit_res.json()["order"]["shipping_address"]["address1"] == "219 Mercer Street, Suite 9"

    # Partial refund confirmed
    refund_res = client.post(
        "/api/shopify/orders/ord_demo_1042/action",
        json={
            "action_type": "refund",
            "ticket_id": "tkt_demo_001",
            "confirmed": True,
            "amount": 20.0,
            "reason": "Shipping delay goodwill credit",
        },
    )
    assert refund_res.status_code == 200
    assert refund_res.json()["order"]["financial_status"] == "partially_refunded"

    # Over-refund returns 400
    bad_refund = client.post(
        "/api/shopify/orders/ord_demo_1042/action",
        json={"action_type": "refund", "confirmed": True, "amount": 99999.0},
    )
    assert bad_refund.status_code == 400

    # Cancel unfulfilled order
    cancel_res = client.post(
        "/api/shopify/orders/ord_demo_1051/action",
        json={"action_type": "cancel", "ticket_id": "tkt_demo_003", "confirmed": True, "reason": "CUSTOMER"},
    )
    assert cancel_res.status_code == 200
    assert cancel_res.json()["order"]["fulfillment_status"] == "cancelled"

    # Audit logs recorded
    logs = client.get("/api/shopify/audit-logs?ticket_id=tkt_demo_003")
    assert logs.status_code == 200
    assert len(logs.json()["logs"]) >= 2

    # Missing order -> 404
    missing = client.post(
        "/api/shopify/orders/ord_does_not_exist/action",
        json={"action_type": "refund", "confirmed": True, "amount": 10.0},
    )
    assert missing.status_code == 404


def test_omnichannel_webhooks_and_widget_thread(client: TestClient):
    # Email webhook
    em = client.post(
        "/api/webhooks/email",
        json={
            "from_email": "buyer@example.com",
            "from_name": "Alex Buyer",
            "subject": "Where is my order #1042?",
            "body": "Checking tracking status please.",
        },
    )
    assert em.status_code == 201
    assert em.json()["ticket"]["channel"] == "email"
    # Auto-send is enabled for wismo in demo seed
    assert em.json()["ticket"]["ai_deflected"] is True

    # Bad email -> 422
    bad_em = client.post(
        "/api/webhooks/email",
        json={"from_email": "not-an-email", "subject": "Hi", "body": "Test"},
    )
    assert bad_em.status_code == 422

    # WhatsApp webhook
    wa = client.post(
        "/api/webhooks/whatsapp",
        json={"from_phone": "+15551234567", "profile_name": "Sam WA", "body": "Is this serum vegan?"},
    )
    assert wa.status_code == 201
    assert wa.json()["ticket"]["channel"] == "whatsapp"

    # Meta GET verification + POST ad comment (auto-hidden by link domain rule)
    verify = client.get("/api/webhooks/meta?hub.mode=subscribe&hub.challenge=12345")
    assert verify.status_code == 200
    assert verify.text == "12345"

    meta_post = client.post(
        "/api/webhooks/meta",
        json={
            "event_type": "fb_ad_comment",
            "sender_name": "Spammer",
            "sender_handle": "@spam99",
            "body": "Buy cheap knockoffs at cheapskincare.shop now!",
            "ad_name": "Hook #14",
        },
    )
    assert meta_post.status_code == 201
    assert meta_post.json()["ad_comment"]["status"] == "hidden"

    # TikTok webhook
    tt = client.post(
        "/api/webhooks/tiktok",
        json={
            "author_name": "Kai",
            "author_handle": "@kaiglow",
            "body": "Is this safe for sensitive skin?",
            "ad_name": "Spark Ad #2",
        },
    )
    assert tt.status_code == 201
    assert tt.json()["ad_comment"]["status"] == "replied"

    # Live chat widget create + append + poll
    lc1 = client.post(
        "/api/webhooks/live-chat",
        json={"customer_name": "Taylor", "customer_email": "taylor@example.com", "body": "Hello, I have a question about ingredients"},
    )
    assert lc1.status_code == 201
    chat_tid = lc1.json()["ticket"]["id"]

    lc2 = client.post(
        "/api/webhooks/live-chat",
        json={"ticket_id": chat_tid, "customer_name": "Taylor", "body": "Is it fragrance-free?"},
    )
    assert lc2.status_code == 201
    assert lc2.json()["status"] == "appended"

    thread = client.get(f"/api/widget/thread/{chat_tid}")
    assert thread.status_code == 200
    assert len(thread.json()["messages"]) >= 2


def test_ai_config_translate_and_macros_crud(client: TestClient):
    cfg = client.get("/api/ai/config")
    assert cfg.status_code == 200

    upd = client.put(
        "/api/ai/config",
        json={
            "brand_voice": "Crisp, direct luxury concierge.",
            "tone": "luxury_concierge",
            "return_window_days": 45,
            "signature": "— Concierge",
            "policy_notes": "45-day guarantee.",
            "auto_send_intents": ["wismo", "product_question"],
            "auto_translate_enabled": True,
        },
    )
    assert upd.status_code == 200
    assert upd.json()["config"]["return_window_days"] == 45

    tr = client.post("/api/ai/translate", json={"text": "Bonjour, où est ma commande?", "target_language": "en"})
    assert tr.status_code == 200
    assert tr.json()["source_language"] == "fr"

    # Macros CRUD + render
    m_create = client.post(
        "/api/macros",
        json={
            "name": "VIP Thank You",
            "shortcut": "/vip",
            "intent": "general",
            "body": "Hi {{customer_name}}, thanks for loving {{brand_name}}!",
        },
    )
    assert m_create.status_code == 201
    mid = m_create.json()["macro"]["id"]

    m_upd = client.patch(f"/api/macros/{mid}", json={"name": "VIP Appreciation"})
    assert m_upd.status_code == 200
    assert m_upd.json()["macro"]["name"] == "VIP Appreciation"

    m_ren = client.post(f"/api/macros/{mid}/render", json={"ticket_id": "tkt_demo_001"})
    assert m_ren.status_code == 200
    assert "Maya" in m_ren.json()["rendered"]

    assert client.delete(f"/api/macros/{mid}").status_code == 200
    assert client.delete(f"/api/macros/{mid}").status_code == 404


def test_moderation_rules_actions_and_audit_logs(client: TestClient):
    # Create rule (invalid regex -> 422)
    bad_rule = client.post(
        "/api/moderation/rules",
        json={"name": "Broken", "rule_type": "regex", "pattern": "[unclosed", "action": "auto_hide"},
    )
    assert 400 <= bad_rule.status_code < 500

    good_rule = client.post(
        "/api/moderation/rules",
        json={"name": "Hide Freebies", "rule_type": "keyword", "pattern": "free iphone", "action": "auto_hide"},
    )
    assert good_rule.status_code == 201
    rid = good_rule.json()["rule"]["id"]

    patch_rule = client.patch(f"/api/moderation/rules/{rid}", json={"enabled": False})
    assert patch_rule.status_code == 200
    assert patch_rule.json()["rule"]["enabled"] is False

    # Ingest comment and run manual actions (approve, hide, unhide, reply)
    ing = client.post(
        "/api/moderation/comments",
        json={
            "platform": "instagram",
            "ad_name": "UGC #20",
            "author_name": "Kim",
            "author_handle": "@kimbeauty",
            "body": "Does this layer well under makeup?",
        },
    )
    assert ing.status_code == 201
    cid = ing.json()["comment"]["id"]

    assert client.post(f"/api/moderation/comments/{cid}/action", json={"action": "hide"}).status_code == 200
    assert client.post(f"/api/moderation/comments/{cid}/action", json={"action": "unhide"}).status_code == 200
    assert client.post(f"/api/moderation/comments/{cid}/action", json={"action": "approve"}).status_code == 200

    # Reply without reply_text -> 400
    assert client.post(f"/api/moderation/comments/{cid}/action", json={"action": "reply"}).status_code == 400
    rep = client.post(
        f"/api/moderation/comments/{cid}/action",
        json={"action": "reply", "reply_text": "Yes! It dries down silky and never pills under SPF or foundation."},
    )
    assert rep.status_code == 200
    assert rep.json()["comment"]["status"] == "replied"

    assert client.post("/api/moderation/run-rules").status_code == 200
    assert len(client.get("/api/moderation/audit-logs").json()["logs"]) >= 4
    assert client.delete(f"/api/moderation/rules/{rid}").status_code == 200


def test_analytics_and_csv_exports(client: TestClient):
    an = client.get("/api/analytics?days=30")
    assert an.status_code == 200
    body = an.json()
    assert body["kpis"]["total_tickets"] >= 10
    assert len(body["volume_by_channel"]) >= 4
    assert len(body["volume_by_intent"]) >= 3

    csv1 = client.get("/api/exports/tickets.csv")
    assert csv1.status_code == 200
    assert "text/csv" in csv1.headers["content-type"]
    assert "customer_name" in csv1.text

    csv2 = client.get("/api/exports/analytics.csv?days=30")
    assert csv2.status_code == 200
    assert "ai_deflected" in csv2.text

    csv3 = client.get("/api/exports/moderation.csv")
    assert csv3.status_code == 200
    assert "author_handle" in csv3.text


def test_settings_masking_injection_and_demo_reset(client: TestClient):
    # Save secret key and verify it is masked and never returned in plaintext
    secret_val = "shpat_supersecretvalue98765"
    save = client.post(
        "/api/settings",
        json={
            "values": {
                "BRAND_NAME": "Velora Studio",
                "SHOPIFY_SHOP_DOMAIN": "velora-studio.myshopify.com",
                "SHOPIFY_ACCESS_TOKEN": secret_val,
            }
        },
    )
    assert save.status_code == 200
    assert secret_val not in save.text

    get_s = client.get("/api/settings")
    assert get_s.status_code == 200
    assert secret_val not in get_s.text
    token_row = next(s for s in get_s.json()["settings"] if s["key"] == "SHOPIFY_ACCESS_TOKEN")
    assert token_row["configured"] is True
    assert "••••••" in token_row["masked_value"]

    # Reject newline/.env injection with 400
    inj = client.post(
        "/api/settings",
        json={"values": {"OPENAI_API_KEY": "sk-abc\nSHOPIFY_ACCESS_TOKEN=hacked"}},
    )
    assert inj.status_code == 400

    # Reset demo data
    reset = client.post("/api/demo/reset")
    assert reset.status_code == 200
    assert reset.json()["seeded"]["tickets"] >= 10

    # Unknown API route returns 404
    assert client.get("/api/nonexistent-endpoint").status_code == 404
