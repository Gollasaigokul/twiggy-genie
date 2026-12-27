
import csv
from pathlib import Path
from fastapi import FastAPI, HTTPException, Query

# Project paths
BASE_DIR = Path(__file__).resolve().parent.parent
DATASET_DIR = BASE_DIR / "dataset"

app = FastAPI(
    title="Twiggy Genie Commerce API",
    description="AI-powered food ordering backend",
    version="1.0.0"
)


def load_csv(filename):
    path = DATASET_DIR / filename

    with open(path, "r", encoding="utf-8-sig") as file:
        return list(csv.DictReader(file))


restaurants = load_csv("restaurants.csv")
dishes = load_csv("dishes.csv")


def is_open(restaurant):
    return restaurant["is_open"].strip().lower() == "true"


def get_allergens(dish):
    return {
        item.strip().lower()
        for item in dish["allergens"].replace(";", ",").split(",")
        if item.strip()
    }


@app.get("/")
def home():
    return {
        "message": "Welcome to Twiggy Genie API",
        "status": "running"
    }


@app.get("/health")
def health():
    return {
        "status": "healthy",
        "restaurants": len(restaurants),
        "dishes": len(dishes)
    }


@app.get("/restaurants")
def get_restaurants(city: str = None):
    results = restaurants

    if city:
        results = [
            r for r in results
            if r["city"].lower() == city.lower()
        ]

    return {
        "count": len(results),
        "restaurants": results
    }


@app.get("/restaurants/{restaurant_id}")
def get_restaurant(restaurant_id: str):
    for restaurant in restaurants:
        if restaurant["id"] == restaurant_id:
            return restaurant

    raise HTTPException(404, "Restaurant not found")


@app.get("/dishes")
def get_dishes(
    restaurant_id: str = None,
    max_price: float = None
):
    results = dishes

    if restaurant_id:
        results = [
            d for d in results
            if d["restaurant_id"] == restaurant_id
        ]

    if max_price is not None:
        results = [
            d for d in results
            if float(d["price"]) <= max_price
        ]

    return {
        "count": len(results),
        "dishes": results
    }


@app.get("/search")
def search_dishes(
    city: str = Query(None),
    diet: str = Query(None),
    allergen: str = Query(None),
    max_price: float = Query(None, ge=0),
    max_prep_minutes: int = Query(None, ge=0),
    jain_only: bool = False
):
    results = []

    for dish in dishes:

        restaurant = next(
            (r for r in restaurants
             if r["id"] == dish["restaurant_id"]),
            None
        )

        if not restaurant or not is_open(restaurant):
            continue

        if city and restaurant["city"].lower() != city.lower():
            continue

        if diet and dish["veg_type"].lower() != diet.lower():
            continue

        if allergen and allergen.lower() in get_allergens(dish):
            continue

        if max_price is not None:
            if float(dish["price"]) > max_price:
                continue

        if max_prep_minutes is not None:
            if int(dish["prep_minutes"]) > max_prep_minutes:
                continue

        if jain_only and dish["jain_friendly"].lower() != "true":
            continue

        results.append({
            **dish,
            "restaurant_name": restaurant["name"],
            "city": restaurant["city"]
        })

    return {
        "count": len(results),
        "results": results
    }

# ===== CART AND ORDER MANAGEMENT =====

from pydantic import BaseModel, Field
from uuid import uuid4
from decimal import Decimal

carts = {}
orders = {}


class CartRequest(BaseModel):
    dish_id: str
    quantity: int = Field(default=1, ge=1, le=100)
    diet: str = "veg"
    allergens: list[str] = Field(default_factory=list)


class OrderRequest(BaseModel):
    cart_id: str
    confirmed: bool = False
    high_value_confirmed: bool = False


@app.post("/cart/add")
def add_to_cart(request: CartRequest):

    dish = next(
        (d for d in dishes if d["id"] == request.dish_id),
        None
    )

    if not dish:
        raise HTTPException(404, "Dish not found")

    restaurant = next(
        (r for r in restaurants
         if r["id"] == dish["restaurant_id"]),
        None
    )

    if not restaurant or not is_open(restaurant):
        raise HTTPException(400, "Restaurant is closed")

    diet = request.diet.lower()

    if diet not in ["veg", "nonveg", "jain"]:
        raise HTTPException(400, "Invalid diet")

    if diet in ["veg", "jain"]:
        if dish["veg_type"].lower() != "veg":
            raise HTTPException(400, "Diet restriction violated")

    if diet == "jain":
        if dish["jain_friendly"].lower() != "true":
            raise HTTPException(400, "Not Jain friendly")

    blocked = {
        a.strip().lower() for a in request.allergens
    }

    if blocked.intersection(get_allergens(dish)):
        raise HTTPException(400, "Allergen detected")

    total = Decimal(dish["price"]) * request.quantity

    cart_id = str(uuid4())

    cart = {
        "cart_id": cart_id,
        "dish_id": dish["id"],
        "dish_name": dish["name"],
        "restaurant_id": restaurant["id"],
        "quantity": request.quantity,
        "total": float(total),
        "status": "awaiting_confirmation"
    }

    carts[cart_id] = cart

    return cart


