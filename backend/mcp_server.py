
from mcp.server.fastmcp import FastMCP
import httpx

mcp = FastMCP("Twiggy Genie")

BASE_URL = "http://127.0.0.1:8000"


@mcp.tool()
def check_health() -> dict:
    """Check whether the Twiggy Genie backend is running."""
    response = httpx.get(
        f"{BASE_URL}/health", timeout=30
    )
    response.raise_for_status()
    return response.json()


@mcp.tool()
def get_restaurants() -> dict:
    """Retrieve restaurants from the dataset."""
    response = httpx.get(
        f"{BASE_URL}/restaurants", timeout=30
    )
    response.raise_for_status()
    return {"restaurants": response.json()}


@mcp.tool()
def recommend_food(
    text: str,
    city: str = "Bengaluru",
    diet: str = "veg",
    allergens: list[str] | None = None,
    budget: float | None = None
) -> dict:
    """Recommend food based on user preferences and restrictions."""

    payload = {
        "text": text,
        "profile": {
            "city": city,
            "diet": diet,
            "allergens": allergens or [],
            "budget": budget
        }
    }

    response = httpx.post(
        f"{BASE_URL}/chat",
        json=payload,
        timeout=30
    )
    response.raise_for_status()
    return response.json()


@mcp.tool()
def add_to_cart(
    dish_id: str,
    quantity: int = 1,
    diet: str = "veg",
    allergens: list[str] | None = None
) -> dict:
    """Prepare a cart for user review without placing an order."""

    response = httpx.post(
        f"{BASE_URL}/cart/add",
        json={
            "dish_id": dish_id,
            "quantity": quantity,
            "diet": diet,
            "allergens": allergens or []
        },
        timeout=30
    )
    response.raise_for_status()
    return response.json()


@mcp.tool()
def view_cart(cart_id: str) -> dict:
    """Retrieve cart details before user confirmation."""

    response = httpx.get(
        f"{BASE_URL}/cart/{cart_id}",
        timeout=30
    )
    response.raise_for_status()
    return response.json()


if __name__ == "__main__":
    mcp.run(transport="stdio")
