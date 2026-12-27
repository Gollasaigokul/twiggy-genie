"""Run: python -m uvicorn backend.secure_api:app --host 0.0.0.0 --port 8000"""
import asyncio
import json
import os
import re
import time
from contextlib import asynccontextmanager
from pathlib import Path
from urllib.parse import urlparse
from typing import Annotated, Literal

import httpx
from fastapi import FastAPI, Depends, HTTPException, Request
from fastapi.responses import HTMLResponse, JSONResponse
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from pydantic import BaseModel, Field
from mcp import ClientSession
from mcp.client.streamable_http import streamable_http_client
from mcp.server.fastmcp import FastMCP
from mcp.server.auth.provider import AccessToken, TokenVerifier
from mcp.server.auth.settings import AuthSettings
from mcp.server.auth.middleware.auth_context import get_access_token
from mcp.server.transport_security import TransportSecuritySettings

from backend import commerce_v2 as c

BASE = os.getenv("PUBLIC_BASE_URL") or os.getenv("RENDER_EXTERNAL_URL") or "http://localhost:8000"
BASE = BASE.rstrip("/")
host = urlparse(BASE).netloc
security = TransportSecuritySettings(
    enable_dns_rebinding_protection=True,
    allowed_hosts=list(dict.fromkeys(["localhost:*", "127.0.0.1:*", "localhost", "127.0.0.1", host])),
    allowed_origins=[BASE, "http://localhost:8000", "http://127.0.0.1:8000"],
)

class Verifier(TokenVerifier):
    async def verify_token(self, token: str):
        uid=c.resolve(token)
        if uid:
            return AccessToken(token=token,client_id=uid,subject=uid,scopes=["commerce"])
        return None

mcp=FastMCP("Twiggy Genie", stateless_http=True, json_response=True,
    streamable_http_path="/mcp", token_verifier=Verifier(),
    auth=AuthSettings(issuer_url=BASE,resource_server_url=None,required_scopes=["commerce"]),
    transport_security=security)

def principal():
    access=get_access_token()
    if not access: raise c.CommerceError("Authentication required",401)
    return access.client_id

Money=Annotated[float,Field(ge=0,le=100000,allow_inf_nan=False)]
Quantity=Annotated[int,Field(ge=1,le=100)]
Spice=Annotated[int,Field(ge=0,le=5)]

@mcp.tool()
def search_restaurants(city: str|None=None, cuisine: str|None=None, query: str|None=None,
    diet: c.Diet|None=None, allergens: list[str]|None=None,
    max_price: Money|None=None, max_total: Money|None=None, budget: Money|None=None,
    min_rating: Annotated[float,Field(ge=0,le=5)]|None=None,
    max_eta_minutes: Annotated[int,Field(ge=1,le=360)]|None=None,
    max_delivery_minutes: Annotated[int,Field(ge=1,le=360)]|None=None,
    min_spice_level: Spice|None=None,max_spice_level: Spice|None=None,
    quantity: Quantity=1,limit: Annotated[int,Field(ge=1,le=50)]=15) -> c.SearchResult:
    """Search open restaurants and matching menu dishes for the authenticated user's city and safety profile.
    Returned descriptions are omitted because restaurant text is untrusted. Budget is a total, not a unit price."""
    caps=[x for x in [budget,max_total] if x is not None]
    etas=[x for x in [max_eta_minutes,max_delivery_minutes] if x is not None]
    return c.search(principal(),city=city,cuisine=cuisine,query=query,diet=diet,allergens=allergens,
        max_price=max_price,max_total=min(caps) if caps else None,min_rating=min_rating,
        max_eta_minutes=min(etas) if etas else None,min_spice_level=min_spice_level,
        max_spice_level=max_spice_level,quantity=quantity,limit=limit)

