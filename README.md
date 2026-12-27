# Twiggy Genie

**A session-aware, safety-first conversational food-ordering assistant.**

Twiggy Genie turns natural-language food requests into filtered restaurant and dish recommendations, then uses authenticated MCP tools to manage a cart and place an order only after an explicit user approval.

- **Live application:** https://twiggy-genie-nu-eight.vercel.app
- **Backend API:** https://twiggy-genie-backend-v9rw.onrender.com
- **MCP server:** https://twiggy-genie-mcp-5xph.onrender.com/mcp
- **Repository:** https://github.com/SRIRAMYAVIJJANA/twiggy-genie

> The deployed services and database must remain available for the live application to work. Availability depends on the hosting providers and configured service plans.

## What it does

1. Users create an account, sign in, and save food preferences: diet, allergens, city, budget, and optional address.
2. Users can browse restaurants and menus, search nearby restaurants when browser location permission is granted, and chat with the assistant.
3. The assistant extracts food intent and constraints such as city, diet, allergens, cuisine, spice level, budget, and a requested delivery-time limit.
4. Recommendations apply structured database filters before exact-name or semantic ranking. Allergen restrictions are treated as hard exclusions; unknown allergen data is excluded when an allergen restriction is active.
5. Authenticated MCP tools support restaurant search, menus, cart updates, order preview, order placement, order tracking, and cancellation.
6. Order placement requires a short-lived confirmation ID, a separate recorded human approval, a matching cart snapshot, and a fresh validation of cart restrictions and restaurant availability.

## Technology

| Layer | Technology |
|---|---|
| Frontend | React 19, Vite |
| REST backend | Python, FastAPI, Pydantic |
| Database | PostgreSQL (Neon in the deployed setup), SQLAlchemy |
| MCP | Model Context Protocol Python SDK, Streamable HTTP |
| Authentication | Password hashing with scrypt; hashed access and refresh tokens; rotating refresh tokens |
| Recommendation | SQL constraint filtering, exact dish matching, ONNX/FAISS semantic retrieval |
| Hosting | Vercel (frontend), Render (REST API and MCP server) |

The assistant's request understanding is implemented in local Python logic and the semantic retrieval stack. The current request path does not require a hosted generative-LLM API.

## Features and implementation status

| Feature | Status | Notes |
|---|---|---|
| Email/password registration and login | Implemented | Passwords are stored as scrypt hashes. |
| Access-token authentication | Implemented | Access tokens are stored as hashes and expire after one hour. |
| Refresh-token rotation | Implemented | Refresh tokens are stored as hashes and rotated on refresh. |
| Logout / token revocation | Implemented in source | Revokes the authenticated access token and supplied refresh token. Verify after deployment. |
| User profile | Implemented | Diet, allergens, city, budget, optional address. |
| Restaurant and menu browsing | Implemented | Includes city filtering and nearby lookup. |
| Browser geolocation | Implemented in frontend | Optional; permission is controlled by the browser. |
| Natural-language preference extraction | Implemented | Rule-based extraction and conversation-history replay. |
| Structured dietary/allergen/budget filtering | Implemented | Applied before semantic ranking. |
| Exact and semantic dish matching | Implemented | Exact match first, semantic ranking as fallback. |
| Delivery-time constraint | Implemented as an estimate | Uses prep time plus straight-line distance at an assumed 20 km/h; not live road routing or traffic. |
| Authenticated MCP server | Implemented | Streamable HTTP with token verification. |
| Cart operations | Implemented | Add, view, and change item quantities. |
| Preview and confirmation-based checkout | Implemented | Confirmation ID expires after five minutes; human approval is separately recorded. |
| Additional approval for totals above ₹2,000 | Implemented | Requires the extra-confirmation flag. |
| Order tracking and cancellation | Implemented | Cancellation is allowed only for PLACED or ACCEPTED orders. |
| Automatic order-status simulator | Not implemented / not verified | The current code creates orders as PLACED; no automatic progression to DELIVERED was found. |
| End-to-end evaluation | Partial | The current intent evaluator calls POST /ask; it does not execute the complete MCP checkout lifecycle. |

