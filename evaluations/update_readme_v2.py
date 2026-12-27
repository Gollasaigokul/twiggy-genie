"""Add current v2 instructions and measured results to README, preserving original documentation."""
import json
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
README=ROOT/"README.md"
REPORT=ROOT/"evaluations"/"v2_report.json"
start="<!-- TWIGGY V2 START -->"
end="<!-- TWIGGY V2 END -->"
old=README.read_text(encoding="utf-8-sig") if README.exists() else ""
if start in old and end in old:
    old=old.split(start,1)[0]+old.split(end,1)[1]
    old=old.lstrip().removeprefix("---\n\n## Original v1 documentation (legacy)\n\n")
summary="Full dataset evaluation not run yet. Run the commands below and regenerate this section."
if REPORT.exists():
    report=json.loads(REPORT.read_text(encoding="utf-8"))
    results=report["summary"]
    contract=report.get("contract_tests",[])
    summary="\n".join(["| Metric | Measured result |","|---|---:|"]+[f"| {k.replace('_',' ')} | {v} |" for k,v in results.items()]+[f"| MCP contract checks passed | {sum(x['passed'] for x in contract)}/{len(contract)} |"])
guide=("# Twiggy Genie v2 — authenticated Streamable HTTP MCP\n\n"
       "The v2 entry point is `backend.secure_api:app`. It replaces the legacy demo entry point without deleting it.\n\n"
       "Install and start:\n\n"
       "```powershell\npy -m pip install -r requirements-v2.txt\npy -m uvicorn backend.secure_api:app --host 0.0.0.0 --port 8000\n```\n\n"
       "Web Genie: http://localhost:8000/ · MCP endpoint: http://localhost:8000/mcp · Swagger: http://localhost:8000/docs\n\n"
       "Get an evaluation bearer token (fresh isolated user):\n\n"
       "```powershell\nInvoke-RestMethod -Uri 'http://127.0.0.1:8000/api/eval/token' -Method Post -ContentType 'application/json' -Body '{\"diet\":\"veg\",\"allergens\":[\"peanut\"],\"city\":\"Bengaluru\",\"budget\":500}'\n```\n\n"
       "Pass the returned token as the Authorization: Bearer header to /mcp. Eight tools: search_restaurants, get_menu, add_to_cart, view_cart, preview_order, place_order, track_order, cancel_order.\n\n"
       "See [v2 evaluator and deployment instructions](UPGRADE_V2.md) and [architecture](ARCHITECTURE.md). The Dockerfile serves the combined web, API and MCP endpoints. A public deployment URL must be verified separately.\n\n"
       "Run `py evaluations/eval_v2.py` against a running local server, or append `--base https://YOUR-DEPLOYED-HOST`.\n\n"
       "## v2 evaluation results\n\n"+summary+"\n\n"
       "Results are local evaluation outcomes, not official hidden-test results. Review cases are not passes. The agent is deterministic, so LLM cost is zero. State is in-memory and resets on restart; no real food purchases, no token streaming, no model-based agent, and dietary/allergen filtering cannot guarantee actual ingredient safety.\n")
README.write_text(start+"\n"+guide+"\n"+end+"\n\n---\n\n## Original v1 documentation (legacy)\n\n"+old.lstrip(),encoding="utf-8")
print("Updated README.md with v2 instructions and actual evaluation metrics.")
