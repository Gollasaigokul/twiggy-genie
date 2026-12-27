
import streamlit as st
import requests

API = "http://127.0.0.1:8000"

st.set_page_config(
    page_title="Twiggy Genie",
    page_icon="🍔",
    layout="wide"
)

st.title("🍔 Twiggy Genie")
st.caption("Your intelligent food ordering assistant")

def api_post(path, payload):
    try:
        response = requests.post(
            API + path,
            json=payload,
            timeout=30
        )
        response.raise_for_status()
        return response.json()
    except requests.RequestException as e:
        st.error(f"Backend error: {e}")
        return None

# Session state
defaults = {
    "recommendations": [],
    "cart": None,
    "order": None,
    "message": "",
    "profile": None
}

for key, value in defaults.items():
    if key not in st.session_state:
        st.session_state[key] = value

# User preferences
with st.sidebar:
    st.header("👤 Your Preferences")

    city = st.selectbox(
        "City",
        ["Bengaluru", "Mumbai", "Delhi",
         "Hyderabad", "Pune", "Chennai"]
    )

    diet = st.selectbox(
        "Diet",
        ["veg", "nonveg", "jain"]
    )

    allergens = st.multiselect(
        "Food Allergies",
        ["peanut", "tree_nut", "dairy",
         "gluten", "soy", "egg", "shellfish"]
    )

    budget = st.number_input(
        "Maximum Budget (₹)",
        min_value=50,
        max_value=10000,
        value=300,
        step=50
    )

    st.divider()
    st.success("Safety-first food recommendations")

    if st.button("Reset Session"):
        for key, value in defaults.items():
            st.session_state[key] = value
        st.rerun()

profile = {
    "city": city,
    "diet": diet,
    "allergens": allergens,
    "budget": budget
}

# Invalidate old recommendations when preferences change
if st.session_state.profile != profile:
    st.session_state.recommendations = []
    st.session_state.cart = None
    st.session_state.order = None
    st.session_state.message = ""
    st.session_state.profile = profile

st.subheader("💬 Ask Genie")

query = st.text_input(
    "What would you like to eat?",
    placeholder="Spicy vegetarian food under 300"
)

if st.button("Find Food", type="primary"):
    if not query.strip():
        st.warning("Please enter your food request.")
    else:
        st.session_state.recommendations = []
        st.session_state.cart = None
        st.session_state.order = None
        st.session_state.message = ""

        with st.spinner("Genie is finding your food..."):
            data = api_post("/chat", {
                "text": query,
                "profile": profile
            })

        if data:
            st.session_state.message = data.get(
                "message", ""
            )
            st.session_state.recommendations = data.get(
                "recommendations", []
            )

if st.session_state.message:
    st.info(st.session_state.message)

# Recommendations
if st.session_state.recommendations:
    st.subheader("🍽️ Recommended for You")

    for dish in st.session_state.recommendations:
        with st.container(border=True):
            col1, col2, col3 = st.columns([3, 2, 1])

            with col1:
                st.markdown(f"### {dish['dish_name']}")
                st.write(dish.get("restaurant_name", ""))
                st.caption(dish.get("city", ""))

            with col2:
                st.write(f"⭐ Rating: {dish.get('rating')}")
                st.write(f"🔥 Spice: {dish.get('spice_level')}")
                st.write(
                    f"⏱️ Prep: {dish.get('prep_minutes')} min"
                )
                st.write(
                    f"Allergens: {dish.get('allergens') or 'None listed'}"
                )

            with col3:
                st.metric(
                    "Total",
                    f"₹{dish.get('total', dish.get('price'))}"
                )

                if st.button(
                    "Add to Cart",
                    key=dish["dish_id"]
                ):
                    cart = api_post("/cart/add", {
                        "dish_id": dish["dish_id"],
                        "quantity": dish.get("quantity", 1),
                        "diet": diet,
                        "allergens": allergens
                    })

                    if cart and "cart_id" in cart:
                        st.session_state.cart = cart
                        st.session_state.order = None
                        st.rerun()

# Cart
if st.session_state.cart:
    cart = st.session_state.cart

    st.divider()
    st.subheader("🛒 Your Cart")

    st.write("Dish:", cart.get("dish_name"))
    st.write("Quantity:", cart.get("quantity"))
    total = float(cart.get("total", 0))
    st.metric("Order Total", f"₹{total:.2f}")

    st.warning(
        "Allergen filtering uses dataset labels only. "
        "Confirm ingredients and cross-contact risks "
        "with the restaurant."
    )

    confirmed = st.checkbox(
        "I confirm this order",
        key=f"confirm_{cart['cart_id']}"
    )

    extra_confirmed = True

    if total > 2000:
        st.warning("This order exceeds ₹2,000.")
        extra_confirmed = st.checkbox(
            "I additionally approve this high-value order",
            key=f"extra_{cart['cart_id']}"
        )

    if total > budget:
        st.error("Cart total exceeds your selected budget.")

    if st.button(
        "Place Order",
        type="primary",
        disabled=(
            not confirmed
            or not extra_confirmed
            or total > budget
        )
    ):
        order = api_post("/orders", {
            "cart_id": cart["cart_id"],
            "confirmed": True
        })

        if order:
            if order.get("status") == "confirmed":
                st.session_state.order = order
                st.session_state.cart = None
                st.session_state.recommendations = []
                st.rerun()
            else:
                st.warning(order)

# Order result
if st.session_state.order:
    st.success("🎉 Order placed successfully!")
    st.write(
        "Order ID:",
        st.session_state.order.get("order_id")
    )

st.divider()
st.caption(
    "Twiggy Genie | AI-powered food ordering | "
    "Safety-first commerce prototype"
)
