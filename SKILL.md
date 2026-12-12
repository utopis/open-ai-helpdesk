---
name: open-ai-helpdesk
description: Operate Open AI Helpdesk locally — a self-hosted omnichannel e-commerce support desk, Shopify order action sidebar, AI triage & auto-reply engine, and paid-ad comment moderation tool running on FastAPI + DuckDB at http://localhost:8110.
---

# Open AI Helpdesk — Agent Skill

Use this skill to boot, configure, triage tickets, run Shopify order actions, manage macros/AI voice, and moderate paid-ad comments in **Open AI Helpdesk**.

## 1. Boot & Health Check

Start the local server (syncs Python deps via `uv` and builds `web/dist` automatically if missing):

```bash
./start.sh
```

Default URL: **`http://localhost:8110`** (override with `PORT=8111 ./start.sh`).
Embeddable storefront chat widget script: **`http://localhost:8110/widget.js`**.

Verify readiness:

```bash
curl -s http://localhost:8110/api/health
```

Expected response includes `"status": "ok"`, `"is_demo_data"`, `"brand_name"`, `"integrations"`, and summary counts. On first launch without live API keys, the app auto-seeds a realistic demo dataset in `./data/helpdesk.duckdb`.

## 2. Live REST API Reference

Base URL: `http://localhost:8110/api`

### Health & Omnichannel Tickets
- `GET /api/health` — Server status, demo/live mode, and integration readiness.
- `GET /api/tickets` — List tickets with facet counts (`channels`, `statuses`, `assignees`).
  - Query params: `channel`, `status`, `priority`, `assignee`, `intent`, `search`
- `POST /api/tickets` — Create and auto-triage a ticket (`channel`: `email` | `live_chat` | `whatsapp` | `instagram_dm` | `fb_ad_comment` | `ig_ad_comment` | `tiktok_ad_comment`):
  ```bash
  curl -s -X POST http://localhost:8110/api/tickets \
    -H "Content-Type: application/json" \
    -d '{"channel":"email","subject":"Where is order #1042?","body":"Hi, I ordered 5 days ago and have no tracking update.","customer_name":"Maya Lin","customer_email":"maya@example.com","order_number":"#1042"}'
  ```
- `GET /api/tickets/{ticket_id}` — Full ticket thread plus matched `shopify` customer & order sidebar data.
- `PATCH /api/tickets/{ticket_id}` — Update `status` (`open`|`pending`|`resolved`), `priority`, `assignee`, `order_number`, `intent`, `tags`, or `ai_draft`.
- `DELETE /api/tickets/{ticket_id}` — Delete a ticket.
- `POST /api/tickets/{ticket_id}/messages` — Post an agent reply, internal note (`is_internal: true`), or customer message (`mark_status`: optional `open`|`pending`|`resolved`).
- `POST /api/tickets/{ticket_id}/ai-draft` — Regenerate the AI draft reply for a ticket.
- `POST /api/tickets/{ticket_id}/approve-draft` — Send the AI draft reply (optionally edited via `body`) and optionally mark resolved:
  ```bash
  curl -s -X POST http://localhost:8110/api/tickets/<ticket_id>/approve-draft \
    -H "Content-Type: application/json" \
    -d '{"sender_name":"Alex","mark_resolved":true}'
  ```

### Shopify Order Sidebar & Actions
- `GET /api/tickets/{ticket_id}/shopify` — Fetch Shopify customer profile, LTV, order history, and tracking for a ticket.
- `POST /api/shopify/orders/{order_id}/action` — Execute a logged Shopify order action (`refund`, `cancel`, `edit_address`; executes live Shopify Admin GraphQL when configured or simulated demo action otherwise):
  ```bash
  curl -s -X POST http://localhost:8110/api/shopify/orders/<order_id>/action \
    -H "Content-Type: application/json" \
    -d '{"action":"refund","amount":24.50,"reason":"Damaged item","actor":"Alex","ticket_id":"<ticket_id>"}'
  ```
- `GET /api/shopify/audit-logs` — List permanent audit logs of all order actions.

### AI Config, Translation & Macros
- `GET /api/ai/config` / `PUT /api/ai/config` — Read or update brand voice, store policies, signature, and per-intent auto-send toggles (`wismo`, `return`, `exchange`, `refund`, `product_question`, etc.).
- `POST /api/ai/translate` — Translate text (`{"text":"¿Dónde está mi pedido?","target_language":"en"}`).
- `GET /api/macros` / `POST /api/macros` / `PATCH /api/macros/{macro_id}` / `DELETE /api/macros/{macro_id}` — Manage saved reply macros with `{{variables}}`.
- `POST /api/macros/{macro_id}/render` — Render a macro against a specific `{"ticket_id": "<id>"}`.

### Ad-Comment Moderation Queue & Rules
- `GET /api/moderation/comments` — List ad comments across Facebook, Instagram, and TikTok (`?platform=&status=&search=`).
- `POST /api/moderation/comments` — Ingest an ad comment and evaluate moderation rules.
- `POST /api/moderation/comments/{comment_id}/action` — Manually moderate a comment (`{"action":"hide"|"unhide"|"approve"|"reply","actor":"Alex","reply_text":"..."}`).
- `POST /api/moderation/run-rules` — Re-run all active moderation rules across pending comments.
- `GET /api/moderation/rules` / `POST /api/moderation/rules` / `PATCH /api/moderation/rules/{rule_id}` / `DELETE /api/moderation/rules/{rule_id}` — Manage `keyword`, `regex`, and `link_domain` auto-hide / auto-reply rules.
- `GET /api/moderation/audit-logs` — Full moderation audit trail.

