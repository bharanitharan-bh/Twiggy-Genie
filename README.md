# Twiggy Genie

AI-powered food ordering system built with **React (Vite)**, **FastAPI**, **PostgreSQL (SQLAlchemy + Alembic)**, **MCP Python SDK**, and **Gemini API**.

## Architecture

- **Frontend (`frontend/`)**: React + Vite SPA with Login/Signup, Profile (lat/lng, diet, allergens, budget), Restaurant Search & Menu, Cart with Preview/Confirm, Live Order Tracking (SSE), Genie Chat (streaming replies + tool trace + Web Speech API voice + Hinglish), and Group Ordering via shared link.
- **Backend (`backend/app/`)**:
  - `main.py` & `routers/`: FastAPI REST + SSE endpoints (`/api/auth`, `/api/restaurants`, `/api/dishes`, `/api/cart`, `/api/orders`, `/api/groups`, `/api/agent/chat/stream`).
  - `commerce.py` & `guardrails.py`: Shared business logic and backend-enforced guardrails (diet `veg`/`nonveg`/`jain`, profile + chat allergens, budget caps, >₹2,000 second confirmation, closed-restaurant blocking, IST midnight-crossing `open_hours`, and untrusted restaurant description sanitization).
  - `order_simulator.py`: Async lifecycle simulator (`PLACED` → `ACCEPTED` → `PREPARING` → `OUT_FOR_DELIVERY` → `DELIVERED`).
  - `mcp_server.py`: FastMCP server exposing 11 typed tools (`get_profile`, `search_restaurants`, `search_dishes`, `get_menu`, `add_to_cart`, `update_cart_item`, `remove_from_cart`, `view_cart`, `preview_order`, `place_order`, `track_order`) with per-user JWT auth.
  - `agent.py`: Gemini agent using only MCP tools, enforcing a backend confirmation gate so `place_order` is blocked until the user confirms in a message sent after `preview_order`.
- **Database & Seed (`data/`, `backend/alembic/`, `backend/app/seed.py`)**: PostgreSQL schema seeded idempotently from `data/restaurants.json` (120 restaurants) and `data/dishes.json` (3,000 dishes, `spice_level` 0–5), preserving all original IDs.

## Setup & Running

1. Copy `.env.example` to `.env` and set your `GEMINI_API_KEY` and `JWT_SECRET`:
   ```bash
   cp .env.example .env
   ```
2. Start all services (PostgreSQL, FastAPI backend + Alembic + seed, MCP server, React frontend):
   ```bash
   docker compose up --build
   ```
   - Frontend: http://localhost:5173
   - Backend API / Docs: http://localhost:8000/docs
   - MCP Streamable HTTP: http://localhost:8001

## Running Tests

```bash
python -m pytest backend/tests -v
```

## MCP Client Configuration

### MCP Inspector
```bash
TWIGGY_AUTH_TOKEN="<your-jwt>" npx @modelcontextprotocol/inspector python -m app.mcp_server --transport stdio
```
(Run from `backend/` with `PYTHONPATH=.`.)

### Claude Desktop
See [`claude_desktop_config.example.json`](claude_desktop_config.example.json). Paste your JWT from `/api/auth/login` into `TWIGGY_AUTH_TOKEN`.

## Evals (M6)

Run all 40 intents from `data/intents.json` end-to-end (requires `GEMINI_API_KEY` in `.env`):
```bash
python evals/run_evals.py --limit 40
```

### Eval Results
Run against PostgreSQL using `gemini-3.5-flash-lite` (`docker exec twiggy_backend python /app/evals/run_evals.py --limit 25 --workers 1 --delay 4`):

| Metric | Value |
| :--- | :--- |
| Cases Evaluated | 25 |
| Task Success Rate | 100.0% |
| Constraint Violations | 0 |
| Average Tool Calls | 3.48 |
| Average Latency | 14,640.6 ms |
| Estimated Total Cost | $0.051069 |

Full per-case results are saved in `evals/results_latest.json`.
