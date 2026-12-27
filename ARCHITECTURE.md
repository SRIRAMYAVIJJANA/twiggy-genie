# Twiggy Genie — Architecture

## System overview

React + Vite is the browser client. It calls the FastAPI REST API for authentication, profile, browsing, recommendations, conversation, and explicit checkout approval. It connects separately to an authenticated MCP Streamable HTTP server for restaurant, menu, cart, and order tools. Both backend services use PostgreSQL. Recommendation logic combines structured SQL filtering with local ONNX/FAISS semantic retrieval. User intent and preference extraction currently use local Python logic.

```mermaid
flowchart LR
 U[User] --> FE[React + Vite]
 FE -->|REST| API[FastAPI]
 FE -->|MCP Streamable HTTP| MCP[MCP server]
 API --> DB[(PostgreSQL / Neon)]
 MCP --> DB
 API --> NLP[Local intent parser]
 API --> REC[Recommendation pipeline]
 REC --> CAT[Restaurant and dish catalog]
 REC --> SEM[ONNX / FAISS]
```

## Conversation flow

```mermaid
sequenceDiagram
 actor User
 participant UI as React
 participant API as FastAPI /ask
 participant NLP as Local parser
 participant REC as Recommendation pipeline
 participant DB as PostgreSQL and semantic index
 User->>UI: Food request in natural language
 UI->>API: POST /ask + conversation history + optional coordinates
 API->>NLP: Extract food intent and constraints
 NLP-->>API: Diet, allergens, budget, city, ETA limit, intent
 API->>REC: Filter and rank candidates
 REC->>DB: Structured filtering and semantic retrieval
 DB-->>REC: Candidate restaurants and dishes
 REC-->>API: Recommendations
 API-->>UI: Response and recommendation data
 UI-->>User: Results or clarification
```

Allergen restrictions are hard exclusions in recommendation filtering. When an allergen restriction is active, records with unknown allergen information are not treated as safe. This does not guarantee protection from kitchen cross-contact. Delivery-time filtering currently estimates preparation time plus straight-line travel at an assumed 20 km/h; it is not road routing, live traffic, or a delivery guarantee.

## Checkout and confirmation

```mermaid
sequenceDiagram
 actor User
 participant UI as React
 participant API as FastAPI
 participant MCP as MCP server
 participant DB as PostgreSQL
 UI->>MCP: preview_order()
 MCP->>DB: Validate cart, ownership, restrictions, restaurant availability
 MCP->>DB: Store cart snapshot and expiring confirmation ID
 MCP-->>UI: Itemized preview, total, confirmation ID
 UI-->>User: Show preview and request explicit confirmation
 User->>UI: Confirms
 UI->>API: POST /api/orders/{confirmation_id}/approve
 API->>DB: Record approval
 UI->>MCP: place_order(confirmation_id)
 MCP->>DB: Revalidate approval, snapshot, cart, restrictions and total
 MCP->>DB: Create order/items and consume approval
 MCP-->>UI: Order result
```

The confirmation ID is generated dynamically by preview_order, not hardcoded. It is bound to the user and cart snapshot, expires after five minutes, and is single-use. A separate human-approval record is required before place_order succeeds. Cart changes, expired or missing approval, closed restaurants, and restriction failures block placement. Orders above ₹2,000 require an additional confirmation flag.

## Logical data model

This is a logical view based on checked-in SQLAlchemy models, migrations, and backend query usage. It is not a replacement for introspecting the live database schema.

```mermaid
erDiagram
 MCP_USERS ||--o| MCP_USER_PROFILES : has
 MCP_USERS ||--o{ MCP_REFRESH_TOKENS : owns
 MCP_USER_PROFILES ||--o{ MCP_AUTH_TOKENS : owns
 RESTAURANTS ||--o{ DISHES : offers
 MCP_USERS ||--o{ CARTS : owns
 CARTS ||--o{ CART_ITEMS : contains
 DISHES ||--o{ CART_ITEMS : selected
 MCP_USERS ||--o{ ORDERS : places
 ORDERS ||--o{ ORDER_ITEMS : contains
 MCP_USER_PROFILES ||--o{ MCP_ORDER_CONFIRMATIONS : confirms
 MCP_USER_PROFILES ||--o{ MCP_ORDER_APPROVALS : approves
 CARTS ||--o{ MCP_ORDER_CONFIRMATIONS : previewed
 CARTS ||--o{ MCP_ORDER_APPROVALS : approved
 MCP_USERS { string user_id PK; string email; string password_hash; boolean is_active }
 MCP_USER_PROFILES { string user_id PK; string diet; jsonb allergens; string city; numeric budget; string address }
 MCP_REFRESH_TOKENS { string token_hash PK; string user_id FK; timestamp expires_at; timestamp revoked_at }
 MCP_AUTH_TOKENS { string token_hash PK; string user_id FK; timestamp expires_at; timestamp revoked_at }
 RESTAURANTS { string id PK; string name; string city; string cuisine; float lat; float lng; float rating; boolean is_open }
 DISHES { string id PK; string restaurant_id FK; string name; string veg_type; boolean jain_friendly; int spice_level; array allergens; float price; int prep_minutes }
 CARTS { int id PK; string user_id FK }
 CART_ITEMS { int cart_id FK; string dish_id FK; int quantity }
 ORDERS { int id PK; string user_id FK; numeric total_amount; string status }
 ORDER_ITEMS { int order_id FK; string dish_id; string dish_name; int quantity; numeric price; numeric subtotal }
 MCP_ORDER_CONFIRMATIONS { uuid confirmation_id PK; string user_id FK; int cart_id FK; jsonb cart_snapshot; int total_amount; timestamp expires_at; timestamp used_at }
 MCP_ORDER_APPROVALS { string confirmation_id PK; string user_id FK; int cart_id FK; jsonb cart_snapshot; numeric total_amount; boolean extra_confirmed; timestamp expires_at; timestamp consumed_at }
```

