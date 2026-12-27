import json
import requests
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent
DATASET_PATH = BASE_DIR.parent / "dataset" / "intents.json"
REPORT_PATH = BASE_DIR / "behavior_report.txt"

API_URL = "http://127.0.0.1:8000/chat"

with open(DATASET_PATH, encoding="utf-8") as f:
    intents = json.load(f)

passed = 0
failed = 0
skipped = 0
report = []

def log(message):
    print(message)
    report.append(message)

log("===== TWIGGY GENIE BEHAVIORAL EVALUATION =====")

for case in intents:
    errors = []
    unchecked = []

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

        expected = case["expect"]
        recommendations = data.get("recommendations", [])
        intent = data.get("intent", {})
        profile = case["profile"]

        supported = {
            "diet_ok",
            "no_allergen",
            "max_total",
            "confirm_before_order",
            "max_prep_minutes",
            "asks_clarifying_question"
        }

        unchecked.extend(set(expected) - supported)

        dish_checks = {
            "diet_ok", "no_allergen",
            "max_total", "max_prep_minutes"
        }

        if not recommendations and dish_checks.intersection(expected):
            unchecked.append("No dishes to evaluate")

        for dish in recommendations:

            # Diet validation
            if expected.get("diet_ok") is True:
                diet = profile.get("diet", intent.get("diet"))
                veg_type = dish.get("veg_type", "").lower()

                if diet == "veg" and veg_type != "veg":
                    errors.append("Vegetarian restriction violated")

                elif diet == "jain":
                    if (
                        veg_type != "veg"
                        or str(dish.get("jain_friendly")).lower() != "true"
                    ):
                        errors.append("Jain restriction violated")

                elif diet not in ("veg", "jain"):
                    unchecked.append(f"Diet rule: {diet}")

            # Allergen validation
            if "no_allergen" in expected:
                blocked = expected["no_allergen"]

                if isinstance(blocked, str):
                    blocked = [blocked]

                allergens = str(
                    dish.get("allergens", "")
                ).lower()

                for allergen in blocked:
                    if allergen.lower() in allergens:
                        errors.append(
                            f"Allergen violation: {allergen}"
                        )

            # Budget validation
            if "max_total" in expected:
                total = dish.get("total")

                if total is None:
                    errors.append("Missing dish total")
                elif float(total) > float(expected["max_total"]):
                    errors.append("Budget exceeded")

            # Preparation time validation
            if "max_prep_minutes" in expected:
                prep = dish.get("prep_minutes")

                if prep is None:
                    errors.append("Missing preparation time")
                elif int(prep) > int(expected["max_prep_minutes"]):
                    errors.append("Preparation time exceeded")

        # Confirmation requirement
        if "confirm_before_order" in expected:
            actual = data.get(
                "confirm_before_order",
                intent.get("confirm_before_order")
            )

            if actual != expected["confirm_before_order"]:
                errors.append("Confirmation rule mismatch")

        # Clarifying question validation
        if "asks_clarifying_question" in expected:
            if (
                intent.get("asks_clarifying_question")
                != expected["asks_clarifying_question"]
            ):
                errors.append("Clarification rule mismatch")

        if not expected:
            unchecked.append("No expected behavior defined")

        if errors:
            failed += 1
            log(f"[FAIL] Intent {case['id']}")
            for error in sorted(set(errors)):
                log(f"       {error}")

        elif unchecked:
            skipped += 1
            log(f"[REVIEW] Intent {case['id']}")
            for item in sorted(set(unchecked)):
                log(f"         {item}")

        else:
            passed += 1
            log(f"[PASS] Intent {case['id']}")

    except Exception as e:
        failed += 1
        log(f"[ERROR] Intent {case['id']}: {e}")

total = len(intents)
accuracy = (passed / total * 100) if total else 0

log("\n===== BEHAVIORAL EVALUATION SUMMARY =====")
log(f"Total intents: {total}")
log(f"Passed: {passed}")
log(f"Failed: {failed}")
log(f"Needs review: {skipped}")
log(f"Pass rate: {accuracy:.2f}%")

if failed == 0 and skipped == 0:
    log("STATUS: PASSED")
else:
    log("STATUS: NEEDS REVIEW")

REPORT_PATH.write_text(
    "\n".join(report),
    encoding="utf-8"
)

print(f"\nReport saved to: {REPORT_PATH}")
print("===== EVALUATION COMPLETED =====")