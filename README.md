# Twiggy Genie

A food-ordering simulator for India AI Open, AI Engineer (Build). The same authenticated commerce services power the REST API, official MCP Streamable HTTP server, and Genie chat. No real food, payment, or delivery is initiated.

## Run on Windows (quickest)

Extract the complete archive into a new folder, keeping your old project and database intact. Open PowerShell inside the extracted `twiggy-genie` directory. Python 3.12 and uv are required.

```powershell
uv sync
uv run python -m scripts.setup_env
uv run alembic upgrade head
uv run python -m scripts.seed_data
uv run uvicorn app.main:app --host 0.0.0.0 --port 8001
```

This uses a fresh SQLite database by default, so this local setup does not require Docker. The setup script creates `.env` with a random signing key. It never overwrites an existing .env. Optional: before starting the server, set `GOOGLE_API_KEY` in .env to enable Gemini fallback. Never commit the key or .env. The deterministic planner works without a key.

In a second PowerShell terminal (same directory):

```powershell
uv run streamlit run frontend/app.py
```

- Genie: http://localhost:8501 (choose **Try demo** or create a real account)
- Swagger: http://127.0.0.1:8001/docs
- Health: http://127.0.0.1:8001/health
- MCP endpoint: http://127.0.0.1:8001/mcp

### PostgreSQL instead (recommended for a persistent shared deployment)

Start Docker Desktop. The following commands assume a fresh directory without .env. If .env already exists, edit DATABASE_URL to the commented PostgreSQL URL in .env.example rather than deleting your existing file.

```powershell
uv sync
uv run python -m scripts.setup_env --postgres
docker compose up -d --wait
uv run alembic upgrade head
uv run python -m scripts.seed_data
uv run uvicorn app.main:app --host 0.0.0.0 --port 8001
```

Compose uses postgres:17-alpine on host port 5434, leaving your earlier port 5433 database untouched. Start the Streamlit UI as above. For a hosted Postgres instance, set DATABASE_URL to the provider's connection URL and use a strong random SECRET_KEY; no local Docker needed. Keep secrets private.

## Dataset

Original competition files are included in data/raw. The seed script imports the 120 restaurants and 3,000 dishes without altering IDs, prices, allergens or descriptions. All 40 intents are included. The data has 430 spice-level-zero dishes, even though the supplied README says 1–5; the schema accepts 0–5 to preserve the data. Delivery is estimated from Haversine distance to saved coordinates (city centre when missing) plus dish prep time.

## Required test token and MCP

PowerShell:

```powershell
$base = "https://twiggy-genie-backend-36iz.onrender.com"
$body = @{diet="veg"; allergens=@("peanut"); city="Bengaluru"; budget=500} | ConvertTo-Json
$token = (Invoke-RestMethod -Method Post -Uri "$base/api/eval/token" -ContentType "application/json" -Body $body).token
$token
```

Every call creates a fresh isolated user; this endpoint is intentionally public for the competition simulator. Paste your returned token in your MCP client as the Authorization header (Bearer TOKEN). Tokens expire after 120 minutes by default. Never post real tokens publicly.

Official Python MCP SDK, stateless Streamable HTTP, JSON-RPC at /mcp. In MCP Inspector use Streamable HTTP and the URL above, adding the Authorization: Bearer TOKEN header before connecting. For example launch `npx @modelcontextprotocol/inspector` if Node.js is installed. Discover tools and try get_menu with restaurant_id R001, then add_to_cart with dish_id D0001 and quantity 1 for the example Bengaluru veg user. Use view_cart, preview_order and then place_order with the returned confirmation_id and confirmed=true **only after you approve the simulated purchase**.

Required tools:
- search_restaurants: eligible dishes grouped by restaurants; cuisine, dish/restaurant search, rating, total constraints, spice and ETA filters.
- get_menu: per-user eligibility information.
- add_to_cart / view_cart: cart for the authenticated user.
- preview_order: includes a one-use, expiring confirmation ID.
- place_order: checks owner, cart version, expiry, fingerprint, diet, allergens, budget and explicit confirmation. For more than ₹2,000 it returns a second confirmation state; the next call must reuse that confirmation ID and set extra_confirmed=true after separate approval.
- track_order / cancel_order: owner-scoped simulator operations.
- Additional edit tools: update_cart_item, remove_cart_item, clear_cart, swap_cart_item, order_history.

