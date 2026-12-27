# Twiggy Genie v2 — integration and evaluator guide

This is an additive upgrade. Your original `backend/main.py`, `backend/agent.py`, `backend/mcp_server.py`, frontend/app.py, dataset files, and previous evaluation reports remain unchanged. The new production/demo entry point is **backend.secure_api:app**. Run it with one worker.

## Local setup (Windows PowerShell, project root)

```powershell
py -m pip install -r requirements-v2.txt
py -m uvicorn backend.secure_api:app --host 0.0.0.0 --port 8000
```

Stop the old Uvicorn server with Ctrl+C first, if it owns port 8000. The new web interface is http://localhost:8000/ ; it also serves Swagger at http://localhost:8000/docs. No Streamlit process is needed for v2.

## Required evaluator contract

Create a fresh isolated profile and bearer token:

```powershell
$result = Invoke-RestMethod -Uri "http://127.0.0.1:8000/api/eval/token" -Method Post -ContentType "application/json" -Body '{"diet":"veg","allergens":["peanut"],"city":"Bengaluru","budget":500}'
$result.token
```

Use the returned token as an HTTP `Authorization: Bearer <token>` header for **/mcp**. Supported diets: veg, jain, eggetarian, nonveg. Each token is associated with a new user; tokens expire after 24h or server restart. Optional address, lat, lng. To connect an MCP client that supports Streamable HTTP with custom headers, use URL `http://127.0.0.1:8000/mcp` locally, or replace the host with the deployed HTTPS service URL. In MCP Inspector choose Streamable HTTP and supply the bearer authorization header. The server uses manual bearer tokens, not an OAuth discovery flow.

| MCP tool | Typical input |
|---|---|
| search_restaurants | city, cuisine, query, diet, allergens, max_price, max_total, max_eta_minutes, min_rating, min_spice_level, quantity |
| get_menu | restaurant_id, optional filters |
| add_to_cart | dish_id, quantity, action ("add", "set", "remove", "replace") |
| view_cart | optional cart_id |
| preview_order | optional cart_id |
| place_order | confirmation_id, high_value_confirmed (if > INR 2000) |
| track_order | order_id |
| cancel_order | order_id |

Example workflow: get test token, initialize MCP client; search; choose returned restaurant and dish ID; get menu; add cart; view; preview; ask user to approve; place with current confirmation_id; track. All orders are simulated.

## Reproduce evaluation

Run the v2 server, then in a second terminal at the project root:

```powershell
py evaluations/eval_v2.py
```

For public deployed server:

```powershell
py evaluations/eval_v2.py --base https://YOUR-SERVICE.onrender.com
```

This reads your existing `dataset/intents.json`, calls the web agent (whose tool calls are actual authenticated MCP), and tests the exact contract using the official SDK client. Reports are written to `evaluations/v2_report.json`. Copy the actual summary to the root README after running. A review status is not a pass. LLM cost is zero because the agent is deterministic and key-free.

## Deploy publicly (Docker-compatible host)

The included Dockerfile runs one combined server: web app, REST and MCP. Build the repository using its root Dockerfile. If using Render, connect your GitHub repository to a Docker web service, set health check to /health, and deploy the main branch. Render normally supplies PORT and RENDER_EXTERNAL_URL. On other hosts set PUBLIC_BASE_URL to the actual HTTPS public origin, and expose the PORT supplied by the platform. Do not use more than one worker with in-memory state.

After deployment, verify /health and POST /api/eval/token on the public URL and run the eval script against that URL. Submit the public GitHub URL and the deployed base URL (MCP endpoint is base URL + /mcp). Do not submit a localhost URL for remote hidden tests.

## Known limitations

See ARCHITECTURE.md. Account/order state is in memory; no model-based reasoning or streaming tokens; no geocoding or real payments. Do not claim a complete production OAuth integration, full prompt-injection protection, or a 100% evaluation result. Tests on a local four-dish synthetic fixture demonstrate protocol compatibility, not results for the 3,000-dish dataset.
