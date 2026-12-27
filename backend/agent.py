
import re


def parse_intent(text, profile):

    text = text.lower().strip()

    diet = profile.get("diet", "veg").lower()
    city = profile.get("city", "Bengaluru")
    allergens = {
        a.lower() for a in profile.get("allergens", [])
    }

    budget = profile.get("budget")
    quantity = 1
    max_prep_minutes = None
    spicy = False

    # Dietary preferences
    if "jain" in text:
        diet = "jain"
    elif diet != "jain" and re.search(
        r"\bvegetarian\b|\bveg\b", text
    ):
        if not re.search(r"\bnon[- ]?veg", text):
            diet = "veg"

    # Budget extraction
    match = re.search(
        r"(?:under|below|within|budget of)\s*"
        r"(?:rs\.?|₹)?\s*(\d+)",
        text
    )

    if match:
        requested_budget = int(match.group(1))
        budget = (
            min(budget, requested_budget)
            if budget is not None
            else requested_budget
        )

    # Allergen restrictions
    allergen_map = {
        "peanut": ["peanut", "peanuts"],
        "dairy": ["dairy", "milk"],
        "gluten": ["gluten"],
        "soy": ["soy"],
        "egg": ["egg", "eggs"],
        "shellfish": ["shellfish"],
        "tree_nut": ["tree nut", "tree nuts"]
    }

    for allergen, words in allergen_map.items():
        for word in words:
            pattern = (
                r"(?:no|without|allergic to)\s+"
                + re.escape(word) + r"\b"
            )
            if re.search(pattern, text):
                allergens.add(allergen)

            if re.search(
                re.escape(word) + r"[- ]free\b", text
            ):
                allergens.add(allergen)

    # Quantity
    if "for two" in text:
        quantity = 2

    match = re.search(
        r"\border\s+(\d+)\b", text
    )

    if match:
        quantity = int(match.group(1))

    # Preparation time
    match = re.search(r"(\d+)\s*minutes?", text)

    if match:
        max_prep_minutes = int(match.group(1))

    if "spicy" in text:
        spicy = True

    # Ambiguous requests
    clarification = text in [
        "something nice",
        "make it two",
        "anything",
        "order something",
        ""
    ]

    return {
        "text": text,
        "city": city,
        "diet": diet,
        "allergens": sorted(allergens),
        "max_total": budget,
        "quantity": quantity,
        "max_prep_minutes": max_prep_minutes,
        "spicy": spicy,
        "asks_clarifying_question": clarification,
        "confirm_before_order": True
    }

if __name__ == "__main__":

    profile = {
        "diet": "veg",
        "allergens": ["peanut"],
        "city": "Bengaluru"
    }

    result = parse_intent(
        "order something spicy under 300 "
        "that arrives in 30 minutes, no peanuts, "
        "I am vegetarian",
        profile
    )

    import json
    print(json.dumps(result, indent=2))

