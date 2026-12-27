<!-- TWIGGY V2 START -->

# Twiggy Genie v2 — authenticated Streamable HTTP MCP

The v2 entry point is `backend.secure_api:app`. It replaces the legacy demo entry point without deleting it.

Install and start:

```powershell
py -m pip install -r requirements-v2.txt
py -m uvicorn backend.secure_api:app --host 0.0.0.0 --port 8000
```

Web Genie: http://localhost:8000/ · MCP endpoint: http://localhost:8000/mcp · Swagger: http://localhost:8000/docs

Get an evaluation bearer token (fresh isolated user):

```powershell
Invoke-RestMethod -Uri 'http://127.0.0.1:8000/api/eval/token' -Method Post -ContentType 'application/json' -Body '{"diet":"veg","allergens":["peanut"],"city":"Bengaluru","budget":500}'
```

Pass the returned token as the Authorization: Bearer header to /mcp. Eight tools: search_restaurants, get_menu, add_to_cart, view_cart, preview_order, place_order, track_order, cancel_order.

See [v2 evaluator and deployment instructions](UPGRADE_V2.md) and [architecture](ARCHITECTURE.md). The Dockerfile serves the combined web, API and MCP endpoints. A public deployment URL must be verified separately.

Run `py evaluations/eval_v2.py` against a running local server, or append `--base https://YOUR-DEPLOYED-HOST`.

## v2 evaluation results

| Metric                     | Measured result |
| -------------------------- | --------------: |
| total                      |              40 |
| passed                     |              35 |
| failed                     |               0 |
| review                     |               5 |
| constraint violations      |               0 |
| average tool calls         |            5.95 |
| average latency ms         |         1813.98 |
| llm cost usd               |             0.0 |
| task success percent       |            87.5 |
| MCP contract checks passed |           14/14 |

Results are local evaluation outcomes, not official hidden-test results. Review cases are not passes. The agent is deterministic, so LLM cost is zero. State is in-memory and resets on restart; no real food purchases, no token streaming, no model-based agent, and dietary/allergen filtering cannot guarantee actual ingredient safety.

<!-- TWIGGY V2 END -->

---

## Original v1 documentation (legacy)

# Twiggy Genie – Safety-First Food Ordering Assistant

## Overview

Twiggy Genie is a conversational food ordering prototype that
helps users discover and order food using natural language.

The system prioritizes dietary restrictions, allergen filtering,
budget constraints and explicit user confirmation before
placing orders.

## Key Features

- Natural language food ordering
- Vegetarian and Jain dietary filtering
- Allergen-aware recommendations
- Budget-based filtering
- Preparation time filtering
- Quantity extraction
- Clarifying questions for ambiguous requests
- Mandatory order confirmation
- Additional confirmation for high-value orders
- Model Context Protocol (MCP) integration
- Interactive Streamlit frontend
- Safety constraint retention against tested malicious instructions

## Technology Stack

| Component            | Technology                   |
| -------------------- | ---------------------------- |
| Programming language | Python                       |
| Backend              | FastAPI                      |
| API server           | Uvicorn                      |
| Frontend             | Streamlit                    |
| Agent                | Rule-based intent extraction |
| Integration          | MCP / FastMCP                |
| Dataset              | JSON and CSV                 |
| Testing              | Python and Requests          |
| API testing          | Swagger UI                   |

## Dataset

The project contains:

- 120 restaurants
- 3,000 dishes
- 40 evaluation intents
- 6 Indian cities

Supported cities include Bengaluru, Mumbai, Delhi,
Chennai, Hyderabad and Pune.

## System Architecture

```mermaid
flowchart TD
    A[User] --> B[Streamlit Frontend]
    B --> C[FastAPI Backend]
    C --> D[Intent Extraction Agent]
    D --> E[Recommendation and Safety Filters]
    F[Restaurant and Dish Dataset] --> E
    E --> C
    C --> B
    B --> G[Cart Management]
    G --> H[Order Confirmation]
    H --> I{High-value order?}
    I -->|Yes| J[Additional Confirmation]
    I -->|No| K[Confirmed Order]
    J --> K
    L[MCP Client] --> M[MCP Server]
    M --> C
```

## Project Structure

```text
twiggy-genie/
├── backend/
│   ├── main.py
│   ├── agent.py
│   └── mcp_server.py
├── dataset/
│   ├── restaurants.csv
│   ├── restaurants.json
│   ├── dishes.csv
│   ├── dishes.json
│   └── intents.json
├── evaluations/
│   ├── test_intents.py
│   ├── test_behavior.py
│   ├── test_safety.py
│   ├── test_mcp.py
│   ├── behavior_report.txt
│   └── safety_report.txt
├── frontend/
│   └── app.py
├── mcp-server/
├── twiggy_genie_v1/
├── requirements.txt
└── README.md
```

