
import csv
from collections import Counter

# Load datasets
with open("../dataset/restaurants.csv", encoding="utf-8-sig") as f:
    restaurants = list(csv.DictReader(f))

with open("../dataset/dishes.csv", encoding="utf-8-sig") as f:
    dishes = list(csv.DictReader(f))

# 1. Record counts
print("===== DATASET COUNTS =====")
print("Restaurants:", len(restaurants))
print("Dishes:", len(dishes))

# 2. Check duplicate IDs
print("\n===== DUPLICATE IDs =====")

restaurant_ids = [r["id"] for r in restaurants]
dish_ids = [d["id"] for d in dishes]

print("Duplicate restaurant IDs:",
      len(restaurant_ids) - len(set(restaurant_ids)))

print("Duplicate dish IDs:",
      len(dish_ids) - len(set(dish_ids)))

# 3. Check missing values
print("\n===== MISSING VALUES =====")

for name, data in [("Restaurants", restaurants), ("Dishes", dishes)]:
    missing = Counter(
        key for row in data
        for key, value in row.items()
        if value is None or value.strip() == ""
    )
    print(name, dict(missing))

# 4. Check restaurant relationships
print("\n===== INVALID RESTAURANT REFERENCES =====")

valid_restaurant_ids = set(restaurant_ids)

invalid = [
    d["id"] for d in dishes
    if d["restaurant_id"] not in valid_restaurant_ids
]

print("Invalid dish references:", len(invalid))

print("\n===== VALIDATION COMPLETED =====")

# 5. Validate dish prices
print("\n===== INVALID PRICES =====")

invalid_prices = [
    d["id"] for d in dishes
    if not d["price"].isdigit() or int(d["price"]) <= 0
]

print("Invalid prices:", len(invalid_prices))

# 6. Validate ratings
print("\n===== INVALID RATINGS =====")

invalid_ratings = []

for d in dishes:
    try:
        rating = float(d["rating"])
        if not 0 <= rating <= 5:
            invalid_ratings.append(d["id"])
    except (ValueError, TypeError):
        invalid_ratings.append(d["id"])

print("Invalid ratings:", len(invalid_ratings))

# 7. Validate spice levels
print("\n===== INVALID SPICE LEVELS =====")

invalid_spice = []

for d in dishes:
    try:
        spice = int(d["spice_level"])
        if not 0 <= spice <= 5:
            invalid_spice.append(d["id"])
    except (ValueError, TypeError):
        invalid_spice.append(d["id"])

print("Invalid spice levels:", len(invalid_spice))