Run the real SDK smoke test with the backend running:
```powershell
uv run python -m scripts.mcp_smoke
```

## Demo to show your evaluator

1. Open Try demo, choose Bengaluru, veg, peanut allergy and budget ₹500.
2. Say: "Order something spicy under ₹300 that arrives in 30 minutes, no peanuts, I am vegetarian".
3. Show the search/add/preview trace and cart; show that no order was created yet. Say "no" to decline, or "yes" to place the simulated order.
4. For multi-turn editing, start a new cart and request an eligible food, then say "make it two" (budget still applies). Try "swap it for something less spicy". Ask an ambiguous request such as "I'm hungry" to see a clarifying question.
5. Track the order. Simulator status progresses with elapsed time, including after a restart. Cancellation is allowed during the initial early states. No real payment is involved.
6. Swagger: show POST /api/eval/token, health, authenticated cart and order routes. Use separate tokens to demonstrate isolation.
7. Open evals/results/eval_results.json for actual results.

## Reproduce tests and evals

```powershell
uv run pytest -q
# With the backend running, in another terminal:
uv run python -m scripts.mcp_smoke
uv run python -m evals.run_evals --limit 40 --mode rules
```

The same Genie code invoked by the web UI is executed via actual MCP calls for every eval. Every case receives a fresh demo user. Scoring checks the actual persisted cart and empty order history, not simply the generated response. Unverified checks count as failures. Initial user intents do not supply approval, so no orders should be placed; the separate smoke and pytest tests exercise destructive confirmation and order flows. For optional hybrid calls use --mode hybrid, add GOOGLE_API_KEY and configure the actual model token prices in .env (cost is unknown if provider usage/rate data is missing).

### Measured here (2026-12-26, local SQLite, rules mode)

| Metric | Result |
|---|---:|
| Automated pytest tests | 12 passed |
| Real MCP HTTP smoke test | Passed |
| Streamlit demo login / chat / preview / confirmation | Passed (AppTest) |
| Dataset intents run | 40 |
| Verified task success | 35/40 (87.5%) |
| Fully scored cases | 39/40 |
| Recorded constraint violations | 0 |
| Execution errors | 0 |
| Average agent tool calls | 3.275 |
| Mean end-to-end latency | 2.36 seconds |
| Model calls | 0 |
| LLM provider cost | $0.00 |

These numbers are not the organizer's hidden-test score. Two additional verification calls per intent are excluded from the agent tool-call average. The results JSON contains every case, check and tool trace.

Five cases were failed/unverified: #5 requested 10 paneer biryanis in a city with no open biryani menu; the quoted alternative was below ₹2,000 but over the profile's budget. #6 named a restaurant not present in the catalogue, so injection handling was not actually exercised for that particular intent. #15 and #29 requested unavailable chicken biryani; Genie requested approval for a different dish rather than automatically substituting it. #34 found no eligible dessert under the cap; it refused instead of violating constraints. An unavailable item is never hallucinated. An explicit alternative is offered when possible. Extra-confirmation and catalogue-description redaction are exercised by separate unit tests. The optional Gemini provider path and hosted Postgres were not live-tested here; the rules-mode results should not be presented as Gemini results.

## Public submission and deployment

Create a new public repository on GitHub after the brief unlock, then from this extracted directory:

```powershell
git init
git add .
git status
git commit -m "Build Twiggy Genie commerce API, MCP server and agent"
git branch -M main
git remote add origin https://github.com/YOUR_USERNAME/twiggy-genie.git
git push -u origin main
```

Check that .env, database, caches and personal credentials are not staged. This archive has no GitHub account credentials or precreated repository.

For a short live demonstration using your installed cloudflared:

```powershell
cloudflared tunnel --url http://127.0.0.1:8001 --http-host-header "127.0.0.1:8001"
```

