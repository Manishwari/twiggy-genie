# Architecture

```text
Browser -> Streamlit Genie -> official MCP client -> FastAPI /mcp
Other MCP assistants -----------------------------> FastAPI /mcp
Swagger / REST -----------------------------------> FastAPI routers
                                                       |
                                                  Commerce services
                                           auth / search / cart / preview
                                                / orders / simulator
                                                       |
                                       guarded SQLAlchemy async persistence
                                  SQLite (local and Render) / PostgreSQL (supported)

## Modules

| Path | Responsibility |
|---|---|
| app/config.py, database.py, dependencies.py | Environment, DB sessions, JWT identity |
| app/models, schemas | Persistent tables, validated request/response types |
| app/routers | REST auth, profile, eval token, catalogue, cart, orders and chat |
| app/services | Shared commerce operations, confirmation, simulator |
| app/guardrails, utils | Diet/allergen/budget predicates and travel ETA |
| mcp_server | Official MCP SDK tools, transport middleware, user authentication |
| agent | Constraints, deterministic intent planner, optional model fallback, conversation and approval controller |
| frontend | Streamlit login, profile, streaming progress, trace, cart and tracking |
| scripts | Environment, seed, inspection, real MCP smoke |
| evals | Intent runner, outcome checks, latency and price accounting |
| alembic, tests | Schema migrations and automated regression tests |

## Safety boundary

The API owns profile, prices, cart and order records. No MCP tool trusts a user ID from arguments. Search filters use catalog facts; raw restaurant descriptions are excluded from returned data. Mutating cart methods revalidate closing flags, city, diet, declared allergens, quantity and budget; a transaction ensures atomic changes. A cart edit increments its version.

Preview locks the user/cart, rechecks items and constraints, and stores a server-generated random expiring confirmation ID, cart version and fingerprint. Place checks authenticated ownership, validity, unused status, current cart/version/fingerprint, and all current guardrails again. Large totals require a separate second-stage confirmation following the initial approval; passing extra_confirmed on the first stage cannot bypass that step. A successful transaction creates an order, copies immutable line items, consumes the confirmation and clears the cart. The client never supplies prices or authoritative identity. Replays/stale approvals are rejected.

Genie extracts explicit food constraints and asks when essential information is ambiguous. It offers alternatives instead of inventing unavailable dishes. All cart/order operations go through the MCP client; the optional Gemini fallback is not allowed to invoke the two confirmation tools. The trusted controller handles explicit yes/no and asks separately for large orders. The actual MCP contract passes a client's assertion of approval; an external assistant must enforce the human confirmation at its own UI as well.

## Persistence and simulator

Orders, confirmation IDs, users and cart versions are persisted. Status is advanced by the order tracking simulator using elapsed time: PLACED -> ACCEPTED -> PREPARING -> OUT_FOR_DELIVERY -> DELIVERED. The UI polls tracking; no real logistics or payments. Tests use isolated SQLite and the original dataset. Postgres is the intended shared production storage; the API runs in one worker for the demo.

## Walkthrough

- Why is the confirmation ID code rather than prompt? The model cannot create a valid stored identifier, change ownership, reuse a consumed token or authorize a modified cart. Approval enforcement is transactional.
- When ask versus act? Missing useful intent, unavailable requested food or ambiguity leads to a single useful question. A specific, feasible request can safely add to a cart, but placing an order needs an explicit subsequent yes.
- Evaluation failure: the dataset's sample chicken-biryani requests may not have an available matching menu. We preserve diet, allergy, budget and restaurant constraints and request approval of a real alternative instead of fabricating a dish. These cases remain failures under strict scoring, and are documented in README.



## Data Model

| Entity | Description |
|---|---|
| User | Authentication, address, diet, allergens and budget |
| Restaurant | Restaurant information, location and availability |
| Dish | Menu items, pricing, dietary details and allergens |
| Cart | User-specific shopping cart |
| CartItem | Selected dishes and quantities |
| Confirmation | Order confirmation ID, validity and approval |
| Order | Order details, total amount and delivery status |
| OrderItem | Ordered dishes, quantities and prices |

### Entity Relationships

- User to Cart: One-to-one
- User to Orders: One-to-many
- User to Confirmations: One-to-many
- Restaurant to Dishes: One-to-many
- Cart to CartItems: One-to-many
- Dish to CartItems: One-to-many
- Order to OrderItems: One-to-many

## Technical Trade-offs

| Technology | Reason and Trade-off |
|---|---|
| FastAPI | Asynchronous APIs and automatic validation |
| MCP | Standardized communication with AI assistants |
| Streamlit | Rapid frontend development with limited UI customization |
| SQLite | Simple deployment but limited cloud persistence |
| PostgreSQL | Supports persistent storage and concurrency |
| Rules-based agent | Predictable execution but limited language flexibility |
| Gemini | Optional LLM fallback, not fully verified |
| Render | Simple cloud deployment with free-tier cold starts |
| Polling | Simple order tracking without WebSocket complexity |

## Future Improvements

- Persistent PostgreSQL cloud database.
- Improved Gemini integration.
- WebSocket-based live order tracking.
- Voice-based food ordering.
- Improved natural-language understanding.
