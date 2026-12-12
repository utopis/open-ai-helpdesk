# CLAUDE.md — Open AI Helpdesk

This repository is **Open AI Helpdesk**, a self-hosted omnichannel e-commerce support desk, Shopify order sidebar, AI triage/draft engine, and ad-comment moderation tool (FastAPI + DuckDB + React).

## Agent Instructions

1. **Read [`SKILL.md`](./SKILL.md) first** — it documents every live REST endpoint, `.env` key, webhook, and operator workflow.
2. **Start the app** by running `./start.sh` from the repo root (default port `8110`; override with `PORT=8111 ./start.sh`).
3. **Verify health** by checking `GET http://localhost:8110/api/health` returns `"status": "ok"`.
4. **Automate via the local REST API** (`http://localhost:8110/api/*`):
   - Save Shopify, OpenAI/Ollama, Meta, WhatsApp, and webhook settings (`POST /api/settings`).
   - Configure AI brand voice & auto-send rules (`PUT /api/ai/config`) and reply macros (`POST /api/macros`).
   - Triage tickets (`GET /api/tickets`, `POST /api/tickets/{id}/ai-draft`, `POST /api/tickets/{id}/approve-draft`), inspect Shopify orders (`GET /api/tickets/{id}/shopify`), and manage ad-comment rules (`POST /api/moderation/rules`, `POST /api/moderation/run-rules`).
5. **Never commit `.env` or `data/*.duckdb*`** — keep all API tokens and local DuckDB files out of git.
