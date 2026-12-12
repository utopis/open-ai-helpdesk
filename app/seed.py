"""Deterministic demo data seeder for Open AI Helpdesk.

All seeded records are explicitly flagged with `is_demo = True` and clearly
labeled in the UI whenever no live API keys are configured.
"""

from __future__ import annotations

from datetime import datetime, timedelta, timezone

from app.ai_engine import analyze_and_draft
from app.db import HelpdeskDB


def _iso_ago(*, days: int = 0, hours: int = 0, minutes: int = 0) -> str:
    dt = datetime.now(timezone.utc) - timedelta(days=days, hours=hours, minutes=minutes)
    return dt.replace(microsecond=0).isoformat()


def seed_demo_database(db: HelpdeskDB, *, reset: bool = True) -> dict[str, int]:
    """Populate deterministic demo tickets, orders, macros, moderation rules, and ad comments."""
    if reset:
        db.clear_all()

    ai_config = db.save_ai_config(
        {
            "brand_voice": "Warm, concise DTC skincare concierge. Lead directly with order tracking or resolution steps, keep replies under 120 words, and avoid robotic apologies.",
            "tone": "friendly_concise",
            "return_window_days": 30,
            "signature": "— Velora Botanicals Care Team",
            "policy_notes": "Free 30-day returns & exchanges on US/EU orders. Standard orders ship within 24 business hours via UPS/USPS. All formulas are vegan, dermatologist-tested, and fragrance-free.",
            "auto_send_intents": ["wismo"],
            "auto_translate_enabled": True,
        }
    )

    # 1. Demo Shopify Orders (clearly marked is_demo=True)
    demo_orders = [
        {
            "id": "ord_demo_1042",
            "order_number": "#1042",
            "customer_email": "maya.patel@example.com",
            "customer_name": "Maya Patel",
            "financial_status": "paid",
            "fulfillment_status": "in_transit",
            "total_price": 124.00,
            "currency": "USD",
            "carrier": "UPS",
            "tracking_number": "1Z999AA10123456784",
            "tracking_url": "https://www.ups.com/track?tracknum=1Z999AA10123456784",
            "shipping_address": {
                "name": "Maya Patel",
                "address1": "742 Evergreen Terrace, Apt 4B",
                "city": "Austin",
                "province": "TX",
                "zip": "78701",
                "country": "US",
            },
            "line_items": [
                {"title": "Barrier Repair Serum 50ml", "quantity": 1, "price": 68.00},
                {"title": "Cloud Dew Cleanser 150ml", "quantity": 1, "price": 56.00},
            ],
            "created_at": _iso_ago(days=4, hours=3),
            "updated_at": _iso_ago(days=1, hours=2),
            "is_demo": True,
        },
        {
            "id": "ord_demo_1038",
            "order_number": "#1038",
            "customer_email": "maya.patel@example.com",
            "customer_name": "Maya Patel",
            "financial_status": "paid",
            "fulfillment_status": "delivered",
            "total_price": 64.00,
            "currency": "USD",
            "carrier": "USPS",
            "tracking_number": "9400111899223100041298",
            "tracking_url": "https://tools.usps.com/go/TrackConfirmAction?tLabels=9400111899223100041298",
            "shipping_address": {
                "name": "Maya Patel",
                "address1": "742 Evergreen Terrace, Apt 4B",
                "city": "Austin",
                "province": "TX",
                "zip": "78701",
                "country": "US",
            },
            "line_items": [
                {"title": "Peptide Lip Glaze — Rose", "quantity": 2, "price": 32.00},
            ],
            "created_at": _iso_ago(days=28),
            "updated_at": _iso_ago(days=24),
            "is_demo": True,
        },
        {
            "id": "ord_demo_1049",
            "order_number": "#1049",
            "customer_email": "carlos.mendoza@example.com",
            "customer_name": "Carlos Mendoza",
            "financial_status": "paid",
            "fulfillment_status": "in_transit",
            "total_price": 92.00,
            "currency": "USD",
            "carrier": "DHL Express",
            "tracking_number": "JD014600008941221",
            "tracking_url": "https://www.dhl.com/en/express/tracking.html?AWB=JD014600008941221",
            "shipping_address": {
                "name": "Carlos Mendoza",
                "address1": "Calle de Serrano 84, 3o",
                "city": "Madrid",
                "province": "MD",
                "zip": "28006",
                "country": "ES",
            },
            "line_items": [
                {"title": "Daily Glow Starter Kit", "quantity": 1, "price": 92.00},
            ],
            "created_at": _iso_ago(days=5),
            "updated_at": _iso_ago(days=2),
            "is_demo": True,
        },
        {
            "id": "ord_demo_1051",
            "order_number": "#1051",
            "customer_email": "hannah.brooks@example.com",
            "customer_name": "Hannah Brooks",
            "financial_status": "paid",
            "fulfillment_status": "unfulfilled",
            "total_price": 148.00,
            "currency": "USD",
            "carrier": None,
            "tracking_number": None,
            "tracking_url": None,
            "shipping_address": {
                "name": "Hannah Brooks",
                "address1": "219 Mercer Street, Suite 5",
                "city": "New York",
                "province": "NY",
                "zip": "10012",
                "country": "US",
            },
            "line_items": [
                {"title": "Velora Night Renewal Bundle", "quantity": 1, "price": 148.00},
            ],
            "created_at": _iso_ago(hours=7),
            "updated_at": _iso_ago(hours=7),
            "is_demo": True,
        },
        {
            "id": "ord_demo_1033",
            "order_number": "#1033",
            "customer_email": "claire.dubois@example.com",
            "customer_name": "Claire Dubois",
            "financial_status": "paid",
            "fulfillment_status": "delivered",
            "total_price": 86.00,
            "currency": "EUR",
            "carrier": "DHL Express",
            "tracking_number": "JD014600007721104",
            "tracking_url": "https://www.dhl.com/en/express/tracking.html?AWB=JD014600007721104",
            "shipping_address": {
                "name": "Claire Dubois",
                "address1": "18 Rue des Archives",
                "city": "Paris",
                "province": "IDF",
                "zip": "75004",
                "country": "FR",
            },
            "line_items": [
                {"title": "Mineral Tint SPF 40 — Shade Medium", "quantity": 1, "price": 48.00},
                {"title": "Hydro-Calm Mist", "quantity": 1, "price": 38.00},
            ],
            "created_at": _iso_ago(days=9),
            "updated_at": _iso_ago(days=4),
            "is_demo": True,
        },
        {
            "id": "ord_demo_1027",
            "order_number": "#1027",
            "customer_email": "derek.cole@example.com",
            "customer_name": "Derek Cole",
            "financial_status": "paid",
            "fulfillment_status": "delivered",
            "total_price": 112.00,
            "currency": "USD",
            "carrier": "UPS",
            "tracking_number": "1Z999AA10998877661",
            "tracking_url": "https://www.ups.com/track?tracknum=1Z999AA10998877661",
            "shipping_address": {
                "name": "Derek Cole",
                "address1": "1408 NW Glisan St",
                "city": "Portland",
                "province": "OR",
                "zip": "97209",
                "country": "US",
            },
            "line_items": [
                {"title": "Barrier Repair Serum 50ml", "quantity": 1, "price": 68.00},
                {"title": "Mineral Tint SPF 40 — Shade Light", "quantity": 1, "price": 44.00},
            ],
            "created_at": _iso_ago(days=6),
            "updated_at": _iso_ago(days=2),
            "is_demo": True,
        },
    ]
    orders_by_num = {}
    for o in demo_orders:
        saved = db.upsert_demo_order(o)
        orders_by_num[saved["order_number"]] = saved

    # 2. Saved Macros with {{variables}}
    macros = [
        {
            "id": "mac_demo_wismo",
            "name": "WISMO — Tracking Update",
            "shortcut": "/wismo",
            "intent": "wismo",
            "body": (
                "Hi {{customer_name}},\n\n"
                "Order {{order_number}} is currently on the way! Your tracking number is {{tracking_number}} "
                "and you can follow live carrier scans here: {{tracking_url}}.\n\n"
                "If it hasn't moved in 48 hours, reply directly and we'll dispatch a replacement.\n"
                "— {{brand_name}} Support"
            ),
            "variables": ["customer_name", "order_number", "tracking_number", "tracking_url", "brand_name"],
        },
        {
            "id": "mac_demo_return",
            "name": "Return Label — 30-Day Guarantee",
            "shortcut": "/return",
            "intent": "return",
            "body": (
                "Hi {{customer_name}},\n\n"
                "No problem at all — order {{order_number}} is covered by our {{return_window}}-day guarantee. "
                "Reply with the item(s) you'd like to return and we'll email your prepaid return label immediately.\n"
                "— {{brand_name}} Support"
            ),
            "variables": ["customer_name", "order_number", "return_window", "brand_name"],
        },
        {
            "id": "mac_demo_damaged",
            "name": "Damaged Item — Instant Replacement",
            "shortcut": "/damaged",
            "intent": "complaint",
            "body": (
                "Hi {{customer_name}},\n\n"
                "So sorry order {{order_number}} arrived damaged! You do not need to ship the broken bottle back. "
                "Confirm your shipping address is still current and we'll express-ship a free replacement today.\n"
                "— {{brand_name}} Support"
            ),
            "variables": ["customer_name", "order_number", "brand_name"],
        },
        {
            "id": "mac_demo_sensitive",
            "name": "Product Q&A — Sensitive Skin & Vegan",
            "shortcut": "/ingredients",
            "intent": "product_question",
            "body": (
                "Hi {{customer_name}},\n\n"
                "Every {{brand_name}} formula is 100% vegan, dermatologist-tested, and free of synthetic fragrance "
                "and essential oils — designed specifically for sensitive and reactive skin types.\n"
                "— {{brand_name}} Support"
            ),
            "variables": ["customer_name", "brand_name"],
        },
        {
            "id": "mac_demo_exchange",
            "name": "Shade / Size Exchange",
            "shortcut": "/exchange",
            "intent": "exchange",
            "body": (
                "Hi {{customer_name}},\n\n"
                "We'd love to swap your item from order {{order_number}} for the right shade/size at no extra cost. "
                "Reply with your preferred variant and we'll get the exchange shipped out today.\n"
                "— {{brand_name}} Support"
            ),
            "variables": ["customer_name", "order_number", "brand_name"],
        },
    ]
    for m in macros:
        db.create_macro(m)

    # 3. Demo Tickets across all 7 omnichannel sources
    ticket_specs = [
        {
            "id": "tkt_demo_001",
            "channel": "email",
            "subject": "Where is my order #1042? Tracking hasn't updated",
            "status": "open",
            "priority": "high",
            "assignee": "Sofia R.",
            "customer_name": "Maya Patel",
            "customer_email": "maya.patel@example.com",
            "order_number": "#1042",
            "tags": ["vip", "wismo"],
            "created_at": _iso_ago(hours=1, minutes=18),
            "first_response_at": None,
            "resolved_at": None,
            "ai_deflected": False,
            "messages": [
                (
                    "customer",
                    "Maya Patel",
                    "Hi team, I ordered the Barrier Repair Serum and Cleanser (#1042) four days ago and tracking still says in transit. Where is my order?",
                    _iso_ago(hours=1, minutes=18),
                    False,
                    False,
                ),
            ],
        },
        {
            "id": "tkt_demo_002",
            "channel": "whatsapp",
            "subject": "Pedido #1049 — ¿Dónde está mi pedido?",
            "status": "open",
            "priority": "normal",
            "assignee": "Liam K.",
            "customer_name": "Carlos Mendoza",
            "customer_email": "carlos.mendoza@example.com",
            "customer_handle": "+34 612 555 019",
            "order_number": "#1049",
            "tags": ["es", "international"],
            "created_at": _iso_ago(hours=2, minutes=40),
            "first_response_at": _iso_ago(hours=2, minutes=22),
            "resolved_at": None,
            "ai_deflected": False,
            "messages": [
                (
                    "customer",
                    "Carlos Mendoza",
                    "Hola! Dónde está mi pedido #1049? No ha llegado todavía y necesito el número de seguimiento por favor.",
                    _iso_ago(hours=2, minutes=40),
                    False,
                    False,
                ),
                (
                    "ai",
                    "AI Auto-Reply",
                    "Hola Carlos, tu pedido #1049 está en tránsito vía DHL Express (JD014600008941221). Puedes seguirlo en tiempo real desde el enlace de rastreo.",
                    _iso_ago(hours=2, minutes=22),
                    False,
                    True,
                ),
                (
                    "customer",
                    "Carlos Mendoza",
                    "Gracias! ¿Pueden confirmar si llega antes del viernes?",
                    _iso_ago(minutes=35),
                    False,
                    False,
                ),
            ],
        },
        {
            "id": "tkt_demo_003",
            "channel": "live_chat",
            "subject": "Need to change shipping address on #1051 before it ships",
            "status": "open",
            "priority": "urgent",
            "assignee": "Sofia R.",
            "customer_name": "Hannah Brooks",
            "customer_email": "hannah.brooks@example.com",
            "order_number": "#1051",
            "tags": ["address-edit", "urgent"],
            "created_at": _iso_ago(minutes=24),
            "first_response_at": None,
            "resolved_at": None,
            "ai_deflected": False,
            "messages": [
                (
                    "customer",
                    "Hannah Brooks",
                    "Hi! I just placed order #1051 and realized Apple Pay used my old apartment number. Can you update the address to 219 Mercer Street, Suite 9, New York, NY 10012 asap before it ships?",
                    _iso_ago(minutes=24),
                    False,
                    False,
                ),
            ],
        },
        {
            "id": "tkt_demo_004",
            "channel": "instagram_dm",
            "subject": "Exchange shade for Mineral Tint SPF 40 (#1033)",
            "status": "pending",
            "priority": "normal",
            "assignee": "Ava M.",
            "customer_name": "Claire Dubois",
            "customer_email": "claire.dubois@example.com",
            "customer_handle": "@clairedubois.beauty",
            "order_number": "#1033",
            "tags": ["fr", "exchange"],
            "created_at": _iso_ago(days=1, hours=5),
            "first_response_at": _iso_ago(days=1, hours=4, minutes=38),
            "resolved_at": None,
            "ai_deflected": False,
            "messages": [
                (
                    "customer",
                    "Claire Dubois",
                    "Bonjour! J'ai commandé la teinte Medium sur ma commande #1033, est-il possible d'échanger pour la teinte Light? Merci!",
                    _iso_ago(days=1, hours=5),
                    False,
                    False,
                ),
                (
                    "agent",
                    "Ava M.",
                    "Bonjour Claire! Bien sûr — nous pouvons échanger #1033 vers la teinte Light gratuitement. Confirmez-vous l'adresse 18 Rue des Archives à Paris?",
                    _iso_ago(days=1, hours=4, minutes=38),
                    False,
                    False,
                ),
            ],
        },
        {
            "id": "tkt_demo_005",
            "channel": "email",
            "subject": "Damaged dropper bottle on arrival — Order #1027",
            "status": "open",
            "priority": "urgent",
            "assignee": "Sofia R.",
            "customer_name": "Derek Cole",
            "customer_email": "derek.cole@example.com",
            "order_number": "#1027",
            "tags": ["damaged", "replacement"],
            "created_at": _iso_ago(hours=3, minutes=10),
            "first_response_at": _iso_ago(hours=2, minutes=50),
            "resolved_at": None,
            "ai_deflected": False,
            "messages": [
                (
                    "customer",
                    "Derek Cole",
                    "The Barrier Repair Serum in my order #1027 arrived with a cracked dropper and leaked all over the box. Really disappointed — I'd like a refund or replacement.",
                    _iso_ago(hours=3, minutes=10),
                    False,
                    False,
                ),
                (
                    "agent",
                    "Sofia R.",
                    "Internal note: Checking inventory for express replacement or partial refund ($68.00).",
                    _iso_ago(hours=2, minutes=55),
                    True,
                    False,
                ),
                (
                    "agent",
                    "Sofia R.",
                    "Hi Derek, so sorry #1027 arrived leaked — we're ready to either express-ship a replacement serum today or refund $68.00 immediately. Which do you prefer?",
                    _iso_ago(hours=2, minutes=50),
                    False,
                    False,
                ),
            ],
        },
        {
            "id": "tkt_demo_006",
            "channel": "ig_ad_comment",
            "subject": "IG Ad Comment: Is this safe for rosacea & sensitive skin?",
            "status": "resolved",
            "priority": "normal",
            "assignee": "AI Agent",
            "customer_name": "Natalie Cho",
            "customer_handle": "@natalieskindiary",
            "tags": ["ad-comment", "product-qa"],
            "created_at": _iso_ago(days=1, hours=2),
            "first_response_at": _iso_ago(days=1, hours=1, minutes=56),
            "resolved_at": _iso_ago(days=1, hours=1, minutes=40),
            "ai_deflected": True,
            "messages": [
                (
                    "customer",
                    "@natalieskindiary",
                    "Does the Barrier Repair Serum have fragrance? Is it safe for sensitive skin?",
                    _iso_ago(days=1, hours=2),
                    False,
                    False,
                ),
                (
                    "ai",
                    "AI Auto-Reply",
                    "Hi Natalie! Zero synthetic fragrance or essential oils — it's dermatologist-tested specifically for sensitive and redness-prone skin, backed by our 30-day guarantee.",
                    _iso_ago(days=1, hours=1, minutes=56),
                    False,
                    True,
                ),
            ],
        },
        {
            "id": "tkt_demo_007",
            "channel": "fb_ad_comment",
            "subject": "FB Ad Comment: Discount code for first bundle order?",
            "status": "resolved",
            "priority": "low",
            "assignee": "AI Agent",
            "customer_name": "Rachel Green",
            "customer_handle": "Rachel Green",
            "tags": ["ad-comment", "promo"],
            "created_at": _iso_ago(days=2, hours=6),
            "first_response_at": _iso_ago(days=2, hours=5, minutes=55),
            "resolved_at": _iso_ago(days=2, hours=5, minutes=45),
            "ai_deflected": True,
            "messages": [
                (
                    "customer",
                    "Rachel Green",
                    "How much is the Night Renewal Bundle and do you have a first-order coupon?",
                    _iso_ago(days=2, hours=6),
                    False,
                    False,
                ),
                (
                    "ai",
                    "AI Auto-Reply",
                    "Hi Rachel! The Night Renewal Bundle is $148 (saves 18% vs single bottles), and first-time subscribers unlock an extra 10% off at checkout.",
                    _iso_ago(days=2, hours=5, minutes=55),
                    False,
                    True,
                ),
            ],
        },
        {
            "id": "tkt_demo_008",
            "channel": "tiktok_ad_comment",
            "subject": "TikTok Ad Comment: When is Cloud Dew Cleanser restocking?",
            "status": "open",
            "priority": "normal",
            "assignee": "Liam K.",
            "customer_name": "Jules Rivera",
            "customer_handle": "@julesglows",
            "tags": ["ad-comment", "restock"],
            "created_at": _iso_ago(hours=4, minutes=12),
            "first_response_at": None,
            "resolved_at": None,
            "ai_deflected": False,
            "messages": [
                (
                    "customer",
                    "@julesglows",
                    "Wait when does the travel size Cloud Dew Cleanser restock? Need it for my trip next week!",
                    _iso_ago(hours=4, minutes=12),
                    False,
                    False,
                ),
            ],
        },
        {
            "id": "tkt_demo_009",
            "channel": "email",
            "subject": "Return request — unused cleanser",
            "status": "resolved",
            "priority": "normal",
            "assignee": "Ava M.",
            "customer_name": "Elena Vance",
            "customer_email": "elena.vance@example.com",
            "tags": ["return"],
            "created_at": _iso_ago(days=3, hours=4),
            "first_response_at": _iso_ago(days=3, hours=3, minutes=20),
            "resolved_at": _iso_ago(days=3, hours=1, minutes=15),
            "ai_deflected": False,
            "messages": [
                (
                    "customer",
                    "Elena Vance",
                    "Hi, I ordered an extra cleanser by mistake and would like a return label to send it back.",
                    _iso_ago(days=3, hours=4),
                    False,
                    False,
                ),
                (
                    "agent",
                    "Ava M.",
                    "Hi Elena, I've emailed your prepaid USPS return label — as soon as the carrier scans it, we'll process your refund.",
                    _iso_ago(days=3, hours=3, minutes=20),
                    False,
                    False,
                ),
            ],
        },
        {
            "id": "tkt_demo_010",
            "channel": "live_chat",
            "subject": "Quick tracking check for gift order",
            "status": "resolved",
            "priority": "normal",
            "assignee": "AI Agent",
            "customer_name": "Samira Haddad",
            "customer_email": "samira.haddad@example.com",
            "tags": ["wismo", "ai-resolved"],
            "created_at": _iso_ago(days=4, hours=7),
            "first_response_at": _iso_ago(days=4, hours=6, minutes=58),
            "resolved_at": _iso_ago(days=4, hours=6, minutes=50),
            "ai_deflected": True,
            "messages": [
                (
                    "customer",
                    "Samira Haddad",
                    "Hi can you help me track my order delivery date?",
                    _iso_ago(days=4, hours=7),
                    False,
                    False,
                ),
                (
                    "ai",
                    "AI Auto-Reply",
                    "Hi Samira! Your package scanned at your local UPS hub this morning and is scheduled for delivery tomorrow by 5 PM.",
                    _iso_ago(days=4, hours=6, minutes=58),
                    False,
                    True,
                ),
            ],
        },
        {
            "id": "tkt_demo_011",
            "channel": "whatsapp",
            "subject": "Order tracking check — express shipping",
            "status": "resolved",
            "priority": "normal",
            "assignee": "AI Agent",
            "customer_name": "Noah Lindqvist",
            "customer_handle": "+46 70 555 0144",
            "tags": ["wismo", "ai-resolved"],
            "created_at": _iso_ago(days=5, hours=3),
            "first_response_at": _iso_ago(days=5, hours=2, minutes=57),
            "resolved_at": _iso_ago(days=5, hours=2, minutes=45),
            "ai_deflected": True,
            "messages": [
                (
                    "customer",
                    "Noah Lindqvist",
                    "Where is my order? Express tracking link didn't open for me.",
                    _iso_ago(days=5, hours=3),
                    False,
                    False,
                ),
                (
                    "ai",
                    "AI Auto-Reply",
                    "Hi Noah, here is the direct DHL Express link — your shipment cleared customs and arrives Thursday.",
                    _iso_ago(days=5, hours=2, minutes=57),
                    False,
                    True,
                ),
            ],
        },
        {
            "id": "tkt_demo_012",
            "channel": "email",
            "subject": "Double charge on checkout?",
            "status": "resolved",
            "priority": "high",
            "assignee": "Sofia R.",
            "customer_name": "Priya Nair",
            "customer_email": "priya.nair@example.com",
            "tags": ["refund", "billing"],
            "created_at": _iso_ago(days=6, hours=9),
            "first_response_at": _iso_ago(days=6, hours=7, minutes=20),
            "resolved_at": _iso_ago(days=6, hours=5),
            "ai_deflected": False,
            "messages": [
                (
                    "customer",
                    "Priya Nair",
                    "I think I was charged twice when my card timed out — can you issue a refund for the duplicate charge?",
                    _iso_ago(days=6, hours=9),
                    False,
                    False,
                ),
                (
                    "agent",
                    "Sofia R.",
                    "Hi Priya, confirmed the second attempt was only a pending authorization and we voided it so only one order charge settles.",
                    _iso_ago(days=6, hours=7, minutes=20),
                    False,
                    False,
                ),
            ],
        },
    ]

    for spec in ticket_specs:
        first_msg_body = spec["messages"][0][2]
        order = orders_by_num.get(spec.get("order_number") or "")
        triage = analyze_and_draft(
            subject=spec["subject"],
            body=first_msg_body,
            customer_name=spec["customer_name"],
            ai_config=ai_config,
            order=order,
        )
        t = db.create_ticket(
            {
                "id": spec["id"],
                "channel": spec["channel"],
                "subject": spec["subject"],
                "status": spec["status"],
                "priority": spec["priority"],
                "assignee": spec.get("assignee"),
                "customer_name": spec["customer_name"],
                "customer_email": spec.get("customer_email"),
                "customer_handle": spec.get("customer_handle"),
                "order_number": spec.get("order_number"),
                "tags": spec.get("tags", []),
                "intent": triage["intent"],
                "sentiment": triage["sentiment"],
                "language": triage["language"],
                "ai_draft": triage["draft"],
                "ai_draft_translated": triage["draft_translated"],
                "ai_confidence": triage["confidence"],
                "ai_deflected": spec.get("ai_deflected", False),
                "is_demo": True,
                "created_at": spec["created_at"],
                "updated_at": spec["messages"][-1][3],
                "first_response_at": spec.get("first_response_at"),
                "resolved_at": spec.get("resolved_at"),
            }
        )
        for idx, (stype, sname, body, ts, is_int, ai_gen) in enumerate(spec["messages"]):
            db.add_message(
                t["id"],
                sender_type=stype,
                sender_name=sname,
                body=body,
                translated_body=triage["translated_body"] if idx == 0 else None,
                language=triage["language"] if idx == 0 else "en",
                is_internal=is_int,
                ai_generated=ai_gen,
                created_at=ts,
            )

    # 4. Moderation Rules
    rules = [
        {
            "id": "rul_demo_competitor",
            "name": "Block Competitor & Dropship Links",
            "rule_type": "link_domain",
            "pattern": "temu.com, bit.ly, cheapskincare.shop, linktr.ee/deals",
            "action": "auto_hide",
            "reply_template": None,
            "enabled": True,
            "hits_count": 2,
        },
        {
            "id": "rul_demo_scam",
            "name": "Hide Crypto / Promo Spam",
            "rule_type": "keyword",
            "pattern": "whatsapp me, crypto, forex, free followers, dm for promo, telegram",
            "action": "auto_hide",
            "reply_template": None,
            "enabled": True,
            "hits_count": 2,
        },
        {
            "id": "rul_demo_hate",
            "name": "Hide Abusive / Scam Accusation Regex",
            "rule_type": "regex",
            "pattern": r"\b(total scam|garbage trash|fake junk|stealing money)\b",
            "action": "auto_hide",
            "reply_template": None,
            "enabled": True,
            "hits_count": 1,
        },
        {
            "id": "rul_demo_qa",
            "name": "Auto-Reply Sensitive Skin Questions",
            "rule_type": "keyword",
            "pattern": "sensitive skin, fragrance, vegan, cruelty free",
            "action": "auto_reply",
            "reply_template": "Hi {{author_handle}}! Every {{brand_name}} formula is 100% vegan, dermatologist-tested, and fragrance-free for sensitive skin — backed by our 30-day guarantee.",
            "enabled": True,
            "hits_count": 1,
        },
    ]
    for r in rules:
        db.create_moderation_rule(r)

    # 5. Demo Ad-Comment Moderation Queue + Audit Logs
    ad_comments = [
        {
            "id": "cmt_demo_001",
            "external_comment_id": "demo_fb_9001",
            "platform": "facebook",
            "ad_name": "UGC Hook #14 — Glass Skin Routine",
            "campaign_name": "TOF Prospecting — Broad US",
            "post_id": "fb_post_44102",
            "author_name": "Promo Bot",
            "author_handle": "@fastdeals99",
            "body": "Buy the exact same serum for $4 at https://cheapskincare.shop/deals today!",
            "intent": "spam",
            "sentiment": "neutral",
            "status": "hidden",
            "matched_rule": "Block Competitor & Dropship Links",
            "reply_text": None,
            "is_demo": True,
            "created_at": _iso_ago(hours=5),
        },
        {
            "id": "cmt_demo_002",
            "external_comment_id": "demo_ig_9002",
            "platform": "instagram",
            "ad_name": "Founder Story — Barrier Repair",
            "campaign_name": "MOF Retargeting — 30d Viewers",
            "post_id": "ig_media_88219",
            "author_name": "Natalie Cho",
            "author_handle": "@natalieskindiary",
            "body": "Does the Barrier Repair Serum have fragrance? Is it safe for sensitive skin?",
            "intent": "product_question",
            "sentiment": "neutral",
            "status": "replied",
            "matched_rule": "Auto-Reply Sensitive Skin Questions",
            "reply_text": "Hi @natalieskindiary! Every Velora Botanicals formula is 100% vegan, dermatologist-tested, and fragrance-free for sensitive skin — backed by our 30-day guarantee.",
            "ticket_id": "tkt_demo_006",
            "is_demo": True,
            "created_at": _iso_ago(days=1, hours=2),
        },
        {
            "id": "cmt_demo_003",
            "external_comment_id": "demo_ig_9003",
            "platform": "instagram",
            "ad_name": "UGC Hook #14 — Glass Skin Routine",
            "campaign_name": "TOF Prospecting — Broad US",
            "post_id": "ig_media_88219",
            "author_name": "FX Signals",
            "author_handle": "@crypto_alerts_247",
            "body": "DM for promo & whatsapp me to double your crypto portfolio this week!",
            "intent": "spam",
            "sentiment": "neutral",
            "status": "hidden",
            "matched_rule": "Hide Crypto / Promo Spam",
            "reply_text": None,
            "is_demo": True,
            "created_at": _iso_ago(hours=3, minutes=20),
        },
        {
            "id": "cmt_demo_004",
            "external_comment_id": "demo_tt_9004",
            "platform": "tiktok",
            "ad_name": "GRWM Morning Glow — Creator Emma",
            "campaign_name": "TikTok Spark Ads — Scale",
            "post_id": "tt_video_71190",
            "author_name": "Jules Rivera",
            "author_handle": "@julesglows",
            "body": "Wait when does the travel size Cloud Dew Cleanser restock? Need it for my trip next week!",
            "intent": "product_question",
            "sentiment": "positive",
            "status": "pending",
            "matched_rule": None,
            "reply_text": None,
            "ticket_id": "tkt_demo_008",
            "is_demo": True,
            "created_at": _iso_ago(hours=4, minutes=12),
        },
        {
            "id": "cmt_demo_005",
            "external_comment_id": "demo_fb_9005",
            "platform": "facebook",
            "ad_name": "Before/After Static — 14 Days",
            "campaign_name": "TOF Prospecting — Lookalike 2%",
            "post_id": "fb_post_44188",
            "author_name": "Marcus Bell",
            "author_handle": "Marcus Bell",
            "body": "Ordered twice already and my skin texture looks way calmer after two weeks.",
            "intent": "general",
            "sentiment": "positive",
            "status": "approved",
            "matched_rule": None,
            "reply_text": None,
            "is_demo": True,
            "created_at": _iso_ago(days=1, hours=8),
        },
        {
            "id": "cmt_demo_006",
            "external_comment_id": "demo_fb_9006",
            "platform": "facebook",
            "ad_name": "Before/After Static — 14 Days",
            "campaign_name": "TOF Prospecting — Lookalike 2%",
            "post_id": "fb_post_44188",
            "author_name": "Tessa Morgan",
            "author_handle": "Tessa Morgan",
            "body": "Do you ship to Canada and is there a bundle discount if I grab two bottles?",
            "intent": "product_question",
            "sentiment": "neutral",
            "status": "pending",
            "matched_rule": None,
            "reply_text": None,
            "is_demo": True,
            "created_at": _iso_ago(hours=1, minutes=45),
        },
    ]
    for c in ad_comments:
        db.create_ad_comment(c)

    db.log_moderation_action(
        comment_id="cmt_demo_001",
        action="auto_hide",
        actor="moderation_engine",
        mode="demo",
        rule_name="Block Competitor & Dropship Links",
        detail="[DEMO] Auto-hidden competitor link comment on FB ad creative.",
    )
    db.log_moderation_action(
        comment_id="cmt_demo_002",
        action="auto_reply",
        actor="moderation_engine",
        mode="demo",
        rule_name="Auto-Reply Sensitive Skin Questions",
        detail="[DEMO] Auto-replied to product question on IG ad post.",
    )
    db.log_moderation_action(
        comment_id="cmt_demo_003",
        action="auto_hide",
        actor="moderation_engine",
        mode="demo",
        rule_name="Hide Crypto / Promo Spam",
        detail="[DEMO] Auto-hidden spam comment on IG ad post.",
    )

    return {
        "tickets": len(ticket_specs),
        "orders": len(demo_orders),
        "macros": len(macros),
        "rules": len(rules),
        "ad_comments": len(ad_comments),
    }


if __name__ == "__main__":
    database = HelpdeskDB()
    counts = seed_demo_database(database, reset=True)
    print(f"Seeded Open AI Helpdesk demo database at {database.db_path}: {counts}")