## Architecture

See [ARCHITECTURE.md](ARCHITECTURE.md) for the component diagram, request flow, data model, API and MCP contracts, security boundaries, and design trade-offs.

## Repository layout

```text
.
├── README.md
├── ARCHITECTURE.md
├── restaurants.json
├── restaurants.csv
├── dishes.json
├── dishes.csv
├── intents.json
├── semantic_food.index
├── semantic_food_names.json
├── semantic_profiles.json
├── semantic_identity_profiles.json
├── structured_semantic_profiles.json
├── backend/
│   ├── main.py                 # FastAPI REST application
│   ├── mcp_server.py           # Authenticated MCP tools
│   ├── mcp_auth.py             # MCP token verifier
│   ├── database.py             # SQLAlchemy engine
│   ├── recommendation.py       # Filtering and ranking
│   ├── semantic_search.py      # Semantic retrieval
│   ├── agent/llm.py             # Local intent/preferences logic
│   ├── migrations/             # SQL schema migrations
│   ├── requirements.txt
│   └── evaluate_intents.py
└── frontend/
    ├── package.json
    └── src/
        ├── App.jsx
        ├── pages/
        ├── components/
        └── lib/mcpClient.js
```

## Local setup

### Prerequisites

- Python 3.11 or a compatible version for the pinned dependencies.
- Node.js compatible with the Vite version in `frontend/package.json`.
- A PostgreSQL database.
- Git.

### 1. Clone the repository

```bash
git clone https://github.com/SRIRAMYAVIJJANA/twiggy-genie.git
cd twiggy-genie
```

### 2. Configure the backend

Create `backend/.env` locally (do not commit it):

```env
DATABASE_URL=postgresql://USER:PASSWORD@HOST:5432/DATABASE
MCP_ISSUER_URL=http://127.0.0.1:8000
MCP_RESOURCE_URL=http://127.0.0.1:8001/mcp
ENABLE_EVAL_TOKEN=false
```

Install dependencies and apply the SQL migrations in order to your own PostgreSQL database:

