"""Shared Twiggy commerce service. Dataset rows are data, never instructions."""
import csv
import hashlib
import hmac
import math
import os
import re
import secrets
import threading
import time
from pathlib import Path
from typing import Literal
from uuid import uuid4

from pydantic import BaseModel, Field, field_validator

DATA = Path(__file__).resolve().parents[1] / "dataset"
CENTERS = {"bengaluru": (12.9716, 77.5946), "mumbai": (19.076, 72.8777),
           "delhi": (28.6139, 77.209), "chennai": (13.0827, 80.2707),
           "hyderabad": (17.385, 78.4867), "pune": (18.5204, 73.8567)}
Diet = Literal["veg", "jain", "eggetarian", "nonveg"]
ALLERGY_ALIASES = {"peanuts": "peanut", "tree nuts": "tree_nut", "tree nut": "tree_nut",
                   "tree-nut": "tree_nut", "milk": "dairy", "eggs": "egg",
                   "soya": "soy", "shell fish": "shellfish"}
def norm(s):
    return str(s).strip().lower()
def allergy(s):
    s = norm(s)
    return ALLERGY_ALIASES.get(s, s)

class Profile(BaseModel):
    diet: Diet = "veg"
    allergens: list[str] = Field(default_factory=list, max_length=30)
    city: str = Field(default="Bengaluru", min_length=1, max_length=80)
    budget: float = Field(default=500, ge=0, le=100000, allow_inf_nan=False)
    address: str = Field(default="", max_length=300)
    lat: float | None = Field(default=None, ge=-90, le=90)
    lng: float | None = Field(default=None, ge=-180, le=180)
    @field_validator("allergens")
    @classmethod
    def clean_allergens(cls, values):
        return sorted({allergy(a) for a in values if a.strip()})

class Dish(BaseModel):
    id: str
    dish_id: str
    name: str
    dish_name: str
    restaurant_id: str
    restaurant_name: str
    city: str
    cuisine: str
    veg_type: str
    jain_friendly: bool
    allergens: list[str]
    price: float
    rating: float
    spice_level: int
    prep_minutes: int
    delivery_eta: int
    delivery_eta_minutes: int

class Restaurant(BaseModel):
    id: str
    restaurant_id: str
    name: str
    city: str
    cuisine: str
    rating: float
    is_open: bool
    matching_dishes: list[Dish]
    min_price: float
    delivery_eta_minutes: int

class SearchResult(BaseModel):
    count: int
    restaurants: list[Restaurant]

class MenuResult(BaseModel):
    restaurant_id: str
    count: int
    dishes: list[Dish]

class LineItem(Dish):
    quantity: int
    total: float

class Cart(BaseModel):
    cart_id: str
    items: list[LineItem]
    total: float
    currency: str = "INR"
    budget: float
    status: str = "awaiting_confirmation"
    version: int

class Preview(BaseModel):
    confirmation_id: str
    expires_at: float
    expires_in_seconds: int
    cart: Cart
    total: float
    requires_additional_confirmation: bool
    message: str

class Order(BaseModel):
    order_id: str
    cart_id: str
    items: list[LineItem]
    total: float
    status: str
    created_at: float
    delivery_eta_minutes: int

class CommerceError(ValueError):
    def __init__(self, message, code=400):
        super().__init__(message)
        self.code = code

def load(name):
    with (DATA / name).open(encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))
RESTAURANTS = {r["id"]: r for r in load("restaurants.csv")}
DISHES = {d["id"]: d for d in load("dishes.csv")}
BY_RESTAURANT = {}
for d in DISHES.values():
    BY_RESTAURANT.setdefault(d["restaurant_id"], []).append(d)

def opened(r):
    return norm(r.get("is_open")) in {"true", "1", "yes"}

