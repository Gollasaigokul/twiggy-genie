
import csv
import json

from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
DATASET_DIR = BASE_DIR / "dataset"

# Read restaurants
with open(DATASET_DIR / "restaurants.csv", encoding="utf-8-sig") as f:
    restaurants = list(csv.DictReader(f))

# Read dishes
with open(DATASET_DIR / "dishes.csv", encoding="utf-8-sig") as f:
    dishes = list(csv.DictReader(f))
print("\n===== DATASET COUNTS =====")
print("Restaurants:", len(restaurants))
print("Dishes:", len(dishes))

print("\n===== RESTAURANT COLUMNS =====")
print(list(restaurants[0].keys()))

print("\n===== DISH COLUMNS =====")
print(list(dishes[0].keys()))

print("\n===== FIRST RESTAURANT =====")
print(json.dumps(restaurants[0], indent=2))

print("\n===== FIRST DISH =====")
print(json.dumps(dishes[0], indent=2))

# Read sample intents
with open(DATASET_DIR / "intents.json", encoding="utf-8") as f:
    intents = json.load(f)

print("\n===== INTENTS =====")
print("Total intents:", len(intents))

print("\n===== FIRST INTENT =====")
print(json.dumps(intents[0] if isinstance(intents, list) else intents, indent=2))