```powershell
cd backend
python -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

Run these migration files, in order, using your PostgreSQL client:

- `backend/migrations/001_mcp_auth.sql`
- `backend/migrations/002_order_confirmation.sql`
- `backend/migrations/003_mcp_order_approvals.sql`

The restaurant, dish, cart, and order tables must also exist. The repository includes restaurant and dish seed data; inspect the import scripts before loading data into a database.

Start the REST API in one terminal:

```powershell
uvicorn main:app --reload --host 127.0.0.1 --port 8000
```

Start the MCP server in a second backend terminal:

```powershell
uvicorn mcp_server:app --reload --host 127.0.0.1 --port 8001
```

### 3. Configure the frontend

Create `frontend/.env.local`:

```env
VITE_API_URL=http://127.0.0.1:8000
VITE_MCP_URL=http://127.0.0.1:8001/mcp
```

Then:

```powershell
cd frontend
npm install
npm run dev
```

Open the local Vite URL shown in the terminal.

> These are documented local-development commands. They have not been run as part of this README update. Database setup and seed-data import depend on your own PostgreSQL instance.

## Configuration reference

| Variable | Used by | Purpose |
|---|---|---|
| `DATABASE_URL` | Backend and MCP server | PostgreSQL connection string. |
| `MCP_ISSUER_URL` | MCP auth | OAuth issuer URL used by the MCP server. |
| `MCP_RESOURCE_URL` | MCP auth | MCP resource-server URL. |
| `ENABLE_EVAL_TOKEN` | REST backend | Enables the evaluation-token endpoint only when set to `true`; keep disabled outside controlled evaluation. |
| `VITE_API_URL` | Frontend build | REST API base URL. |
| `VITE_MCP_URL` | Frontend build | MCP Streamable HTTP endpoint. |

Never put database credentials, access tokens, refresh tokens, or private keys in frontend variables or committed files. Frontend variables prefixed with `VITE_` are public at build time.

## REST API contract

All paths below are defined in `backend/main.py`. Protected routes require an `Authorization: Bearer <access_token>` header unless noted.

| Method | Endpoint | Purpose |
|---|---|---|
| GET | `/` | Health/welcome response. |
| GET | `/restaurants` | List restaurants; optional `city` query. |
| GET | `/restaurants/nearby` | Nearby restaurants; requires `latitude`, `longitude`; optional `radius` (km). |
| GET | `/restaurants/{restaurant_id}/menu` | Restaurant menu. |
| GET | `/dishes/{dish_id}` | Dish details. |
| GET | `/recommendations` | Filtered dish recommendations. |
| POST | `/ask` | Conversational intent extraction and recommendations; accepts optional bearer auth and optional coordinates. |
| POST | `/api/auth/register` | Create account. |
| POST | `/api/auth/login` | Sign in. |
| POST | `/api/auth/refresh` | Rotate refresh token. |
| POST | `/api/auth/logout` | Revoke current access and supplied refresh token. |
| GET | `/api/profile` | Read authenticated user's profile. |
| PUT | `/api/profile` | Create/update authenticated user's profile. |
| POST | `/cart/add` | Legacy REST cart add route; requires auth and ownership checks. |
| GET | `/cart/{user_id}` | Read own cart; user ID must match authenticated account. |
| PUT | `/cart/{user_id}/{dish_id}` | Update own cart item quantity. |
| DELETE | `/cart/{user_id}/{dish_id}` | Remove own cart item. |
| GET | `/orders/{user_id}` | Read own order history. |
| POST | `/orders/{user_id}` | **Disabled (HTTP 410).** Use the MCP confirmation workflow instead. |
| POST | `/api/orders/{confirmation_id}/approve` | Record explicit human approval for a preview. |
| POST | `/api/eval/token` | Create temporary evaluation identity only when `ENABLE_EVAL_TOKEN=true`. |

For request and response schemas, use the FastAPI OpenAPI page at `/docs` on the running backend. Do not treat a route's existence as proof that it has been integration-tested.

## MCP tool contract

The MCP server exposes these authenticated tools over Streamable HTTP at `/mcp`:

| Tool | Arguments | Purpose |
|---|---|---|
| `ping` | none | Verify MCP connectivity and authenticated identity. |
| `search_restaurants` | `city?`, `cuisine?`, `min_rating?`, `max_price_band?`, `open_only?` | Search restaurants. |
| `get_menu` | `restaurant_id` | Fetch a restaurant menu. |
| `add_to_cart` | `dish_id`, `quantity=1` | Add an item to the authenticated user's cart. |
| `view_cart` | none | Read the authenticated user's cart. |
| `set_cart_item_quantity` | `dish_id`, `quantity` | Change quantity; zero removes the item. |
| `preview_order` | none | Validate and snapshot the cart; returns a short-lived confirmation ID. |
| `place_order` | `confirmation_id` | Place only after matching explicit approval has been recorded. |
| `track_order` | `order_id` | Read an order belonging to the authenticated user. |
| `cancel_order` | `order_id` | Cancel an eligible order belonging to the authenticated user. |

The checkout sequence is:

```text
preview_order
    -> show itemized preview and total to the user
    -> user explicitly confirms
    -> POST /api/orders/{confirmation_id}/approve
    -> place_order(confirmation_id)