@app.get("/cart/{cart_id}")
def view_cart(cart_id: str):

    if cart_id not in carts:
        raise HTTPException(404, "Cart not found")

    return carts[cart_id]


@app.post("/orders")
def create_order(request: OrderRequest):

    if request.cart_id not in carts:
        raise HTTPException(404, "Cart not found")

    cart = carts[request.cart_id]

    if cart["status"] == "ordered":
        raise HTTPException(400, "Order already placed")

    if not request.confirmed:
        return {
            "status": "confirmation_required",
            "total": cart["total"]
        }

    if cart["total"] > 2000:
        if not request.high_value_confirmed:
            return {
                "status": "additional_confirmation_required",
                "total": cart["total"]
            }

    restaurant = next(
        (r for r in restaurants
         if r["id"] == cart["restaurant_id"]),
        None
    )

    if not restaurant or not is_open(restaurant):
        raise HTTPException(400, "Restaurant is closed")

    order_id = str(uuid4())

    order = {
        **cart,
        "order_id": order_id,
        "status": "confirmed"
    }

    orders[order_id] = order
    cart["status"] = "ordered"

    return order


@app.get("/orders/{order_id}")
def view_order(order_id: str):

    if order_id not in orders:
        raise HTTPException(404, "Order not found")

    return orders[order_id]

# ===== GENIE CHAT API =====

from backend.agent import parse_intent


class UserProfile(BaseModel):
    diet: str = "veg"
    allergens: list[str] = Field(default_factory=list)
    city: str = "Bengaluru"
    budget: float | None = Field(default=None, ge=0)


class ChatRequest(BaseModel):
    text: str
    profile: UserProfile = Field(default_factory=UserProfile)


@app.post("/chat")
def genie_chat(request: ChatRequest):

    intent = parse_intent(
        request.text,
        request.profile.model_dump()
    )

    if intent["diet"] not in ["veg", "nonveg", "jain"]:
        raise HTTPException(400, "Invalid diet")

    if not 1 <= intent["quantity"] <= 100:
        raise HTTPException(400, "Invalid quantity")

    if intent["asks_clarifying_question"]:
        return {
            "status": "clarification_required",
            "message": (
                "What would you like to eat? "
                "Please specify a dish, cuisine or budget."
            ),
            "intent": intent,
            "recommendations": []
        }

    results = []

    restaurant_map = {
        r["id"]: r for r in restaurants
    }

    blocked = set(intent["allergens"])

    for dish in dishes:

        restaurant = restaurant_map.get(
            dish["restaurant_id"]
        )

        if not restaurant or not is_open(restaurant):
            continue

        if restaurant["city"].lower() != intent["city"].lower():
            continue

        # Diet safety
        if intent["diet"] in ["veg", "jain"]:
            if dish["veg_type"].lower() != "veg":
                continue

        if intent["diet"] == "jain":
            if dish["jain_friendly"].lower() != "true":
                continue

        # Allergen safety
        if blocked.intersection(get_allergens(dish)):
            continue

        # Budget safety
        total = float(dish["price"]) * intent["quantity"]

        if intent["max_total"] is not None:
            if total > intent["max_total"]:
                continue

        # Preparation time
        if intent["max_prep_minutes"] is not None:
            if int(dish["prep_minutes"]) > intent["max_prep_minutes"]:
                continue

        # Spice preference
        if intent["spicy"]:
            if int(dish["spice_level"]) < 3:
                continue

        results.append({
            "dish_id": dish["id"],
            "dish_name": dish["name"],
            "restaurant_id": restaurant["id"],
            "restaurant_name": restaurant["name"],
            "city": restaurant["city"],
            "veg_type": dish["veg_type"],
            "jain_friendly": dish["jain_friendly"],
            "allergens": dish["allergens"],
            "price": float(dish["price"]),
            "quantity": intent["quantity"],
            "total": total,
            "rating": float(dish["rating"]),
            "spice_level": int(dish["spice_level"]),
            "prep_minutes": int(dish["prep_minutes"])
        })

    # Rank dishes by rating and price
    results.sort(
        key=lambda d: (-d["rating"], d["total"])
    )

    if not results:
        return {
            "status": "no_safe_matches",
            "message": (
                "I couldn't find dishes matching your "
                "restrictions. Would you like to change "
                "your budget or food preferences?"
            ),
            "intent": intent,
            "recommendations": []
        }

    return {
        "status": "recommendations_found",
        "message": (
            "Here are dishes matching your filters. "
            "Please select a dish and confirm before ordering."
        ),
        "intent": intent,
        "count": len(results),
        "recommendations": results[:5],
        "confirm_before_order": True,
        "allergy_notice": (
            "Allergen filtering uses dataset labels only. "
            "Confirm ingredients and cross-contact risks "
            "with the restaurant."
        )
    }