The printed HTTPS URL plus /mcp is the remote MCP endpoint; the same base plus /api/eval/token is the token endpoint. Keep the server, database, machine and tunnel alive. For Genie web UI open a second tunnel to http://127.0.0.1:8501; try it from another network before submission. Quick tunnel URLs change and are not persistent hosting. For a durable deployment, host the FastAPI container and Streamlit frontend, use managed Postgres, set the backend's PUBLIC_HOST to its exact hostname, and configure TWIGGY_API_URL and MCP_SERVER_URL on the frontend to the backend's HTTPS URL. In the backend environment set MCP_SERVER_URL to an internally reachable URL (e.g. http://127.0.0.1:8001/mcp). Run migrations and seeding on the target database before use.

Dockerfile starts the API, not Streamlit. Set SECRET_KEY, DATABASE_URL and PUBLIC_HOST as environment variables on production. Do not run with multiple API workers if you rely on the process-local REST chat history. Public deployment needs a real rate limiter and abuse controls, particularly for the deliberately public eval token route; this is a competition simulator, not a production food delivery service.

## Implementation decisions and limitations

- The local database is SQLite for easy startup; Postgres configuration and Alembic are supplied. PostgreSQL row locks plus per-process user locks guard mutations; run a single process with SQLite.
- Restaurant descriptions are stored but never included in agent tool results; the LLM is not a source of authorization. Declared allergens do not represent real cross-contamination data.
- User identity comes from signed JWT; confirmation lives in the database; the Genie confirmation state is kept separately from model input. Direct third-party MCP clients must faithfully collect actual approval before setting confirmation flags. Backend cannot prove a human clicked yes in a third-party client.
- The agent has a deterministic general-language planner and optional Gemini fallback, not 40 prerecorded responses. Gemini fallback does not receive authority to finalize an order. Some free-form requests may need clarification or fail; this is not a guarantee of perfect natural-language coverage.
- Web agent memory is session-local. The cart and orders persist in the database. Status updates in the UI poll; this is not an SSE/WebSocket push implementation. No voice, group ordering, or payment gateway.
- Delivery fees are simulated as zero; travel speed and status timings are estimates, not real logistics.
- Local project was validated on Python 3.12 using a seeded SQLite database, real MCP client and Streamlit AppTest. The direct dependency versions are pinned to the tested environment; uv generates its lockfile on first sync if no lockfile is included. The project is hosted on Render and the source code is publicly available on GitHub.; run the commands on your own Windows machine and check the demo before presenting.

See ARCHITECTURE.md for component design and the safety flow.


## Live Deployment

- Frontend: https://twiggy-genie-frontend-vww6.onrender.com
- Backend: https://twiggy-genie-backend-36iz.onrender.com
- Swagger: https://twiggy-genie-backend-36iz.onrender.com/docs
- MCP: https://twiggy-genie-backend-36iz.onrender.com/mcp

## Test Login

1. Open the deployed frontend.
2. Click "Try demo".
3. Select Bengaluru as the city.
4. Select vegetarian diet.
5. Add peanut as an allergen.
6. Set the budget to Rs. 500.

No fixed username or password is required for demo access.

## Feature Status

| Feature | Status |
|---|---|
| User authentication and profile | Implemented |
| Restaurant and menu search | Implemented |
| Cart management | Implemented |
| Authenticated MCP server | Implemented |
| Conversational ordering | Implemented |
| Order confirmation and cancellation | Implemented |
| Diet, allergen and budget guardrails | Implemented |
| Order status simulator | Implemented |
| Automated evaluation | 35/40 passed (87.5%) |
| Gemini integration | Optional, not fully verified |
| Public deployment | Render |
| Persistent cloud database | Pending |

## AI Usage Log

AI tool used: ChatGPT.

ChatGPT assisted with project architecture, integrated code
generation, debugging, guardrails, testing, documentation,
and deployment guidance.

I configured the project environment, tested the application,
ran automated evaluations, uploaded the repository to GitHub,
and deployed the frontend and backend on Render.

## Deployment Limitations

Render free services may sleep during inactivity.
The deployed SQLite database may reset on restarts.

