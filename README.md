# Open AI Helpdesk — Free Self-Hosted AI Helpdesk & Ad-Comment Moderation for E-Commerce

Stop paying per-ticket tiers and per-resolution AI fees just to answer WISMO questions, manage Shopify orders, and hide spam comments on your paid ads.

**Open AI Helpdesk** ("Free AI Helpdesk") is a free, open-source, obsidian dark-mode omnichannel support desk, Shopify order action sidebar, AI triage & auto-reply engine, and paid-ad comment moderation workspace built by the **[AI Commerce Community](https://ai-commerce-community.up.railway.app)**. Run it locally or self-host it for **$0/mo** — bring your own OpenAI-compatible model or local Ollama, with zero seat limits and zero per-ticket metering.

---

## What It Does

- **Unified Omnichannel Inbox:** Email, Live Chat, WhatsApp, Instagram DM, and Facebook/Instagram/TikTok ad comments in one threaded inbox with channel filters, status (`open` / `pending` / `resolved`), priority, assignee, tags, internal notes, and full-text search.
- **Embeddable Live Chat Widget (`/widget.js`):** Zero-dependency storefront chat script that posts straight into your inbox and polls for agent/AI replies, plus validated inbound webhook endpoints for Email, WhatsApp, Meta, TikTok, and Live Chat.
- **Shopify Order Sidebar + Logged Actions:** Displays customer LTV, order history, fulfillment & carrier tracking links, line items, and shipping address right next to every ticket. Supports **Refund**, **Cancel Order**, and **Edit Shipping Address** behind an explicit confirmation dialog with a permanent audit log (live Shopify Admin GraphQL API when keys are configured; clearly-labeled demo orders otherwise).
- **AI Triage, Auto-Translate & Draft Replies:** Classifies intent (`wismo`, `return`, `exchange`, `refund`, `product_question`, `complaint`, `spam`), sentiment, and language; generates brand-voice draft replies for agent approval (with per-intent auto-send toggles) and supports saved reply macros with `{{variables}}`. Works with any OpenAI-compatible API including local Ollama, and ships with a deterministic rules-based fallback in demo mode.
- **Ad-Comment Moderation Queue:** Auto-hides spam, abusive comments, and competitor links via configurable `keyword`, `regex`, and `link_domain` rules; auto-replies to product questions; supports manual approve/hide/unhide/reply with a full audit log.
- **SLA & AI Deflection Analytics + CSV Exports:** Tracks first-response time, resolution time, SLA breach rate, AI deflection rate, and volume by channel/intent, with 1-click CSV exports for tickets, analytics, and ad moderation.
- **Obsidian Dark-Mode + Light-Mode UI:** Crisp near-black workspace with a persistent light-mode toggle, responsive desktop sidebar & mobile drawer, `DEMO DATA` status badge when running without live keys, and masked `.env` settings.

---

## Option 1 · 1-Prompt Setup (Claude Code / Antigravity / Cursor) — Fastest

This repo includes built-in **[`SKILL.md`](./SKILL.md)** and **[`CLAUDE.md`](./CLAUDE.md)** files so AI coding agents can boot the server, connect Shopify & OpenAI/Ollama keys, configure macros and ad-comment rules, and triage tickets directly against the local REST API.

Paste this single prompt into Claude Code, Antigravity, or Cursor:

> *"Clone `https://github.com/utopis/open-ai-helpdesk`, run `./start.sh`, wait until `/api/health` responds on port 8110, and give me the local URL so I can open the inbox and connect my Shopify & AI keys."*

---

## Option 2 · 1-Command Terminal Setup (Mac / Linux)

Requires Python 3.13+, [`uv`](https://docs.astral.sh/uv/), and Node.js 20+ (only needed once to build `web/dist`):

```bash
git clone https://github.com/utopis/open-ai-helpdesk.git && cd open-ai-helpdesk && ./start.sh
```

Then open **`http://localhost:8110`** in your browser.

On first launch without API keys, Open AI Helpdesk seeds a deterministic, clearly-labeled **DEMO DATA** workspace in DuckDB so you can test every inbox filter, Shopify order action, AI draft, macro, and moderation rule immediately.

---

## Option 3 · Docker

```bash
git clone https://github.com/utopis/open-ai-helpdesk.git
cd open-ai-helpdesk
docker compose up --build
```

Then open **`http://localhost:8110`** in your browser. DuckDB storage persists in `./data`.

---

## Configuration & Environment Variables

Settings can be edited in `.env` or directly in the **Settings & Keys** page (secrets are masked, validated against newline/injection, stored only in local `.env`, and never echoed back).

| Variable | Default | Purpose |
|---|---|---|
| `PORT` | `8110` | HTTP port served by FastAPI + SPA |
| `DB_PATH` | `./data/helpdesk.duckdb` | Local DuckDB database file path |
| `BRAND_NAME` | `Velora Botanicals` | Store name used in UI, widget, and AI replies |
| `SUPPORT_EMAIL` | `support@velorabotanicals.example` | Outbound support email reference |
| `SLA_FIRST_RESPONSE_MINUTES` | `60` | First-response SLA target (minutes) |
| `SLA_RESOLUTION_MINUTES` | `480` | Full-resolution SLA target (minutes) |
| `OPENAI_API_BASE` | *(blank)* | OpenAI-compatible base URL (e.g. `https://api.openai.com/v1` or `http://localhost:11434/v1` for Ollama) |
| `OPENAI_API_KEY` | *(blank)* | Provider API key (or `ollama` for local Ollama) |
| `OPENAI_MODEL` | `gpt-4o-mini` | Model ID for `/chat/completions` |
| `SHOPIFY_SHOP_DOMAIN` | *(blank)* | Your `your-store.myshopify.com` domain |
| `SHOPIFY_ACCESS_TOKEN` | *(blank)* | Shopify Admin API token (`shpat_...`) |
| `SHOPIFY_API_VERSION` | `2025-01` | Shopify Admin GraphQL API version |
| `META_PAGE_ID` | *(blank)* | Facebook Page / IG Business Page ID |
| `META_PAGE_ACCESS_TOKEN` | *(blank)* | Meta Graph API Page access token |
| `META_WEBHOOK_VERIFY_TOKEN` | *(blank)* | Shared token verified on `GET /api/webhooks/meta` |
| `WHATSAPP_PHONE_NUMBER_ID` | *(blank)* | Meta WhatsApp Cloud API Phone Number ID |
| `WHATSAPP_ACCESS_TOKEN` | *(blank)* | Meta WhatsApp Business API token |
| `TIKTOK_BUSINESS_TOKEN` | *(blank)* | Optional TikTok Business / Comment API token |
| `WEBHOOK_SHARED_SECRET` | *(blank)* | Optional `X-Webhook-Secret` header check for inbound webhooks |

---

## Live-Mode Setup Guide

### 1. Shopify Admin GraphQL (Live Order Sidebar & Actions)
1. In Shopify Admin, go to **Settings → Apps and sales channels → Develop apps → Create an app**.
2. Grant Admin API scopes: `read_orders`, `write_orders`, `read_customers`.
3. Install the app, copy the Admin API access token (`shpat_...`), and set `SHOPIFY_SHOP_DOMAIN` and `SHOPIFY_ACCESS_TOKEN` in **Settings & Keys**.
4. Order lookups use Shopify GraphQL `orders(query: ...)`, and confirmed actions execute `refundCreate`, `orderCancel`, and `orderUpdate`.

### 2. AI Engine (OpenAI-Compatible or Local Ollama)
- **Cloud OpenAI-compatible:** Set `OPENAI_API_BASE` (e.g. `https://api.openai.com/v1`), `OPENAI_API_KEY`, and `OPENAI_MODEL`.
- **100% Local Free AI (Ollama):** Run `ollama pull llama3.1`, set `OPENAI_API_BASE=http://localhost:11434/v1`, `OPENAI_API_KEY=ollama`, and `OPENAI_MODEL=llama3.1`.
- Customize your brand voice, policy notes, and per-intent auto-send guardrails in **AI, Macros & Widget**.

### 3. Embeddable Live Chat Widget
Add one tag before `</body>` in your Shopify `theme.liquid`:
```html
<script src="https://your-helpdesk-host.example/widget.js" defer></script>
```

### 4. Meta Ad Comments & Instagram DMs
1. Create a Meta Developer app with **Webhooks**, **Instagram**, and **Messenger** products and request `pages_manage_engagement`, `pages_messaging`, and `instagram_manage_comments`.
2. Set `META_PAGE_ID`, `META_PAGE_ACCESS_TOKEN`, and `META_WEBHOOK_VERIFY_TOKEN`.
3. Point your webhook callback to `https://your-host/api/webhooks/meta` (the `GET` verification challenge is handled automatically).
4. Live hide/unhide calls `POST https://graph.facebook.com/v21.0/{comment-id}` with `is_hidden=true|false`, and replies call `POST /{comment-id}/comments`.

### 5. Email, WhatsApp & TikTok Webhooks
- **Email:** Forward inbound mail from Postmark, Mailgun, SendGrid Inbound Parse, or an automation bridge to `POST /api/webhooks/email`.
- **WhatsApp:** Forward Meta WhatsApp Cloud API inbound payloads to `POST /api/webhooks/whatsapp`.
- **TikTok:** Forward TikTok ad comment webhooks to `POST /api/webhooks/tiktok`.
- Set `WEBHOOK_SHARED_SECRET` to require `X-Webhook-Secret` on inbound webhook posts.

---

## Honest Limitations

- **Meta & TikTok platform gates:** Meta requires App Review for `pages_manage_engagement` / `instagram_manage_comments` on live business pages, and TikTok restricts live ad-comment hide/reply APIs to approved Business / Marketing API partners. Without live tokens, Open AI Helpdesk runs full local rule evaluation and audit logging in demo mode.
- **Email SMTP / IMAP outbound transport:** Inbound email webhook ingestion is built in; outbound replies are persisted in the thread and ready to be wired to your SMTP/Resend/Postmark relay if you want automated external email dispatch.
- **Deterministic fallback vs. live LLM:** Without `OPENAI_API_KEY` or a local Ollama endpoint, intent classification, sentiment, draft replies, and translation previews run through deterministic rules rather than a neural model.
- **Single-node DuckDB storage:** Designed as a fast, zero-ops self-hosted inbox for a brand or ops team on one host rather than a multi-region horizontally sharded cluster.

---

## Built for the AI Commerce Community

Support ops shouldn't eat your contribution margin. Inside the **[AI Commerce Community](https://ai-commerce-community.up.railway.app)**, 7–9 figure DTC brand owners and media buyers share open-source e-commerce infrastructure, AI creative engines, and operational playbooks.

👉 **[Join the AI Commerce Community →](https://ai-commerce-community.up.railway.app)**

---

---

## Unlock All 13+ Free E-Commerce Repos & Private AI Agent Skills

This tool is just **1 of 13+ open-source e-commerce SaaS replacements** built by the **[AI Commerce Community](https://ai-commerce-community.up.railway.app)** — covering Creative Analytics, 1st-Party Attribution, Store & Meta Ad Spy, GEO/SEO AI Search, AI Ad Ripper, Creator CRM, Landing Page Builder, MMM Budget Planner, Server-Side Tracking, AI Helpdesk, LTV Cohorts, AI Shopping Agent, and SMS Commerce.

Inside the **[AI Commerce Community](https://ai-commerce-community.up.railway.app)** you get:
- **Every free & member-only e-commerce repo** in one place (with `SKILL.md` agent setups for Claude Code, Antigravity & Cursor)
- **Private agentic ad-creation, AI B-roll, and one-shot creative workflows**
- **50%+ off frontier AI models** and 40+ 8- and 9-figure operators sharing what is working right now

👉 **[Join the AI Commerce Community for all our other repos →](https://ai-commerce-community.up.railway.app)**


## License & Attribution

MIT License — see [LICENSE](LICENSE).

Architecture and e-commerce helpdesk workflows were informed by open-source community projects including [`chatwoot/chatwoot`](https://github.com/chatwoot/chatwoot), [`abhinavxd/libredesk`](https://github.com/abhinavxd/libredesk), [`matiasbattocchia/open-bsp-api`](https://github.com/matiasbattocchia/open-bsp-api), [`Hiberius/commenthide-facebook-comment-moderation`](https://github.com/Hiberius/commenthide-facebook-comment-moderation), and [`anthropics/commerce-agents`](https://github.com/anthropics/commerce-agents). Open AI Helpdesk is an original MIT-licensed FastAPI + DuckDB + React implementation.
