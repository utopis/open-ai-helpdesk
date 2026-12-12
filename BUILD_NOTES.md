# Build Notes — Open AI Helpdesk

## Summary of What Was Built

Built **Open AI Helpdesk** ("Free AI Helpdesk") from scratch inside `/workspace/standalone-repos-wave2/open-ai-helpdesk` using Python 3.13 + FastAPI + DuckDB (`app/`) and Vite + React + TypeScript + Tailwind CSS + Recharts (`web/`), served as a single app on port `8110`.

### Backend (`app/`)
- `app/config.py`: `.env` loader/saver, secret masking (`shp••••••cdef`), newline/control-char/shell-injection rejection, domain/URL/integer validation, and live-vs-demo integration status reporting.
- `app/db.py`: Thread-safe DuckDB (`RLock`-guarded) persistence layer with tables for `tickets`, `messages`, `demo_orders`, `order_action_logs`, `macros`, `ai_config`, `ad_comments`, `moderation_rules`, and `moderation_audit_logs`, plus SLA & AI deflection analytics computation.
- `app/seed.py`: Deterministic, clearly-labeled demo dataset (`is_demo = True`) covering all 7 channels (`email`, `live_chat`, `whatsapp`, `instagram_dm`, `fb_ad_comment`, `ig_ad_comment`, `tiktok_ad_comment`), multilingual tickets (English, Spanish, French), demo Shopify orders with tracking & addresses, saved macros, moderation rules, and ad comments.
- `app/ai_engine.py`: Intent classification (`wismo`, `return`, `exchange`, `refund`, `product_question`, `complaint`, `spam`, `general`), sentiment detection, language detection & auto-translate, OpenAI-compatible `/chat/completions` client (including local Ollama), deterministic rules-based fallback, and `{{variable}}` macro renderer.
- `app/shopify_client.py`: Shopify Admin GraphQL live client (`orders`, `refundCreate`, `orderCancel`, `orderUpdate`) when `SHOPIFY_SHOP_DOMAIN` + `SHOPIFY_ACCESS_TOKEN` are set, with clearly-labeled local demo order mutations and audit logging otherwise.
- `app/moderation.py`: Configurable ad-comment rule engine (`keyword`, `regex`, `link_domain` → `auto_hide`, `auto_reply`, `flag`), manual moderation actions (`approve`, `hide`, `unhide`, `reply`), audit logging, and Meta Graph API live hide/reply wiring (`POST /{comment_id}`, `POST /{comment_id}/comments`).
- `app/widget.py`: Self-contained zero-dependency live chat widget served at `/widget.js` posting to `/api/webhooks/live-chat` and polling `/api/widget/thread/{ticket_id}`.
- `app/main.py`: FastAPI REST API, webhook endpoints, CSV export endpoints, exception handlers guaranteeing 4xx on bad input (never 500), and SPA static serving from `web/dist`.

### Frontend (`web/`)
- Obsidian dark-mode theme (`#09090b` canvas, `#111114` surface, `#18181d` elevated, subtle borders, `#6366f1` accent) with persistent light-mode toggle (`localStorage.helpdesk_theme`) and anti-flash init script in `web/index.html`.
- Responsive desktop sidebar + mobile sticky top bar & slide-over drawer (`web/src/components/Sidebar.tsx`), clear `DEMO DATA` / `LIVE MODE` badge, and footer CTA linking `https://ai-commerce-community.up.railway.app`.
- Pages:
  - `InboxPage.tsx`: Unified 3-pane omnichannel inbox, filters, search, threaded messages with translation previews, AI draft suggestion approval/regeneration, macro insertion, internal notes, new ticket modal, and embedded `ShopifyOrderSidebar.tsx` (with `ConfirmDialog.tsx` guard on Refund / Cancel / Edit Address and logged audit trail).
  - `ModerationPage.tsx`: Ad-comment moderation queue, inline approve/hide/unhide/reply controls, rule CRUD, inbound ad-comment simulator, and audit log table.
  - `AnalyticsPage.tsx`: SLA & AI deflection KPI cards, 4 Recharts charts (Volume by Channel, Volume by Intent, Daily Volume & AI Deflection, First-Response Time vs SLA Target by Priority), date window switcher, and CSV export links.
  - `MacrosAiPage.tsx`: Brand voice & policy settings, per-intent auto-send toggles, saved reply macro CRUD, embeddable `/widget.js` snippet + live chat webhook tester, and translation sandbox.
  - `SettingsPage.tsx`: Integration readiness cards, grouped masked `.env` editor, and confirmed demo data reset.