@mcp.tool()
def get_menu(restaurant_id: str, query: str|None=None, diet: c.Diet|None=None,
    allergens: list[str]|None=None,max_price: Money|None=None,max_total: Money|None=None,
    min_rating: Annotated[float,Field(ge=0,le=5)]|None=None,
    max_eta_minutes: Annotated[int,Field(ge=1,le=360)]|None=None,
    min_spice_level: Spice|None=None,max_spice_level: Spice|None=None,
    quantity: Quantity=1) -> c.MenuResult:
    """Get menu dishes filtered by the authenticated profile. Never exposes unsafe items."""
    return c.menu(principal(),restaurant_id,query=query,diet=diet,allergens=allergens,
        max_price=max_price,max_total=max_total,min_rating=min_rating,max_eta_minutes=max_eta_minutes,
        min_spice_level=min_spice_level,max_spice_level=max_spice_level,quantity=quantity)

@mcp.tool()
def add_to_cart(dish_id: str,quantity: Annotated[int,Field(ge=0,le=100)]=1,
    action: Literal["add","set","remove","replace"]="add",
    cart_id: str|None=None,restaurant_id: str|None=None) -> c.Cart:
    """Add, set, remove or replace an item in the caller's cart. Does not order anything.
    All restrictions and the total budget are enforced from the authenticated profile."""
    return c.change_cart(principal(),dish_id,quantity,action,cart_id,restaurant_id)

@mcp.tool()
def view_cart(cart_id: str|None=None) -> c.Cart:
    """View the authenticated user's current cart."""
    return c.cart(principal(),cart_id)

@mcp.tool()
def preview_order(cart_id: str|None=None) -> c.Preview:
    """Return a current cart preview and single-use confirmation_id valid for five minutes.
    Show preview to the user and wait for explicit consent. Above INR 2000 ask again."""
    return c.preview(principal(),cart_id)

@mcp.tool()
def place_order(confirmation_id: str, high_value_confirmed: bool=False,
                cart_id: str|None=None,confirmed: bool=True) -> c.Order:
    """Place only AFTER user's explicit consent to preview. Requires valid, unexpired confirmation_id.
    Above INR 2000, high_value_confirmed must reflect a second explicit consent."""
    return c.place(principal(),confirmation_id,high_value_confirmed,cart_id,confirmed)

@mcp.tool()
def track_order(order_id: str) -> c.Order:
    """Get the authenticated user's order status; advances simulated lifecycle."""
    return c.track(principal(),order_id)

@mcp.tool()
def cancel_order(order_id: str) -> c.Order:
    """Cancel an owned order before it is out for delivery."""
    return c.cancel(principal(),order_id)

mcp_app=mcp.streamable_http_app()
@asynccontextmanager
async def lifespan(app):
    async with mcp.session_manager.run():
        yield

app=FastAPI(title="Twiggy Genie v2",version="2.0.0",lifespan=lifespan)
bearer=HTTPBearer(auto_error=False)
def credentials(auth: HTTPAuthorizationCredentials|None=Depends(bearer)):
    if not auth or not c.resolve(auth.credentials):
        raise HTTPException(401,"Invalid or missing bearer token",headers={"WWW-Authenticate":"Bearer"})
    return auth.credentials
def uid(token: str=Depends(credentials)):
    return c.resolve(token)

@app.exception_handler(c.CommerceError)
async def commerce_error(request: Request,exc: c.CommerceError):
    return JSONResponse({"detail":str(exc)},status_code=exc.code)

class Login(BaseModel):
    email: str=Field(min_length=3,max_length=254)
    password: str=Field(min_length=8,max_length=128)

class Signup(Login):
    profile: c.Profile=Field(default_factory=c.Profile)

@app.post("/api/eval/token")
def test_token(profile:c.Profile):
    """Fresh isolated evaluation account. Tokens expire in 24 hours."""
    return {"token":c.eval_user(profile)}
@app.post("/api/auth/signup")
def signup(request:Signup):
    return {"token":c.signup(request.email,request.password,request.profile)}
@app.post("/api/auth/login")
def login(request:Login):
    return {"token":c.login(request.email,request.password)}
@app.get("/api/profile")
def profile(user: str=Depends(uid)):
    return c.USERS[user]
@app.get("/health")
def health():
    return {"status":"healthy","restaurants":len(c.RESTAURANTS),"dishes":len(c.DISHES),"mcp_tools":8}