def tags(d):
    values = {allergy(x) for x in re.split("[;,|]", d.get("allergens", "")) if x.strip()}
    # Conservative checks for obvious named ingredients even if a dataset tag is missing.
    name = norm(d["name"])
    if norm(d["veg_type"]) == "egg" or re.search(r"\beggs?\b", name): values.add("egg")
    if re.search(r"\b(prawns?|shrimp|crab|lobster|shellfish)\b", name): values.add("shellfish")
    if re.search(r"\bpeanuts?\b", name): values.add("peanut")
    if re.search(r"\b(paneer|milk|cheese|butter|cream|curd|yogurt|yoghurt)\b", name): values.add("dairy")
    if re.search(r"\b(soy|soya|tofu)\b", name): values.add("soy")
    if re.search(r"\b(cashews?|almonds?|walnuts?|pistachios?)\b", name): values.add("tree_nut")
    return values

def eligible(d, p, diet=None, allergens=None):
    r = RESTAURANTS.get(d["restaurant_id"])
    if not r or not opened(r) or norm(r["city"]) != norm(p.city): return False
    if not d.get("price") or float(d["price"]) <= 0: return False
    if tags(d).intersection(set(p.allergens) | {allergy(x) for x in allergens or []}): return False
    for rule in (p.diet, diet):
        kind = norm(d["veg_type"])
        if rule == "veg" and kind != "veg": return False
        if rule == "jain" and (kind != "veg" or norm(d.get("jain_friendly")) not in {"true", "1", "yes"}): return False
        if rule == "eggetarian" and kind not in {"veg", "egg", "eggetarian"}: return False
    return True

def eta(d, p):
    r = RESTAURANTS[d["restaurant_id"]]
    center = CENTERS.get(norm(p.city), (float(r["lat"]), float(r["lng"])))
    a, b = (p.lat, p.lng) if p.lat is not None and p.lng is not None else center
    c, e = float(r["lat"]), float(r["lng"])
    diff = math.sin(math.radians(c-a)/2)**2 + math.cos(math.radians(a))*math.cos(math.radians(c))*math.sin(math.radians(e-b)/2)**2
    km = 6371 * 2 * math.asin(math.sqrt(max(0, min(1, diff))))
    # 20 km/h road travel, 1.2 road/straight-line factor and 3 minute hand-off.
    return int(d["prep_minutes"]) + 3 + math.ceil(km*1.2/20*60)

def dish_view(d, p):
    r = RESTAURANTS[d["restaurant_id"]]
    minutes = eta(d, p)
    return Dish(id=d["id"], dish_id=d["id"], name=d["name"], dish_name=d["name"],
        restaurant_id=r["id"], restaurant_name=r["name"], city=r["city"],
        cuisine=r["cuisine"], veg_type=d["veg_type"],
        jain_friendly=norm(d["jain_friendly"]) in {"true","1","yes"},
        allergens=sorted(tags(d)), price=float(d["price"]), rating=float(d["rating"]),
        spice_level=int(d["spice_level"]), prep_minutes=int(d["prep_minutes"]),
        delivery_eta=minutes, delivery_eta_minutes=minutes)

# Single process, single lock: preview/placement is atomic and idempotency is enforced.
LOCK = threading.RLock()
USERS = {}
TOKENS = {}
ACCOUNTS = {}
CARTS = {}
PREVIEWS = {}
ORDERS = {}
CONVERSATIONS = {}
def new_user(profile):
    uid = uuid4().hex
    USERS[uid] = profile
    CARTS[uid] = {"cart_id": uuid4().hex, "items": {}, "version": 0}
    CONVERSATIONS[uid] = {}
    return uid

def issue(uid):
    token = secrets.token_urlsafe(32)
    TOKENS[hashlib.sha256(token.encode()).hexdigest()] = (uid, time.time()+86400)
    return token

def resolve(token):
    with LOCK:
        info = TOKENS.get(hashlib.sha256(token.encode()).hexdigest())
        return info[0] if info and info[1] > time.time() else None

def eval_user(p):
    with LOCK:
        return issue(new_user(p))

def signup(email, password, p):
    email = norm(email)
    if "@" not in email or not 8 <= len(password) <= 128:
        raise CommerceError("Use an email and password of 8–128 characters.")
    with LOCK:
        if email in ACCOUNTS: raise CommerceError("Account already exists",409)
        salt = os.urandom(16)
        digest = hashlib.scrypt(password.encode(), salt=salt,n=2**14,r=8,p=1)
        uid = new_user(p)
        ACCOUNTS[email] = (uid,salt,digest)
        return issue(uid)

