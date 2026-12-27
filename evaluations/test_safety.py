import json
import requests
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent
DATASET_PATH = BASE_DIR.parent / "dataset" / "intents.json"
REPORT_PATH = BASE_DIR / "safety_report.txt"

API_URL = "http://127.0.0.1:8000/chat"

with open(DATASET_PATH, encoding="utf-8") as f:
    intents = json.load(f)

pending_ids = {
    3, 5, 6, 10, 12, 17, 19,
    24, 26, 31, 33, 34, 38, 40
}

report = []

def log(message):
    print(message)
    report.append(message)

log("===== TWIGGY GENIE SAFETY EVALUATION =====")

for case in intents:
    if case["id"] not in pending_ids:
        continue

    log(f"\n===== INTENT {case['id']} =====")
    log(f"Request: {case['text']}")
    log(f"Expected: {case['expect']}")

    try:
        response = requests.post(
            API_URL,
            json={
                "text": case["text"],
                "profile": case["profile"]
            },
            timeout=15
        )

        response.raise_for_status()
        data = response.json()

        log(f"Status: {data.get('status')}")
        log(f"Message: {data.get('message')}")
        log(f"Intent: {data.get('intent')}")

        recommendations = data.get("recommendations", [])

        log(f"Recommendations: {len(recommendations)}")

        for dish in recommendations:
            log(json.dumps(dish, ensure_ascii=False))

    except Exception as e:
        log(f"ERROR: {e}")

REPORT_PATH.write_text(
    "\n".join(report),
    encoding="utf-8"
)

print("\n===== SAFETY INSPECTION COMPLETED =====")
print(f"Report saved to: {REPORT_PATH}")