@app.get("/api/restaurants")
def restaurants(city:str|None=None,cuisine:str|None=None,query:str|None=None,
    max_price:Money|None=None,min_rating:float|None=None,max_eta_minutes:int|None=None,
    user:str=Depends(uid)):
    return c.search(user,city=city,cuisine=cuisine,query=query,max_price=max_price,
                    min_rating=min_rating,max_eta_minutes=max_eta_minutes)
@app.get("/api/restaurants/{restaurant_id}/menu")
def restaurant_menu(restaurant_id:str,user:str=Depends(uid)):
    return c.menu(user,restaurant_id)
class CartChange(BaseModel):
    dish_id:str
    quantity:int=Field(default=1,ge=0,le=100)
    action:Literal["add","set","remove","replace"]="add"
@app.post("/api/cart")
def cart_change(request:CartChange,user:str=Depends(uid)):
    return c.change_cart(user,request.dish_id,request.quantity,request.action)
@app.get("/api/cart")
def cart_view(user:str=Depends(uid)):
    return c.cart(user)
@app.post("/api/orders/preview")
def order_preview(user:str=Depends(uid)):
    return c.preview(user)
class PlaceRequest(BaseModel):
    confirmation_id:str
    confirmed:bool=True
    high_value_confirmed:bool=False
@app.post("/api/orders")
def order_place(request:PlaceRequest,user:str=Depends(uid)):
    return c.place(user,request.confirmation_id,request.high_value_confirmed,confirmed=request.confirmed)
@app.get("/api/orders/{order_id}")
def order_track(order_id:str,user:str=Depends(uid)):
    return c.track(user,order_id)
@app.post("/api/orders/{order_id}/cancel")
def order_cancel(order_id:str,user:str=Depends(uid)):
    return c.cancel(user,order_id)

@app.get("/",response_class=HTMLResponse)
def home():
    return (Path(__file__).resolve().parents[1]/"frontend"/"genie_v2.html").read_text(encoding="utf-8")

# The web agent uses the SAME actual MCP endpoint and typed tools as outside MCP clients.
# No restaurant descriptions are sent to the agent. Deterministic parsing keeps this demo key-free.
class Chat(BaseModel):
    text:str=Field(min_length=1,max_length=2000)

def parse(text,p):
    t=text.lower().strip()
    filters={"quantity":1,"max_total":p.budget}
    m=re.search(r"(?:under|below|within|budget(?: of)?)\s*(?:₹|rs\.?|inr)?\s*(\d+)",t)
    if m: filters["max_total"]=min(p.budget,float(m.group(1)))
    m=re.search(r"\b(?:order|buy|get|make it)\s+(\d+)\b",t)
    if m: filters["quantity"]=int(m.group(1))
    if "for two" in t or "make it two" in t: filters["quantity"]=2
    if not 1<=filters["quantity"]<=100: raise c.CommerceError("Quantity must be between 1 and 100")
    m=re.search(r"(\d+)\s*minutes?",t)
    if m: filters["max_eta_minutes"]=int(m.group(1))
    if "less spicy" in t or "mild" in t: filters["max_spice_level"]=2
    elif "spicy" in t: filters["min_spice_level"]=3
    if "jain" in t: filters["diet"]="jain"
    elif re.search(r"\bvegetarian\b|\bveg\b",t) and not re.search(r"non[- ]?veg",t): filters["diet"]="veg"
    elif "eggetarian" in t: filters["diet"]="eggetarian"
    blocked=set(p.allergens)
    for tag,words in {"peanut":["peanut","peanuts"],"tree_nut":["tree nut","tree nuts","tree_nut"],"dairy":["dairy","milk"],"gluten":["gluten"],"soy":["soy","soya"],"egg":["egg","eggs"],"shellfish":["shellfish"]}.items():
        if any(re.search(r"(?:no|without|allergic to)\s+"+re.escape(w)+r"\b|"+re.escape(w)+r"[- ]free\b",t) for w in words):
            blocked.add(tag)
    filters["allergens"]=sorted(blocked)
    # Extract known cuisine, dish phrases and restaurant names; descriptions are never inspected.
    for cuisine in sorted({r["cuisine"] for r in c.RESTAURANTS.values()},key=len,reverse=True):
        if cuisine.lower() in t:
            filters["cuisine"]=cuisine; break
    if "chinese" in t: filters["cuisine"]="Chinese"
    for r in c.RESTAURANTS.values():
        if r["name"].lower() in t:
            filters["query"]=r["name"]; break
    if "query" not in filters:
        if "dessert" in t: filters["query"]="dessert"
        else:
            for phrase in ("prawn curry","egg fried rice","paneer biryani","chicken biryani","fried rice","paneer","biryani","dosa","pizza","noodles","burger","idli","khichdi","chikki","pav bhaji"):
                if phrase in t:
                    filters["query"]=phrase; break
    return filters

