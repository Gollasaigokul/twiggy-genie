# Twiggy Genie v2 architecture

```mermaid
flowchart LR
  Human[User] --> UI[Genie web chat]
  Ext[External MCP client] -->|Bearer token| MCP["/mcp Streamable HTTP"]
  UI -->|Bearer token| Agent["/api/genie rule-based agent"]
  Agent -->|"Official MCP ClientSession"| MCP
  MCP --> Service[Shared commerce service]
  REST[Authenticated REST API] --> Service
  Service --> Catalogue[(CSV catalogue)]
  Service --> Auth[(In-memory users and token hashes)]
  Service --> Store[(Per-user cart, preview, order)]
  Service --> Sim[Accelerated order lifecycle]
```

## Boundaries and design decisions

- **One service:** eight typed MCP tools and authenticated REST endpoints call shared Python commerce code. The web agent uses the actual SDK MCP client against the mounted HTTP service, so every displayed tool trace corresponds to an actual tool call.
- **Authentication:** `POST /api/eval/token` creates a unique demo user. Signup/login hash passwords with scrypt and a random salt, and issue random opaque bearer tokens. The server stores token hashes and validates a 24-hour expiry. All cart/preview/order access is scoped to the server-derived authenticated user; no user ID is accepted from clients.
- **Catalogue:** CSV seed data, static availability; no restaurant descriptions passed to tools or agent. Menu text and names are data, not instructions. Exact names and cuisines are selected by deterministic rules; no LLM or prompt execution.
- **Safety:** mandatory profile diet, allergens, city and total budget enforced in search, add, preview, and placement. Chat can tighten restrictions, not weaken them. Extra conservative named-ingredient checks complement dataset tags. Verifying actual ingredients and cross-contact is outside this simulated catalogue.
- **ETA:** preparation time + 3-minute handoff + estimated drive at 20 km/h over 1.2 times Haversine distance. Uses supplied coordinates or the city centre; addresses are stored but not geocoded. ETA is an estimate, not a delivery promise.
- **Confirmation:** preview generates an unpredictable ID bound to authenticated user, cart ID and cart version, expires after 300 seconds, and is consumed atomically. Every cart mutation invalidates it. Checkout revalidates availability and restrictions. Genie requires a literal affirmative confirmation and a second turn above INR 2,000. External MCP callers must obtain human consent; the API enforces the ID and high-value consent flag, not whether a human truly typed it.
- **Orders:** simulation advances in 15-second steps from PLACED to ACCEPTED to PREPARING to OUT_FOR_DELIVERY to DELIVERED; cancellation is allowed before dispatch. Status is calculated when polled; browser polls every four seconds. Orders are simulated only.
- **Deployment:** single worker; state is held in memory and resets on restart. The web app and MCP share the same HTTPS origin when deployed. For production, migrate state to a transactional database, use real OAuth, rate limiting, validated address geocoding, token revocation, and persistent sessions. `/api/eval/token` is intentionally public for hackathon evaluation and creates demo-only accounts.
- **Agent limitations:** deterministic rule-based agent (no model provider or API key), multi-turn quantity and milder swaps supported for single selected item; not general multi-turn LLM reasoning; replies are not streamed token-by-token. MCP calls and their timings are visible. No real orders or payment.
- **Evaluation:** `evaluations/eval_v2.py` runs all supplied cases via the web agent and real MCP calls, logs actual task outcomes, constraint violations, average tool calls, latency and zero LLM cost (no paid model), and runs direct MCP negative tests. It does not report unexercised behaviors as passes; inspect the JSON report for review cases.

## Data Model

| Entity       | Purpose                                          |
| ------------ | ------------------------------------------------ |
| User Profile | User ID, diet, allergens, city and budget        |
| Restaurant   | Restaurant ID, cuisine, location, availability   |
| Dish         | Dish ID, restaurant ID, price, rating, allergens |
| Cart         | User-specific selected items and total           |
| Confirmation | Single-use ID, cart version and expiry           |
| Order        | User-specific order items and lifecycle status   |
| Auth Token   | Authenticated session and user association       |

User profiles, carts, confirmations and orders are
stored in memory. Restaurant and dish data are
loaded from the provided CSV dataset.

In-memory storage simplifies demonstration and
deployment but does not survive server restarts.