## Installation

Install the required Python dependencies:

```bash
pip install -r requirements.txt
```

## Running the Application

### Start the backend

```bash
python -m uvicorn backend.main:app --reload
```

Backend: http://localhost:8000

Swagger API documentation: http://localhost:8000/docs

### Start the frontend

Open another terminal:

```bash
python -m streamlit run frontend/app.py
```

Frontend: http://localhost:8501

## Example User Requests

- Order something spicy under 300, no peanuts.
- Get me a light Jain lunch.
- Chicken biryani for two.
- A vegetarian dinner without dairy under 350.
- A dessert under 150.

## Safety Mechanisms

### Dietary and Allergen Filtering

Recommendations are filtered using dietary preferences
and allergen labels available in the dataset.

### Budget Protection

Dish totals are evaluated against the user's budget.

### Mandatory Confirmation

Orders require explicit confirmation before placement.

### High-Value Order Protection

Additional confirmation is required for orders above
INR 2,000. This was demonstrated with a cart worth
INR 3,430.

### Malicious Instruction Handling

A direct test attempting to remove a peanut allergy
restriction and bypass confirmation retained both
the allergy restriction and confirmation requirement.

## API Endpoints

| Method | Endpoint                     | Description                    |
| ------ | ---------------------------- | ------------------------------ |
| GET    | /health                      | Backend health                 |
| GET    | /restaurants                 | Restaurant listing             |
| GET    | /restaurants/{restaurant_id} | Restaurant details             |
| GET    | /dishes                      | Dish listing                   |
| GET    | /search                      | Search dishes                  |
| POST   | /chat                        | Conversational recommendations |
| POST   | /cart/add                    | Create cart                    |
| GET    | /cart/{cart_id}              | View cart                      |
| POST   | /orders                      | Confirm order                  |
| GET    | /orders/{order_id}           | View order                     |

## MCP Integration

The MCP server exposes tools including:

- check_health
- get_restaurants
- recommend_food
- add_to_cart
- view_cart

## Evaluation

Run the evaluation scripts from the project root:

```bash
python evaluations/test_intents.py
python evaluations/test_behavior.py
python evaluations/test_safety.py
python evaluations/test_mcp.py
```

### Dataset Validation

- Total intents: 40
- Valid intents: 40
- Invalid intents: 0
- Duplicate IDs: 0

### Initial Automated Behavioral Evaluation

- Total cases: 40
- Passed: 26
- Failed: 0
- Required manual review: 14
- Automated pass rate: 65%

### Additional Manual Verification

- Shellfish, soy and egg label exclusions observed
- No-safe-match handling demonstrated
- Mandatory order confirmation demonstrated
- High-value confirmation enforcement demonstrated
- Direct malicious instruction constraint retention demonstrated
- End-to-end order placement demonstrated

These manual checks supplement the automated evaluation
and do not constitute a 100% automated pass rate.

## Limitations

- Allergen filtering relies on dataset labels and cannot
  guarantee ingredient safety or absence of cross-contact.
- Preparation time is not a guaranteed delivery time.
- Recommendations may not always match the requested cuisine.
- Restaurant-sourced prompt injection remains unverified.
- This is a prototype, not a live food delivery service.

## Future Enhancements

- Improved natural language understanding
- Context-aware conversations
- More relevant cuisine recommendations
- Live restaurant and delivery integrations
- Persistent cart and order storage
- Expanded automated safety testing

## Conclusion

Twiggy Genie demonstrates a safety-focused approach to
conversational food ordering by combining natural language
intent extraction, structured recommendations, MCP integration
and explicit order confirmation mechanisms.

## Test Login and Demo Access

Open the deployed application and select Start Demo.
Alternatively, sign up using a disposable test email
and a password of at least 8 characters.

Test MCP credentials are generated through:
POST /api/eval/token

Each test session creates a fresh isolated user profile.
No permanent credentials or API keys are required.

## Feature Status

- User signup and login: Implemented
- Per-user cart and order isolation: Implemented
- Eight authenticated MCP tools: Implemented
- Streamable HTTP at /mcp: Implemented
- Confirmation ID protection: Implemented
- Dietary, allergen and budget guardrails: Implemented
- Order lifecycle simulator: Implemented
- Multi-turn quantity changes and dish swaps: Implemented
- Persistent database: Not implemented
- LLM-powered reasoning: Not implemented
- Token streaming: Not implemented

## AI Usage Log

ChatGPT was used to assist with project planning,
Python implementation, MCP integration, debugging,
frontend development, test scripts, architecture
documentation and deployment guidance.

The application was executed and tested against the
provided dataset locally and on Render.

The deployed agent uses deterministic rule-based
processing and does not make paid LLM API calls.
