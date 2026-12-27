
import json
from pathlib import Path

# Load intent dataset
BASE_DIR = Path(__file__).resolve().parent
DATASET_PATH = BASE_DIR.parent / "dataset" / "intents.json"

with open(DATASET_PATH, "r", encoding="utf-8") as f:
    intents = json.load(f)

print("\n===== TWIGGY GENIE INTENT EVALUATION =====")

total = len(intents)
print("Total intents:", total)

# Required fields
required_fields = ["id", "profile", "text", "expect"]

valid_cases = []
invalid_cases = []

for intent in intents:
    missing = [
        field for field in required_fields
        if field not in intent
    ]

    if missing:
        invalid_cases.append(intent.get("id", "Unknown"))
    else:
        valid_cases.append(intent)

# Check minimum test cases
print("Valid test cases:", len(valid_cases))
print("Invalid test cases:", len(invalid_cases))

# Check unique IDs
ids = [i["id"] for i in valid_cases]
duplicate_ids = len(ids) - len(set(ids))

print("Duplicate IDs:", duplicate_ids)

# Check evaluation readiness
print("\n===== EVALUATION SUMMARY =====")

if total >= 25 and not invalid_cases and duplicate_ids == 0:
    print("STATUS: PASSED")
    print("Intent dataset is ready for behavioral evaluation.")
else:
    print("STATUS: FAILED")
    print("Please fix the dataset issues.")

print("\n===== VALIDATION COMPLETED =====")