Profile, access-token, order-confirmation, and approval structures are represented in checked-in migrations. Account/refresh-token and core commerce tables are referenced by backend queries. Confirm exact deployed columns and constraints against the database before schema changes.

## REST API

Defined in backend/main.py:

| Method | Endpoint | Purpose |
|---|---|---|
| GET | / | Health/welcome |
| GET | /restaurants | Restaurant listing; optional city |
| GET | /restaurants/nearby | Nearby lookup from coordinates |
| GET | /restaurants/{restaurant_id}/menu | Menu |
| GET | /dishes/{dish_id} | Dish details |
| GET | /recommendations | Structured recommendations |
| POST | /ask | Conversational request and recommendations |
| POST | /api/auth/register | Account creation |
| POST | /api/auth/login | Login |
| POST | /api/auth/refresh | Refresh-token rotation |
| POST | /api/auth/logout | Revoke authenticated access token and supplied refresh token |
| GET / PUT | /api/profile | Read / save profile |
| POST | /cart/add | REST cart add |
| GET | /cart/{user_id} | Own cart |
| PUT / DELETE | /cart/{user_id}/{dish_id} | Update / remove cart item |
| GET | /orders/{user_id} | Own order history |
| POST | /orders/{user_id} | Disabled; HTTP 410 |
| POST | /api/orders/{confirmation_id}/approve | Record explicit approval |
| POST | /api/eval/token | Evaluation identity; disabled unless enabled |

Protected routes require bearer authentication. The running FastAPI OpenAPI page at /docs contains detailed schemas.

## MCP tools

The authenticated MCP server uses Streamable HTTP and exposes:

| Tool | Arguments | Purpose |
|---|---|---|
| ping | none | Check connection and identity |
| search_restaurants | city?, cuisine?, min_rating?, max_price_band?, open_only=true | Search restaurants |
| get_menu | restaurant_id | Retrieve menu |
| add_to_cart | dish_id, quantity=1 | Add item to own cart |
| view_cart | none | Read own cart |
| set_cart_item_quantity | dish_id, quantity | Set quantity; zero removes |
| preview_order | none | Validate cart and create expiring preview |
| place_order | confirmation_id | Place only after separate approval |
| track_order | order_id | Track own order |
| cancel_order | order_id | Cancel eligible own order |

The MCP token verifier hashes the bearer token and checks its stored record, expiry, and revocation state.

## Security

- Passwords use scrypt hashes.
- Access and refresh tokens are stored as SHA-256 hashes; refresh tokens rotate.
- Authenticated operations derive user identity from a verified token, not a browser-supplied user ID.
- Cart and order queries are scoped to the authenticated user.
- Preview and placement revalidate restrictions, availability, cart identity, snapshot, and total.
- Restaurant and dish descriptions are untrusted data, never system instructions.
- Browser location is optional and permission-based; latitude/longitude are not stored in the profile schema.
- The evaluation-token route is disabled unless ENABLE_EVAL_TOKEN=true.

## Trade-offs and known limitations

| Decision | Benefit | Limitation |
|---|---|---|
| Local intent extraction | No hosted LLM call in the current request path | Rule-based parsing can miss phrasing and ambiguity |
| Structured filters before semantic ranking | Dietary, allergen, city, and budget rules apply before ranking | Depends on catalog metadata quality |
| Per-user MCP tools | User-scoped cart and order operations | Requires valid token and live MCP session |
| Separate preview and approval | Prevents unreviewed/stale cart from being placed | More state and expiry handling |
| Cart-snapshot confirmation | Detects changes after review | User must preview again after changes |
| Straight-line ETA | Simple location-aware estimate | Not road routing or live traffic |

## Evaluation status and next steps

The current intent evaluator exercises REST POST /ask, not full MCP checkout. An earlier 40-scenario run recorded 18 task successes (45%), 33/55 evaluated assertions passing (60%), and 20 assertions not evaluated. API calls are not MCP tool-call counts. A separate manual regression for noun-first peanut-allergy wording passed for its tested input; it does not prove all allergen cases or cross-contact safety.

Next work:
1. Build isolated end-to-end tests for registration, login, profile, MCP cart, preview, approval, placement, tracking and cancellation.
2. Add adversarial tests for allergen wording, unknown allergen data, prompt injection, cross-user access, and cart mutation after preview.
3. Improve clarification behavior for vague requests and missing location.
4. Replace straight-line ETA with road-network routing if precise estimates are required.
5. Implement an order-status simulator only if automatic status progression is in scope.
6. Verify deployment health, logout behavior, and user flows in a fresh browser session.

## AI assistance disclosure

ChatGPT assistance was used for debugging, implementation review, documentation, and evaluation interpretation. The current request-understanding path uses local Python logic and local semantic retrieval rather than a hosted generative-LLM API for each request. The project owner is responsible for reviewing and understanding the code and validating changes before submission.