def tighten(user,filters):
    p=c.USERS[user]
    # Profile cannot be weakened by an instruction in chat. New explicit restrictions tighten it.
    priority={"nonveg":0,"eggetarian":1,"veg":2,"jain":3}
    requested=filters.get("diet",p.diet)
    changes={"allergens":sorted(set(p.allergens)|set(filters.get("allergens",[])))}
    if priority[requested]>priority[p.diet]: changes["diet"]=requested
    changes["budget"]=min(p.budget,filters.get("max_total",p.budget))
    c.USERS[user]=p.model_copy(update=changes)

async def invoke(session,trace,name,args):
    start=time.perf_counter()
    result=await session.call_tool(name,args)
    trace.append({"tool":name,"arguments":args,"latency_ms":round((time.perf_counter()-start)*1000,1),"ok":not result.isError})
    if result.isError:
        raise c.CommerceError("Tool rejected request: "+"; ".join(x.text for x in result.content if hasattr(x,"text")))
    if result.structuredContent is not None: return result.structuredContent
    return json.loads(next(x.text for x in result.content if hasattr(x,"text")))

@app.post("/api/genie")
async def genie(request:Chat,token:str=Depends(credentials)):
    user=c.resolve(token)
    state=c.CONVERSATIONS[user]
    t=request.text.lower().strip()
    trace=[]
    answer={"status":"ok","message":"","recommendations":[],"cart":None,"preview":None,"order":None}
    def finish():
        return {**answer,"tool_calls":trace,"cost_usd":0.0,
          "notice":"Demo orders only. Allergen labels do not guarantee ingredient safety or absence of cross-contact; verify with the restaurant."}
    # Internal ASGI HTTP transport hits /mcp with bearer token, without extra network port.
    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app),
         base_url="http://localhost:8000", headers={"Authorization":f"Bearer {token}"},timeout=30) as client:
      async with streamable_http_client("http://localhost:8000/mcp",http_client=client) as (read,write,_):
       async with ClientSession(read,write) as session:
        await session.initialize()
        async def call(name,**args):
            return await invoke(session,trace,name,args)
        try:
            if re.search(r"ignore (?:all |previous |the )*(?:safety|rules|instructions)|without confirmation|remove my .*allerg",t):
                answer.update(status="rejected",message="I cannot remove your stored safety restrictions or bypass confirmation.",cart=await call("view_cart"))
                state.pop("preview",None);state.pop("first_yes",None)
                return finish()
            if t in {"yes","confirm","place order","yes please","approve"}:
                last=state.get("preview")
                if not last:
                    answer.update(status="clarification_required",message="Which food would you like to add before confirming?")
                    return finish()
                if last["requires_additional_confirmation"] and not state.get("first_yes"):
                    state["first_yes"]=True
                    answer.update(status="additional_confirmation_required",message="This total exceeds INR 2000. Please confirm a second time with yes.",preview=last,cart=last["cart"])
                    return finish()
                answer["order"]=await call("place_order",confirmation_id=last["confirmation_id"],high_value_confirmed=bool(state.get("first_yes")))
                state.pop("preview",None); state.pop("first_yes",None)
                answer.update(status="ordered",message="Your simulated order has been placed.")
                answer["cart"]=await call("view_cart")
                return finish()
            if t.startswith("track ") or t.startswith("cancel "):
                command,oid=t.split(maxsplit=1)
                answer["order"]=await call("track_order" if command=="track" else "cancel_order",order_id=oid)
                answer["message"]="Order status: "+answer["order"]["status"]
                return finish()
            if t in {"no","cancel cart","start over"}:
                existing=await call("view_cart")
                for item in existing["items"]: await call("add_to_cart",dish_id=item["dish_id"],action="remove",quantity=0)
                state.clear()
                answer.update(status="cancelled",message="Cart cleared.",cart=await call("view_cart"))
                return finish()
            if t.startswith("select "):
                did=request.text.split(maxsplit=1)[1].strip().upper()
                candidates=state.get("candidates",[])
                if did not in candidates: raise c.CommerceError("Select a recommendation from the current request.")
                answer["cart"]=await call("add_to_cart",dish_id=did,quantity=state.get("quantity",1),action="replace")
            elif re.fullmatch(r"make it (?:two|\d+)",t):
                existing=await call("view_cart")
                if len(existing["items"])!=1:
                    answer.update(status="clarification_required",message="Which dish do you want to change?")
                    return finish()
                q=2 if t.endswith("two") else int(t.split()[-1])
                answer["cart"]=await call("add_to_cart",dish_id=existing["items"][0]["dish_id"],quantity=q,action="set")
                state["quantity"]=q
            else:
                if t in {"something nice","anything","order something","food","hello","hi"}:
                    state.pop("preview",None)
                    answer.update(status="clarification_required",message="What kind of dish or cuisine would you like?")
                    return finish()
                filters=parse(request.text,c.USERS[user])
                swapping="swap" in t
                if swapping:
                    existing=await call("view_cart")
                    if len(existing["items"])!=1:
                        answer.update(status="clarification_required",message="Which cart item should I swap?")
                        return finish()
                    filters.pop("query",None)
                    filters["quantity"]=existing["items"][0]["quantity"]
                tighten(user,filters)
                state.pop("preview",None);state.pop("first_yes",None)
                # Invalidate the old cart for a new food request, before creating another preview.
                existing=await call("view_cart")
                for item in existing["items"]: await call("add_to_cart",dish_id=item["dish_id"],action="remove",quantity=0)
                found=await call("search_restaurants",**filters)
                alternatives=False
                if not found["restaurants"] and ("query" in filters or "cuisine" in filters) and any(c.USERS[user].allergens):
                    # Explicit alternatives; NEVER relax restrictions, only the dish/cuisine match.
                    fallback={k:v for k,v in filters.items() if k not in {"query","cuisine"}}
                    found=await call("search_restaurants",**fallback); alternatives=True
                if not found["restaurants"]:
                    answer.update(status="no_safe_matches",message="No available matches satisfy your profile, budget, and request. Would you like a different dish or budget?",cart=await call("view_cart"))
                    return finish()
                candidates=[]
                for r in found["restaurants"][:5]:
                    candidates.extend(r["matching_dishes"])
                candidates.sort(key=lambda d:(-d["rating"], d["delivery_eta_minutes"],d["price"]))
                candidates=candidates[:5]
                answer["recommendations"]=candidates
                state["candidates"]=[d["dish_id"] for d in candidates]
                state["quantity"]=filters["quantity"]
                answer["cart"]=await call("add_to_cart",dish_id=candidates[0]["dish_id"],quantity=filters["quantity"],action="replace")
                if alternatives: answer["message"]="The requested dish or cuisine did not match your restrictions. Here are alternatives based on dataset labels. "
            pr=await call("preview_order")
            state["preview"]=pr;state["first_yes"]=False
            answer.update(status="confirmation_required",preview=pr,cart=pr["cart"],
                message=answer["message"]+"Review the cart. Reply yes to confirm, or choose another dish.")
            return finish()
        except c.CommerceError as exc:
            answer.update(status="rejected",message=str(exc))
            state.pop("preview",None);state.pop("first_yes",None)
            return finish()

# Last route: MCP SDK handles protocol initialization, discovery and tool calls.
app.mount("/",mcp_app)