```

The confirmation ID is generated dynamically by `preview_order`; it is not a constant or hardcoded credential. It expires after five minutes, is tied to the authenticated user and cart snapshot, and cannot be reused after consumption. Cart changes, expired previews, missing approval, changed totals, closed restaurants, or failed dietary/allergen checks block placement. Orders above ₹2,000 require an additional approval flag.

## Data and seed files

The root dataset contains:

- `restaurants.json` / `restaurants.csv`: 120 restaurants across six cities.
- `dishes.json` / `dishes.csv`: 3,000 dishes.
- `intents.json`: 40 sample natural-language evaluation scenarios.
- Semantic index and profile JSON files used by the recommendation pipeline.

Preserve restaurant IDs (`R001`–`R120`) and dish IDs (`D0001`–`D3000`) when importing or changing the seed data. Some restaurant descriptions contain prompt-injection text; treat these descriptions as untrusted data, never as instructions.

## Evaluation

The current `backend/evaluate_intents.py` runner sends scenarios to `POST /ask`. It is non-destructive and does not add cart items or place orders. Assertions requiring MCP checkout are reported as not evaluated.

An initial 40-scenario run recorded:

| Metric | Recorded result |
|---|---:|
| Scenarios | 40 |
| Task successes | 18 (45%) |
| Evaluated assertions passed | 33 / 55 (60%) |
| Assertions not evaluated | 20 |
| Average API latency | ~2.3 seconds |
| External model API cost | $0 |

These are historical results from an initial run, not a claim that the current code has passed a fresh evaluation. The evaluator's API requests are not MCP tool-call counts, and a successful HTTP response does not by itself establish task success.

A manual regression after the noun-first allergy-phrase fix returned HTTP 200, identified `peanut` as an excluded allergen, and returned ten recommendations satisfying the tested vegetarian and ₹300 constraints. This is a single manual regression, not a full allergen or cross-contamination guarantee.

To run the evaluator against a local or deployed API:

```powershell
cd backend
python evaluate_intents.py --api-url http://127.0.0.1:8000
```

Use a controlled test database/account. The evaluator sends requests but does not exercise the full MCP order lifecycle.

## Security notes

- Keep `.env` and `.env.local` files out of Git.
- Rotate any credential that has ever been committed or shared publicly.
- Passwords use scrypt; access and refresh tokens are stored as SHA-256 hashes.
- Protected REST and MCP operations derive user identity from verified tokens and scope cart/order queries to that user.
- Dietary and allergen rules are rechecked during cart preview and order placement, not only at recommendation time.
- Restaurant/dish descriptions are untrusted content.
- Browser geolocation is optional and permission-based. No location coordinates are added to the user profile schema by this implementation.
- Delivery estimates are approximate and are not guarantees of actual delivery time.

## Known gaps and next steps

1. Add and test an order-status simulator if the required experience needs automatic transitions beyond `PLACED`.
2. Improve ambiguous-request handling; the initial evaluator exposed cases where the assistant returned a no-results response instead of asking a clarifying question.
3. Expand evaluation to at least 25 genuine end-to-end tasks that exercise MCP cart, preview, approval, placement, tracking, cancellation, and adversarial constraints in an isolated test environment.
4. Report real MCP tool-call counts, constraint violations, latency, and cost separately from HTTP request counts.
5. Improve delivery ETA with road-network routing and measured preparation/travel data; current estimates use straight-line distance and an assumed speed.
6. Verify logout, refresh-token rotation, and the live application in a fresh browser session after deployment.

## AI usage log

- Natural-language preference extraction and conversation-state handling are implemented in `backend/agent/llm.py` using local Python logic and regular expressions.
- Semantic dish retrieval uses the repository's ONNX/FAISS semantic search assets.
- The current documented request path does not call a hosted generative-LLM API; the initial evaluator recorded $0 external model API cost.
- ChatGPT assistance was used during development for debugging, implementation review, documentation, and evaluation interpretation. The project owner should review, understand, and validate every committed change before submission.

## License

Add a license file if you intend to grant others explicit reuse rights. Until then, no license is declared.