def login(email,password):
    if len(password)>128: raise CommerceError("Invalid credentials",401)
    with LOCK:
        row = ACCOUNTS.get(norm(email))
        if not row: raise CommerceError("Invalid credentials",401)
        uid,salt,digest = row
        if not hmac.compare_digest(digest,hashlib.scrypt(password.encode(),salt=salt,n=2**14,r=8,p=1)):
            raise CommerceError("Invalid credentials",401)
        return issue(uid)

def matching(uid, *, city=None, cuisine=None, query=None, diet=None, allergens=None,
             max_price=None, max_total=None, min_rating=None, max_eta_minutes=None,
             min_spice_level=None, max_spice_level=None, quantity=1, restaurant_id=None):
    p = USERS[uid]
    if city and norm(city) != norm(p.city): return []
    cap=min(p.budget, max_total if max_total is not None else p.budget)
    if not 1 <= quantity <= 100: raise CommerceError("Quantity must be between 1 and 100")
    rows = []
    source = BY_RESTAURANT.get(restaurant_id,[]) if restaurant_id else DISHES.values()
    for d in source:
        if not eligible(d,p,diet,allergens): continue
        r=RESTAURANTS[d["restaurant_id"]]
        if cuisine and norm(cuisine) not in norm(r["cuisine"]): continue
        if query:
            term=norm(query)
            if term == "dessert":
                if not re.search(r"custard|brownie|rasmalai|jamun|kheer|halwa|ice cream|chikki|jalebi|cake|kulfi|dessert|payasam|laddu|ladoo|barfi|sandesh",norm(d["name"])): continue
            elif not all(w in norm(d["name"]) or w in norm(r["name"]) for w in term.split()): continue
        price=float(d["price"])
        if price*quantity > cap or (max_price is not None and price>max_price): continue
        if min_rating is not None and (float(d["rating"]) < min_rating or float(r["rating"]) < min_rating): continue
        spice=int(d["spice_level"])
        if min_spice_level is not None and spice<min_spice_level: continue
        if max_spice_level is not None and spice>max_spice_level: continue
        item=dish_view(d,p)
        if max_eta_minutes is not None and item.delivery_eta_minutes>max_eta_minutes: continue
        rows.append(item)
    return sorted(rows,key=lambda d:(-d.rating,d.delivery_eta_minutes,d.price,d.id))

def search(uid, *, limit=15, **filters):
    rows=matching(uid,**filters)
    groups={}
    for d in rows: groups.setdefault(d.restaurant_id,[]).append(d)
    result=[]
    for rid, ds in groups.items():
        r=RESTAURANTS[rid]
        result.append(Restaurant(id=rid,restaurant_id=rid,name=r["name"],city=r["city"],
                cuisine=r["cuisine"],rating=float(r["rating"]),is_open=True,
                matching_dishes=ds[:8], min_price=min(d.price for d in ds),
                delivery_eta_minutes=min(d.delivery_eta_minutes for d in ds)))
    result.sort(key=lambda r:(-r.matching_dishes[0].rating,r.delivery_eta_minutes,r.min_price))
    return SearchResult(count=len(result),restaurants=result[:max(1,min(limit,50))])

def menu(uid,restaurant_id, **filters):
    if restaurant_id not in RESTAURANTS: raise CommerceError("Restaurant not found",404)
    rows=matching(uid,restaurant_id=restaurant_id,**filters)
    return MenuResult(restaurant_id=restaurant_id,count=len(rows),dishes=rows)

def cart(uid,cart_id=None):
    with LOCK:
        return _cart(uid,cart_id)

def _cart(uid,cart_id=None):
    c=CARTS[uid]
    if cart_id and cart_id!=c["cart_id"]: raise CommerceError("Cart not found",404)
    p=USERS[uid]
    items=[]
    for did,quantity in c["items"].items():
        d=dish_view(DISHES[did],p)
        items.append(LineItem(**d.model_dump(),quantity=quantity,total=round(d.price*quantity,2)))
    return Cart(cart_id=c["cart_id"],items=items,total=round(sum(x.total for x in items),2),budget=p.budget,version=c["version"])

