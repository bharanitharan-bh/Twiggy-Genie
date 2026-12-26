# Twiggy Genie — Architecture

## Overview

Twiggy Genie consists of three cooperating services backed by PostgreSQL:

1. **Commerce & Agent API (`backend/app/main.py`)** — FastAPI REST + SSE server exposing authentication, eval token minting, restaurant/dish search, cart, order lifecycle simulator, group orders, and the Genie chat agent.
2. **Twiggy MCP Server (`backend/app/mcp_server.py`)** — FastMCP server exposing typed tools over Streamable HTTP (`/mcp`) and stdio. Accepts per-user JWT authentication via `Authorization: Bearer <token>` HTTP headers (extracted by `_BearerAuthASGIMiddleware` into a `contextvars.ContextVar`), optional `auth_token` parameter, or `TWIGGY_AUTH_TOKEN` env var.
3. **Genie Web App (`frontend/`)** — React (Vite) SPA with streaming chat, visible MCP tool-call trace, live order tracking (SSE), voice input/output (Web Speech API), and group ordering.

```mermaid
flowchart LR
    U[User / Browser] --> FE[React + Vite Frontend]
    EXT[Claude Desktop / Cursor / MCP Inspector] -->|Streamable HTTP /mcp + Bearer JWT| MCP[FastMCP Server :8001]
    FE -->|REST + SSE| API[FastAPI Backend :8000]
    API -->|Calls same MCP tools| MCP_MOD[app.mcp_server tool functions]
    API --> DB[(PostgreSQL 16)]
    MCP --> DB
    MCP_MOD --> COM[app.commerce + app.guardrails]
    API --> COM
    API --> GEM[Gemini API via google-genai]
```

## Key Design Decisions

### 1. Why `confirmation_id` Lives in Backend Code
LLMs can hallucinate confirmation or rush to call `place_order` in the same turn as `preview_order`. To prevent accidental or injected orders:
- `preview_order` creates an `OrderPreview` row in PostgreSQL with a SHA-256 `cart_hash` covering restaurant, sorted items, prices, total, and delivery address snapshot.
- Each preview expires in **10 minutes** and is **single-use** (`used = True` on commit).
- `place_order` fails if the confirmation ID is missing, belongs to another user, is expired, was already used, or if the cart or address changed.
- In `agent.py`, a turn-level confirmation gate (`preview_called_this_turn` + `user_confirmed_after_preview`) blocks `place_order` unless the user sent a clean confirmation message *after* the preview turn. Modifying phrases like `"yes, actually swap..."` are rejected by `MODIFY_OR_NEGATE_WORDS`.

### 2. Guardrails Enforced in Code (Not Just Prompt)
All safety rules live in `backend/app/guardrails.py` and `backend/app/commerce.py`:
- **Diet**: `veg` allows only `veg_type = "veg"` (no egg/nonveg); `eggetarian` allows `veg` and `egg`; `jain` requires `veg_type = "veg"` and `jain_friendly = true`.
- **Allergens**: Profile allergens + chat-extracted allergens are normalized via `ALLERGEN_ALIASES` and blocked at search, add-to-cart, preview, and place-order.
- **High-value orders (>₹2,000)**: Require a second explicit confirmation before `place_order` succeeds (and on group checkout).
- **Budget cap**: Chat-stated budgets and user `default_budget` are hard limits enforced on add, update, preview, and place-order.
- **Open hours & closed restaurants**: `is_open` and IST midnight-crossing `open_hours` (e.g. `18:00-02:00`) are enforced.
- **Prompt-injection hardening**: Restaurant descriptions are treated as untrusted data and sanitized via `sanitize_untrusted_text`.

### 3. Live Streaming (G1) & Order Tracking (G3)
- `POST /api/agent/chat/stream` emits SSE events live via an `asyncio.Queue` as each MCP tool starts (`tool_call`) and completes (`tool_result`), followed by response tokens and `done`.
- `GET /api/orders/{order_id}/stream` pushes order status transitions (`PLACED → ACCEPTED → PREPARING → OUT_FOR_DELIVERY → DELIVERED`) over SSE, stopping cleanly on `DELIVERED` or `CANCELLED`.

### 4. Automated Evaluation Contract
- `POST /api/eval/token` accepts `{"diet", "allergens", "city", "budget"}`, creates a fresh isolated user in PostgreSQL, and returns `{"token": "..."}` usable as the bearer token on `/mcp` and REST endpoints.
- `evals/run_evals.py` evaluates intents from `data/intents.json` end-to-end against fresh users and verifies confirmation gating, budget, allergens, diet, spice level, and ETA.