### Inbound Webhooks, Widget, Analytics, Exports & Settings
- `GET /widget.js` — Embeddable live chat widget script; `GET /api/widget/thread/{ticket_id}` polls replies.
- `POST /api/webhooks/email` | `POST /api/webhooks/whatsapp` | `GET|POST /api/webhooks/meta` | `POST /api/webhooks/tiktok` | `POST /api/webhooks/live-chat` — Inbound channel webhooks (pass `X-Webhook-Secret` header if `WEBHOOK_SHARED_SECRET` is set).
- `GET /api/analytics?days=30` — First-response time, resolution time, SLA breach rate, AI deflection rate, and volume by channel/intent.
- `GET /api/exports/tickets.csv` | `GET /api/exports/analytics.csv` | `GET /api/exports/moderation.csv` — Download CSV exports.
- `GET /api/settings` — Masked `.env` settings and integration statuses.
- `POST /api/settings` — Persist validated `.env` keys (`{"values": {"BRAND_NAME": "My Brand", "OPENAI_API_KEY": "sk-..."}}`).
- `POST /api/demo/reset` — Reset DuckDB back to the seeded demo workspace.

## 3. Environment Keys (`.env`)

| Key | Default | Unlocks | How to Get / Configure |
|---|---|---|---|
| `PORT` / `DB_PATH` | `8110` / `./data/helpdesk.duckdb` | Server port & DuckDB file path | Set in `.env` or pass `PORT=8111 ./start.sh` |
| `BRAND_NAME` / `SUPPORT_EMAIL` | `Velora Botanicals` / `support@...` | UI branding, widget header, signatures | Your store name & support email |
| `SLA_FIRST_RESPONSE_MINUTES` / `SLA_RESOLUTION_MINUTES` | `60` / `480` | SLA breach analytics targets | Minutes (`5`–`10080` and `15`–`43200`) |
| `OPENAI_API_BASE`, `OPENAI_API_KEY`, `OPENAI_MODEL` | *(blank)* / *(blank)* / `gpt-4o-mini` | Live LLM triage, translation & draft replies | Any OpenAI-compatible API (`https://api.openai.com/v1`) or local Ollama (`http://localhost:11434/v1` + `OPENAI_API_KEY=ollama`) |
| `SHOPIFY_SHOP_DOMAIN`, `SHOPIFY_ACCESS_TOKEN`, `SHOPIFY_API_VERSION` | *(blank)* / *(blank)* / `2025-01` | Live Shopify GraphQL order sidebar & actions | Shopify Admin → Settings → Apps → Develop apps (`read_orders`, `write_orders`, `read_customers`) |
| `META_PAGE_ID`, `META_PAGE_ACCESS_TOKEN`, `META_WEBHOOK_VERIFY_TOKEN` | *(blank)* | Live FB/IG comment hide/reply & DM webhooks | Meta Developer App (`pages_manage_engagement`, `pages_messaging`, `instagram_manage_comments`) |
| `WHATSAPP_PHONE_NUMBER_ID`, `WHATSAPP_ACCESS_TOKEN` | *(blank)* | WhatsApp Business Cloud API | Meta WhatsApp Cloud API System User token |
| `TIKTOK_BUSINESS_TOKEN` | *(blank)* | Optional TikTok ad-comment API | TikTok Business / Marketing API partner token |
| `WEBHOOK_SHARED_SECRET` | *(blank)* | Secures inbound webhooks via `X-Webhook-Secret` | Any random secret string |

## 4. Operator Workflows

1. **Connect Shopify + AI (or local Ollama) & brand policies:**
   Save credentials via `POST /api/settings`, then update tone, return/shipping policy, and safe auto-send intents (e.g. `wismo`) via `PUT /api/ai/config`.
2. **Triage open urgent/negative tickets and prepare agent replies:**
   Query `GET /api/tickets?status=open`, inspect `GET /api/tickets/{id}` (including Shopify order status), regenerate or refine drafts via `POST /api/tickets/{id}/ai-draft`, and send approved replies with `POST /api/tickets/{id}/approve-draft`.
3. **Seed reusable macros for top repetitive intents:**
   Create macros (`POST /api/macros`) for WISMO, 30-day return instructions, and damaged-item replacements using `{{customer_name}}` and `{{order_number}}`, and test rendering with `POST /api/macros/{id}/render`.
4. **Lock down paid-ad comment moderation:**
   Add spam/competitor-link rules (`POST /api/moderation/rules` with `keyword`, `regex`, or `link_domain`), run `POST /api/moderation/run-rules`, and review `GET /api/moderation/audit-logs`.
5. **Weekly SLA & AI deflection report:**
   Fetch `GET /api/analytics?days=30` to report first-response time, SLA compliance, AI deflection %, and top ticket intents, or export CSVs from `/api/exports/tickets.csv` and `/api/exports/analytics.csv`.

## 5. Troubleshooting

- **Port 8110 already in use:** Stop the process on `8110` (`lsof -i :8110`) or run `PORT=8111 ./start.sh`.
- **Missing `uv` or Node.js:** Install `uv` (`curl -LsSf https://astral.sh/uv/install.sh | sh`) and Node.js 20+.
- **Resetting the database:** Call `POST /api/demo/reset`, run `uv run python -m app.seed`, or delete `./data/helpdesk.duckdb` and restart `./start.sh`.
- **401 on inbound webhooks:** If `WEBHOOK_SHARED_SECRET` is set, include `-H "X-Webhook-Secret: <secret>"`.