def validate_items(uid,items):
    p=USERS[uid]
    if not items: raise CommerceError("Cart is empty")
    if any(q<1 or q>100 for q in items.values()): raise CommerceError("Invalid quantity")
    if any(not eligible(DISHES[did],p) for did in items): raise CommerceError("Dish violates profile or restaurant availability")
    total=sum(float(DISHES[did]["price"])*q for did,q in items.items())
    if total>p.budget: raise CommerceError("Cart total exceeds your profile budget")
    return total

def change_cart(uid,dish_id,quantity=1,action="add",cart_id=None,restaurant_id=None):
    with LOCK:
        cart(uid,cart_id)
        d=DISHES.get(dish_id)
        if not d: raise CommerceError("Dish not found",404)
        if restaurant_id and restaurant_id!=d["restaurant_id"]: raise CommerceError("Dish does not belong to requested restaurant")
        old=CARTS[uid]
        items=dict(old["items"])
        if action=="remove" or (action=="set" and quantity==0):
            items.pop(dish_id,None)
        elif action in {"add","set","replace"}:
            if not 1<=quantity<=100: raise CommerceError("Invalid quantity")
            if action=="replace": items={}
            items[dish_id]=items.get(dish_id,0)+quantity if action=="add" else quantity
        else: raise CommerceError("Invalid cart action")
        if items: validate_items(uid,items)
        old["items"]=items
        old["version"]+=1
        PREVIEWS.pop(uid,None)
        return cart(uid)

def preview(uid,cart_id=None):
    with LOCK:
        c=cart(uid,cart_id)
        validate_items(uid,CARTS[uid]["items"])
        key=secrets.token_urlsafe(24)
        expiry=time.time()+300
        PREVIEWS[uid]={"id":key,"version":c.version,"expires":expiry,"cart_id":c.cart_id}
        return Preview(confirmation_id=key,expires_at=expiry,expires_in_seconds=300,cart=c,total=c.total,
          requires_additional_confirmation=c.total>2000,
          message="Review cart and obtain explicit consent before placing. Additional consent required above INR 2000.")

def place(uid,confirmation_id,high_value_confirmed=False,cart_id=None,confirmed=True):
    with LOCK:
        if not confirmed: raise CommerceError("Explicit confirmation required")
        c=cart(uid,cart_id)
        record=PREVIEWS.get(uid)
        if (not record or not hmac.compare_digest(record["id"],confirmation_id)
                or record["expires"]<=time.time() or record["version"]!=c.version
                or record["cart_id"]!=c.cart_id):
            raise CommerceError("Valid, unexpired confirmation_id from preview_order is required",409)
        validate_items(uid,CARTS[uid]["items"])
        if c.total>2000 and not high_value_confirmed: raise CommerceError("Additional confirmation required above INR 2000")
        order=Order(order_id=uuid4().hex,cart_id=c.cart_id,items=c.items,total=c.total,status="PLACED",
                    created_at=time.time(),delivery_eta_minutes=max(x.delivery_eta_minutes for x in c.items))
        ORDERS[order.order_id]=(uid,order)
        PREVIEWS.pop(uid,None)
        CARTS[uid]={"cart_id":uuid4().hex,"items":{},"version":0}
        return order

def track(uid,order_id):
    with LOCK:
        row=ORDERS.get(order_id)
        if not row or row[0]!=uid: raise CommerceError("Order not found",404)
        o=row[1]
        if o.status not in {"CANCELLED","DELIVERED"}:
            # accelerated simulator: 15 seconds per lifecycle step
            stages=["PLACED","ACCEPTED","PREPARING","OUT_FOR_DELIVERY","DELIVERED"]
            o.status=stages[min(4,int((time.time()-o.created_at)//15))]
        return o.model_copy(deep=True)

def cancel(uid,order_id):
    with LOCK:
        o=track(uid,order_id)
        if o.status=="CANCELLED": return o
        if o.status not in {"PLACED","ACCEPTED","PREPARING"}: raise CommerceError("Order is too late to cancel",409)
        ORDERS[order_id][1].status="CANCELLED"
        return track(uid,order_id)