### Deployment & Docs
- `start.sh` (executable), `Dockerfile`, `docker-compose.yml`, `.env.example`, `.gitignore`, `.dockerignore`, `.python-version`, `pyproject.toml`, `uv.lock`, `LICENSE` (MIT), and `README.md`.

---

## API Routes Implemented

- **Health & Widget**
  - `GET /api/health`
  - `GET /widget.js`
  - `GET /api/widget/thread/{ticket_id}`
- **Unified Inbox**
  - `GET /api/tickets`
  - `POST /api/tickets`
  - `GET /api/tickets/{ticket_id}`
  - `PATCH /api/tickets/{ticket_id}`
  - `DELETE /api/tickets/{ticket_id}`
  - `POST /api/tickets/{ticket_id}/messages`
  - `POST /api/tickets/{ticket_id}/ai-draft`
  - `POST /api/tickets/{ticket_id}/approve-draft`
- **Shopify Sidebar & Order Actions**
  - `GET /api/tickets/{ticket_id}/shopify`
  - `POST /api/shopify/orders/{order_id:path}/action`
  - `GET /api/shopify/audit-logs`
- **Inbound Webhooks**
  - `POST /api/webhooks/email`
  - `POST /api/webhooks/whatsapp`
  - `GET /api/webhooks/meta`
  - `POST /api/webhooks/meta`
  - `POST /api/webhooks/tiktok`
  - `POST /api/webhooks/live-chat`
- **AI Config, Translation & Macros**
  - `GET /api/ai/config`
  - `PUT /api/ai/config`
  - `POST /api/ai/translate`
  - `GET /api/macros`
  - `POST /api/macros`
  - `PATCH /api/macros/{macro_id}`
  - `DELETE /api/macros/{macro_id}`
  - `POST /api/macros/{macro_id}/render`
- **Ad-Comment Moderation**
  - `GET /api/moderation/comments`
  - `POST /api/moderation/comments`
  - `POST /api/moderation/comments/{comment_id}/action`
  - `POST /api/moderation/run-rules`
  - `GET /api/moderation/rules`
  - `POST /api/moderation/rules`
  - `PATCH /api/moderation/rules/{rule_id}`
  - `DELETE /api/moderation/rules/{rule_id}`
  - `GET /api/moderation/audit-logs`
- **Analytics, Exports, Settings & Demo Reset**
  - `GET /api/analytics`
  - `GET /api/exports/tickets.csv`
  - `GET /api/exports/analytics.csv`
  - `GET /api/exports/moderation.csv`
  - `GET /api/settings`
  - `POST /api/settings`
  - `POST /api/demo/reset`
- **SPA Fallback**
  - `GET /{full_path:path}` (returns 404 for unknown `/api/*` paths, serves `web/dist` files or `index.html`)

---

## Fixes Caught During Verification

- Fixed `RequestValidationError` handler in `app/main.py`: Pydantic v2 includes raw `ValueError` instances in `ctx["error"]` for custom field validators, which raised `TypeError: Object of type ValueError is not JSON serializable` on invalid regex/email/blank-field submissions. Sanitized `ctx` values to strings and encoded with `fastapi.encoders.jsonable_encoder` so all validation failures cleanly return HTTP `422`.

---

## Final Observed Test & Build Results

1. **Backend test suite (`uv run pytest -q`, Python 3.13.5):**
   - Result: `14 passed, 1 warning in 2.95s` (exit code `0`)
2. **Frontend install, build, and typecheck (`cd web && npm install && npm run build && npx tsc --noEmit`):**
   - `npm install`: `up to date, audited 173 packages`, `found 0 vulnerabilities`
   - `npm run build` (`tsc -b && vite build`): `2003 modules transformed`, `dist/index.html 1.06 kB`, `dist/assets/index-Dryf4yYk.css 23.62 kB`, `dist/assets/index-Ch8Q1cfJ.js 661.42 kB`, `built in 2.40s` (exit code `0`)
   - `npx tsc --noEmit`: passed with 0 errors (exit code `0`)
3. **Live server smoke test via `./start.sh` on port `8110`:**
   - First boot created `.env` from `.env.example`, synced dependencies, seeded DuckDB demo data, and started uvicorn on `http://0.0.0.0:8110`.
   - Duplicate `./start.sh` while running exited with code `1` and message: `Error: Port 8110 is already in use.`
   - Executed 65 `curl` checks across all GET/POST/PATCH/PUT/DELETE routes, CSV exports, `/widget.js`, SPA routes, and bad-input 4xx assertions: `ALL_CURL_CHECKS_PASSED` (0 HTTP 500 responses).
4. **Server cleanup check:**
   - Stopped the server and confirmed port `8110` binds freely (`PORT_8110_FREE`).
