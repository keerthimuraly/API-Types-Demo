"""
QuickBite - Smart Food Ordering App (demo API server)
=====================================================

A small, real API server for teaching "Types of APIs" (ProITBridge, Module 9).
Run it, open http://127.0.0.1:8000 and every click in the QuickBite app shows
the API request and response behind it.

What it demonstrates
--------------------
  REST ........ /restaurants, /cart, /orders, /payments  (GET, POST, PUT, DELETE)
  API keys .... public, customer, partner and private (internal) access
  Gateway ..... one front door: checks the key, routes to the right API, logs it
  Composite ... /orders/{id}/summary  (order + payment + delivery in one call)
  Webhook ..... the payment provider calls POST /webhooks/payment by itself
  SOAP ........ the Payment API talks to a "bank" in strict XML  (/soap/bank)
  gRPC ........ Order service -> Delivery service AssignRider()  (simulated)
  WebSocket ... /ws/orders/{id} pushes live order status and rider location
  Streaming ... /help/chat streams the help bot's answer word by word
  GraphQL ..... /graphql : ask for exactly the fields you need
  WebRTC ...... /ws/signal/{room} only introduces two browsers (signaling)

Everything is in memory and fictional: no real payments, restaurants or riders.
"""

import asyncio
import hashlib
import hmac
import json
import os
import random
import string
import threading
import time
import urllib.request
import xml.etree.ElementTree as ET
from contextlib import asynccontextmanager
from datetime import datetime
from pathlib import Path
from typing import Dict, List, Optional, Set

try:
    from fastapi import Depends, FastAPI, Request, WebSocket, WebSocketDisconnect
    from fastapi.exceptions import HTTPException
    from fastapi.middleware.cors import CORSMiddleware
    from fastapi.responses import FileResponse, JSONResponse, PlainTextResponse, Response, StreamingResponse
    from fastapi.security import APIKeyHeader
    from pydantic import BaseModel, Field
except ImportError:
    raise SystemExit("\n  Missing packages. Run this first:\n     python -m pip install -r requirements.txt\n")

# ---------------------------------------------------------------------------
# Settings (demo values - never put real secrets in code)
# ---------------------------------------------------------------------------
CUSTOMER_KEY = "qb_customer_demo_key"   # the QuickBite app's key
PARTNER_KEY = "qb_partner_demo_key"     # a restaurant's billing software
INTERNAL_TOKEN = "".join(random.choices(string.ascii_letters + string.digits, k=32))  # never shared
WEBHOOK_SECRET = b"demo_webhook_secret"  # shared with the payment provider

FRONTEND = Path(__file__).resolve().parent.parent / "frontend" / "index.html"

# ---------------------------------------------------------------------------
# Demo data (fictional restaurants in Bengaluru)
# ---------------------------------------------------------------------------
RESTAURANTS = [
    {"id": 101, "name": "Green Bowl Kitchen", "cuisine": "Healthy, Salads", "rating": 4.6, "delivery_time": "25-30 mins",
     "price_for_one": 250, "area": "Indiranagar", "address": "12, 100 Feet Road, Indiranagar, Bengaluru", "emoji": "\U0001F957"},
    {"id": 102, "name": "Burger Barn", "cuisine": "Burgers, Fast food", "rating": 4.4, "delivery_time": "20-25 mins",
     "price_for_one": 200, "area": "Koramangala", "address": "5th Block, Koramangala, Bengaluru", "emoji": "\U0001F354"},
    {"id": 103, "name": "Pizza Piazza", "cuisine": "Pizza, Italian", "rating": 4.5, "delivery_time": "30-35 mins",
     "price_for_one": 300, "area": "HSR Layout", "address": "27th Main, HSR Layout, Bengaluru", "emoji": "\U0001F355"},
    {"id": 104, "name": "Spice Route", "cuisine": "Biryani, North Indian", "rating": 4.3, "delivery_time": "35-40 mins",
     "price_for_one": 350, "area": "Jayanagar", "address": "4th Block, Jayanagar, Bengaluru", "emoji": "\U0001F35B"},
    {"id": 105, "name": "Dosa Corner", "cuisine": "South Indian, Breakfast", "rating": 4.7, "delivery_time": "15-20 mins",
     "price_for_one": 150, "area": "Malleshwaram", "address": "8th Cross, Malleshwaram, Bengaluru", "emoji": "\U0001F965"},
]

MENUS = {
    101: [{"id": 1, "name": "Paneer Power Bowl", "price": 249, "veg": True},
          {"id": 2, "name": "Quinoa Crunch Salad", "price": 229, "veg": True},
          {"id": 3, "name": "Grilled Chicken Bowl", "price": 289, "veg": False},
          {"id": 4, "name": "Cold-pressed Juice", "price": 119, "veg": True}],
    102: [{"id": 11, "name": "Classic Veg Burger", "price": 149, "veg": True},
          {"id": 12, "name": "Crispy Chicken Burger", "price": 189, "veg": False},
          {"id": 13, "name": "Peri-peri Fries", "price": 99, "veg": True},
          {"id": 14, "name": "Chocolate Shake", "price": 129, "veg": True}],
    103: [{"id": 21, "name": "Margherita Pizza", "price": 249, "veg": True},
          {"id": 22, "name": "Farmhouse Pizza", "price": 329, "veg": True},
          {"id": 23, "name": "Garlic Breadsticks", "price": 129, "veg": True},
          {"id": 24, "name": "Tiramisu Cup", "price": 149, "veg": True}],
    104: [{"id": 31, "name": "Hyderabadi Veg Biryani", "price": 249, "veg": True},
          {"id": 32, "name": "Chicken Dum Biryani", "price": 299, "veg": False},
          {"id": 33, "name": "Paneer Tikka", "price": 229, "veg": True},
          {"id": 34, "name": "Gulab Jamun (2 pcs)", "price": 79, "veg": True}],
    105: [{"id": 41, "name": "Masala Dosa", "price": 99, "veg": True},
          {"id": 42, "name": "Ghee Podi Idli", "price": 89, "veg": True},
          {"id": 43, "name": "Filter Coffee", "price": 49, "veg": True},
          {"id": 44, "name": "Rava Kesari", "price": 69, "veg": True}],
}
ITEMS = {item["id"]: {**item, "restaurant_id": rid} for rid, items in MENUS.items() for item in items}
RIDERS = [{"id": "R-17", "name": "Ravi Kumar", "rating": 4.8, "vehicle": "KA-03-EX-2741"},
          {"id": "R-22", "name": "Imran Pasha", "rating": 4.7, "vehicle": "KA-05-HN-9102"},
          {"id": "R-31", "name": "Suresh Gowda", "rating": 4.9, "vehicle": "KA-01-MK-5530"}]
DELIVERY_FEE = 30
DEFAULT_ADDRESS = "Flat 4B, 12th Main, Indiranagar, Bengaluru"

LOCK = threading.Lock()
STATE = {"cart": {"restaurant_id": None, "items": []}, "orders": {}, "next_order_id": 501}


def now() -> str:
    return datetime.now().isoformat(timespec="seconds")


def find_restaurant(rid: int) -> dict:
    for r in RESTAURANTS:
        if r["id"] == rid:
            return r
    raise HTTPException(404, f"Restaurant {rid} not found")


def find_order(oid: int) -> dict:
    order = STATE["orders"].get(oid)
    if not order:
        raise HTTPException(404, f"Order {oid} not found")
    return order


# ---------------------------------------------------------------------------
# Hub: pushes live messages to WebSocket clients (also from background threads)
# ---------------------------------------------------------------------------
class Hub:
    def __init__(self):
        self.channels: Dict[str, Set[WebSocket]] = {}
        self.loop: Optional[asyncio.AbstractEventLoop] = None

    async def join(self, channel: str, ws: WebSocket):
        self.channels.setdefault(channel, set()).add(ws)

    def leave(self, channel: str, ws: WebSocket):
        self.channels.get(channel, set()).discard(ws)

    async def _send(self, channel: str, message: dict, skip: Optional[WebSocket] = None):
        for ws in list(self.channels.get(channel, set())):
            if ws is skip:
                continue
            try:
                await ws.send_text(json.dumps(message))
            except Exception:
                self.leave(channel, ws)

    def publish(self, channel: str, message: dict):
        """Safe to call from any thread."""
        if self.loop is None:
            return
        asyncio.run_coroutine_threadsafe(self._send(channel, message), self.loop)


hub = Hub()
event_counter = {"n": 0}


def emit(kind: str, **data):
    """Send a 'behind the scenes' event to every open QuickBite app (channel 'events')."""
    event_counter["n"] += 1
    hub.publish("events", {"id": event_counter["n"], "kind": kind, "at": now(), **data})


@asynccontextmanager
async def lifespan(app: FastAPI):
    hub.loop = asyncio.get_running_loop()
    print("\n  QuickBite demo API is running")
    print("  App ............ http://127.0.0.1:8000")
    print("  API docs ....... http://127.0.0.1:8000/docs")
    print("  GraphQL ........ http://127.0.0.1:8000/graphql")
    print(f"  Customer key ... {CUSTOMER_KEY}")
    print(f"  Partner key .... {PARTNER_KEY}\n")
    yield


app = FastAPI(
    title="QuickBite API (demo)",
    version="1.0",
    description="Demo API for the QuickBite food ordering app (ProITBridge, Module 9 - Types of APIs). "
                "Public endpoints need no key. Customer endpoints need the header `X-API-Key: qb_customer_demo_key`. "
                "Partner endpoints need `X-API-Key: qb_partner_demo_key`. Everything is fictional.",
    lifespan=lifespan,
)
api_key_header = APIKeyHeader(name="X-API-Key", auto_error=False, description="Customer or partner key")


@app.exception_handler(HTTPException)
async def http_error(request: Request, exc: HTTPException):
    return JSONResponse({"error": exc.detail, "status": exc.status_code}, status_code=exc.status_code)


# ---------------------------------------------------------------------------
# API GATEWAY: one front door for every request
# ---------------------------------------------------------------------------
#  prefix            service name                       access     style
ROUTES = [
    ("/restaurants",  "Restaurant API",                  "public",   "REST"),
    ("/graphql",      "Restaurant API (GraphQL)",        "public",   "GraphQL"),
    ("/cart",         "Cart API",                        "customer", "REST"),
    ("/orders",       "Order API",                       "customer", "REST"),
    ("/payments",     "Payment API",                     "customer", "REST"),
    ("/help",         "Help chat API",                   "customer", "Streaming"),
    ("/partner",      "Partner API",                     "partner",  "REST"),
    ("/internal",     "Delivery API (internal)",         "private",  "REST"),
    ("/webhooks",     "Payment API (webhook)",           "webhook",  "Webhook"),
    ("/soap",         "Bank (outside QuickBite)",        "external", "SOAP"),
    ("/demo",         "Demo helper",                     "public",   "REST"),
    ("/health",       "Gateway",                         "public",   "REST"),
]


def match_route(path: str):
    for prefix, service, access, style in ROUTES:
        if path == prefix or path.startswith(prefix + "/") or path.startswith(prefix + "?"):
            return service, access, style
    return None


def client_name(user_agent: str) -> str:
    ua = (user_agent or "").lower()
    for needle, name in (("postman", "Postman"), ("curl", "curl"), ("demopay", "Payment provider"),
                         ("quickbite-internal", "QuickBite service"), ("python", "Python script"),
                         ("insomnia", "Insomnia"), ("mozilla", "Browser")):
        if needle in ua:
            return name
    return "Client"


@app.middleware("http")
async def gateway(request: Request, call_next):
    route = match_route(request.url.path)
    if route is None or request.method == "OPTIONS":
        return await call_next(request)          # the app page, /docs, CORS preflight...
    service, access, style = route
    if request.url.path.endswith("/summary"):
        access, style = "composite", "REST"
    key = request.headers.get("x-api-key")
    started = time.perf_counter()

    blocked = None
    if access == "customer" and key is None:
        blocked = (401, "Missing API key. Send the header X-API-Key with your app key.")
    elif access == "customer" and key != CUSTOMER_KEY:
        blocked = (403, "This key is not allowed to call the " + service + ".")
    elif access == "partner" and key != PARTNER_KEY:
        blocked = (401 if key is None else 403, "Partner API: only approved partners (with a partner key) can call it.")
    elif access == "private" and request.headers.get("x-internal-token") != INTERNAL_TOKEN:
        blocked = (403, "Private API: only QuickBite's own services can call it. The gateway blocks the outside world.")

    if blocked:
        response = JSONResponse({"error": blocked[1], "status": blocked[0], "blocked_by": "API gateway"}, status_code=blocked[0])
    else:
        response = await call_next(request)

    ms = round((time.perf_counter() - started) * 1000, 1)
    response.headers["X-Gateway-Route"] = service
    response.headers["X-Gateway-Access"] = access
    response.headers["X-API-Style"] = style
    response.headers["X-Response-Time-Ms"] = str(ms)
    who = client_name(request.headers.get("user-agent", ""))
    path = request.url.path + (("?" + request.url.query) if request.url.query else "")
    print(f"[GATEWAY] {who:<17} {request.method:<6} {path:<30} -> {service:<26} {access:<9} {response.status_code}  {ms} ms")
    emit("gateway", method=request.method, path=path, status=response.status_code, ms=ms, service=service,
         access=access, style=style, client=who, request_id=request.headers.get("x-request-id"))
    return response


# CORS is added after the gateway so it wraps it: even blocked (401/403) answers stay readable in a browser.
app.add_middleware(
    CORSMiddleware, allow_origins=["*"], allow_methods=["*"], allow_headers=["*"],
    expose_headers=["X-Gateway-Route", "X-Gateway-Access", "X-API-Style", "X-Response-Time-Ms"],
)


# ---------------------------------------------------------------------------
# App page + health
# ---------------------------------------------------------------------------
@app.get("/", include_in_schema=False)
def app_page():
    if FRONTEND.exists():
        return FileResponse(FRONTEND)
    return PlainTextResponse("QuickBite API is running. Put frontend/index.html next to backend/ to see the app.")


@app.get("/favicon.ico", include_in_schema=False)
def favicon():
    return Response(status_code=204)


@app.get("/health", tags=["Gateway"], summary="Is the server up?")
def health():
    return {"status": "ok", "service": "QuickBite API (demo)", "time": now()}


@app.post("/demo/reset", tags=["Gateway"], summary="Clear cart and orders (for a fresh demo)")
def demo_reset():
    with LOCK:
        STATE["cart"] = {"restaurant_id": None, "items": []}
        STATE["orders"] = {}
        STATE["next_order_id"] = 501
    return {"message": "Demo data cleared. Next order id is 501."}


# ---------------------------------------------------------------------------
# REST - Restaurant API (public: no key needed)
# ---------------------------------------------------------------------------
@app.get("/restaurants", tags=["1. Restaurants (public REST)"], summary="List restaurants")
def list_restaurants(area: Optional[str] = None):
    items = [r for r in RESTAURANTS if not area or r["area"].lower() == area.lower()]
    return {"count": len(items), "restaurants": items}


@app.get("/restaurants/{restaurant_id}", tags=["1. Restaurants (public REST)"], summary="One restaurant's details")
def get_restaurant(restaurant_id: int):
    r = find_restaurant(restaurant_id)
    return {**r, "menu_items": len(MENUS[restaurant_id]), "open_now": True}


@app.get("/restaurants/{restaurant_id}/menu", tags=["1. Restaurants (public REST)"], summary="A restaurant's menu")
def get_menu(restaurant_id: int):
    r = find_restaurant(restaurant_id)
    return {"restaurant_id": r["id"], "restaurant": r["name"], "items": MENUS[restaurant_id]}


# ---------------------------------------------------------------------------
# REST - Cart API (customer key)
# ---------------------------------------------------------------------------
class CartItemIn(BaseModel):
    item_id: int = Field(..., examples=[1])
    qty: int = Field(1, ge=1, le=10)


def cart_view() -> dict:
    cart = STATE["cart"]
    total = sum(i["price"] * i["qty"] for i in cart["items"])
    name = find_restaurant(cart["restaurant_id"])["name"] if cart["restaurant_id"] else None
    return {"restaurant_id": cart["restaurant_id"], "restaurant": name, "items": cart["items"], "item_total": total}


@app.get("/cart", tags=["2. Cart (customer REST)"], summary="See the cart", dependencies=[Depends(api_key_header)])
def get_cart():
    return cart_view()


@app.post("/cart/items", status_code=201, tags=["2. Cart (customer REST)"], summary="Add an item (POST = create)",
          dependencies=[Depends(api_key_header)])
def add_to_cart(body: CartItemIn):
    item = ITEMS.get(body.item_id)
    if not item:
        raise HTTPException(404, f"Menu item {body.item_id} not found")
    with LOCK:
        cart = STATE["cart"]
        note = None
        if cart["restaurant_id"] not in (None, item["restaurant_id"]):
            note = "Your cart had items from another restaurant, so it was cleared."
            cart["items"] = []
        cart["restaurant_id"] = item["restaurant_id"]
        line = next((i for i in cart["items"] if i["item_id"] == item["id"]), None)
        if line:
            line["qty"] += body.qty
        else:
            cart["items"].append({"item_id": item["id"], "name": item["name"], "price": item["price"], "qty": body.qty})
    result = {"message": f"Added {item['name']}", **cart_view()}
    if note:
        result["note"] = note
    return result


@app.delete("/cart/items/{item_id}", tags=["2. Cart (customer REST)"], summary="Remove an item (DELETE = remove)",
            dependencies=[Depends(api_key_header)])
def remove_from_cart(item_id: int):
    with LOCK:
        cart = STATE["cart"]
        before = len(cart["items"])
        cart["items"] = [i for i in cart["items"] if i["item_id"] != item_id]
        if len(cart["items"]) == before:
            raise HTTPException(404, f"Item {item_id} is not in the cart")
        if not cart["items"]:
            cart["restaurant_id"] = None
    return {"message": f"Removed item {item_id}", **cart_view()}


# ---------------------------------------------------------------------------
# REST - Order API (customer key)
# ---------------------------------------------------------------------------
class OrderIn(BaseModel):
    address: Optional[str] = Field(None, examples=[DEFAULT_ADDRESS])


class AddressIn(BaseModel):
    address: str = Field(..., examples=["Flat 9, 3rd Cross, HSR Layout, Bengaluru"])


@app.post("/orders", status_code=201, tags=["3. Orders (customer REST)"], summary="Place an order from the cart",
          dependencies=[Depends(api_key_header)])
def place_order(body: OrderIn = OrderIn()):
    with LOCK:
        cart = STATE["cart"]
        if not cart["items"]:
            raise HTTPException(400, "Your cart is empty. Add an item with POST /cart/items first.")
        oid = STATE["next_order_id"]
        STATE["next_order_id"] += 1
        r = find_restaurant(cart["restaurant_id"])
        item_total = sum(i["price"] * i["qty"] for i in cart["items"])
        order = {
            "order_id": oid,
            "restaurant": {"id": r["id"], "name": r["name"], "area": r["area"]},
            "items": [dict(i) for i in cart["items"]],
            "item_total": item_total, "delivery_fee": DELIVERY_FEE, "total": item_total + DELIVERY_FEE,
            "address": body.address or DEFAULT_ADDRESS,
            "status": "CREATED", "status_label": "Waiting for payment",
            "created_at": now(), "payment": None, "rider": None,
            "timeline": [{"status": "CREATED", "label": "Order placed", "at": now()}],
        }
        STATE["orders"][oid] = order
        STATE["cart"] = {"restaurant_id": None, "items": []}
    return order


@app.get("/orders/{order_id}", tags=["3. Orders (customer REST)"], summary="Order status",
         dependencies=[Depends(api_key_header)])
def get_order(order_id: int):
    return find_order(order_id)


@app.put("/orders/{order_id}/address", tags=["3. Orders (customer REST)"], summary="Change the delivery address (PUT = update)",
         dependencies=[Depends(api_key_header)])
def update_address(order_id: int, body: AddressIn):
    order = find_order(order_id)
    if order["status"] in ("PICKED_UP", "OUT_FOR_DELIVERY", "DELIVERED"):
        raise HTTPException(409, "Too late: the rider already has your order.")
    order["address"] = body.address
    return {"message": "Address updated", "order_id": order_id, "address": order["address"]}


@app.get("/orders/{order_id}/summary", tags=["5. Access types"], summary="Composite API: order + payment + delivery in one call",
         dependencies=[Depends(api_key_header)])
def order_summary(order_id: int):
    order = find_order(order_id)
    return {
        "composite": "One call, three sources: Order API + Payment API + Delivery API",
        "order": {"order_id": order_id, "status": order["status"], "total": order["total"], "restaurant": order["restaurant"]["name"]},
        "payment": order["payment"] or {"status": "NOT_PAID"},
        "delivery": {"rider": order["rider"], "address": order["address"],
                     "eta_min": (order.get("tracking") or {}).get("eta_min")},
    }


# ---------------------------------------------------------------------------
# REST + WEBHOOK + SOAP + gRPC - the payment journey
# ---------------------------------------------------------------------------
class PaymentIn(BaseModel):
    order_id: int = Field(..., examples=[501])
    method: str = Field("UPI", examples=["UPI"])


@app.post("/payments", status_code=202, tags=["4. Payments"], summary="Pay for an order (202 = accepted, result comes by webhook)",
          dependencies=[Depends(api_key_header)])
def create_payment(body: PaymentIn, request: Request):
    order = find_order(body.order_id)
    if order["status"] != "CREATED":
        raise HTTPException(409, f"Order {body.order_id} is already {order['status']}.")
    payment_id = "pay_" + "".join(random.choices(string.ascii_uppercase + string.digits, k=8))
    order["payment"] = {"payment_id": payment_id, "amount": order["total"], "method": body.method, "status": "PENDING"}
    order["status"], order["status_label"] = "PAYMENT_PENDING", "Payment in progress"
    base = str(request.base_url).rstrip("/")
    threading.Thread(target=payment_provider, args=(base, order["order_id"], payment_id, order["total"]), daemon=True).start()
    return {"payment_id": payment_id, "order_id": order["order_id"], "amount": order["total"], "method": body.method,
            "status": "PENDING",
            "next": "The payment provider will call POST /webhooks/payment by itself when the money is captured."}


def payment_provider(base: str, order_id: int, payment_id: str, amount: int):
    """Plays the outside payment provider: after the customer pays, it CALLS US (webhook)."""
    time.sleep(1.8)
    payload = {"event": "payment.captured", "payment_id": payment_id, "order_id": order_id,
               "amount": amount, "currency": "INR", "method": "UPI", "captured_at": now()}
    body = json.dumps(payload).encode()
    signature = "sha256=" + hmac.new(WEBHOOK_SECRET, body, hashlib.sha256).hexdigest()
    req = urllib.request.Request(base + "/webhooks/payment", data=body, method="POST",
                                 headers={"Content-Type": "application/json", "X-QuickBite-Signature": signature,
                                          "User-Agent": "DemoPay-Webhooks/1.0"})
    try:
        urllib.request.urlopen(req, timeout=10).read()
    except Exception as exc:  # keep the demo alive even if something odd happens
        print("[PAYMENT PROVIDER] webhook failed:", exc)


@app.post("/webhooks/payment", tags=["4. Payments"], summary="Webhook: called BY the payment provider, not by the app")
async def payment_webhook(request: Request):
    raw = await request.body()
    expected = "sha256=" + hmac.new(WEBHOOK_SECRET, raw, hashlib.sha256).hexdigest()
    if not hmac.compare_digest(request.headers.get("x-quickbite-signature", ""), expected):
        raise HTTPException(401, "Bad or missing signature. Only the real payment provider can call this webhook.")
    event = json.loads(raw)
    order = find_order(int(event["order_id"]))
    if order["payment"] and order["payment"]["status"] == "CAPTURED":
        return {"received": True, "duplicate": True}
    order["payment"]["status"] = "CAPTURED"
    order["payment"]["captured_at"] = event["captured_at"]
    order["status"], order["status_label"] = "PAID", "Payment successful"
    order["timeline"].append({"status": "PAID", "label": "Payment successful", "at": now()})
    emit("webhook", title="Payment provider called our webhook",
         frm="Payment provider", to="QuickBite Payment API",
         request={"method": "POST", "url": "/webhooks/payment",
                  "headers": {"Content-Type": "application/json", "X-QuickBite-Signature": request.headers.get("x-quickbite-signature", "")[:23] + "...",
                              "User-Agent": "DemoPay-Webhooks/1.0"},
                  "body": event},
         response={"status": 200, "body": {"received": True}}, order_id=order["order_id"])
    hub.publish(f"order:{order['order_id']}", {"type": "status", **tracking_message(order)})
    threading.Thread(target=after_payment, args=(str(request.base_url).rstrip("/"), order["order_id"]), daemon=True).start()
    return {"received": True}


SOAP_REQUEST = """<?xml version="1.0" encoding="UTF-8"?>
<soap:Envelope xmlns:soap="http://schemas.xmlsoap.org/soap/envelope/" xmlns:bank="http://demo-bank.example/settlement">
  <soap:Body>
    <bank:RecordSettlement>
      <bank:PaymentId>{payment_id}</bank:PaymentId>
      <bank:Merchant>QuickBite</bank:Merchant>
      <bank:Amount currency="INR">{amount}</bank:Amount>
    </bank:RecordSettlement>
  </soap:Body>
</soap:Envelope>"""

SOAP_RESPONSE = """<?xml version="1.0" encoding="UTF-8"?>
<soap:Envelope xmlns:soap="http://schemas.xmlsoap.org/soap/envelope/" xmlns:bank="http://demo-bank.example/settlement">
  <soap:Body>
    <bank:RecordSettlementResponse>
      <bank:Status>APPROVED</bank:Status>
      <bank:Reference>{reference}</bank:Reference>
      <bank:PaymentId>{payment_id}</bank:PaymentId>
    </bank:RecordSettlementResponse>
  </soap:Body>
</soap:Envelope>"""

SOAP_FAULT = """<?xml version="1.0" encoding="UTF-8"?>
<soap:Envelope xmlns:soap="http://schemas.xmlsoap.org/soap/envelope/">
  <soap:Body>
    <soap:Fault>
      <faultcode>soap:Client</faultcode>
      <faultstring>{reason}</faultstring>
    </soap:Fault>
  </soap:Body>
</soap:Envelope>"""

WSDL = """<?xml version="1.0" encoding="UTF-8"?>
<!-- The CONTRACT: every SOAP client must follow exactly this shape -->
<definitions name="DemoBankSettlement" targetNamespace="http://demo-bank.example/settlement"
  xmlns="http://schemas.xmlsoap.org/wsdl/" xmlns:soap="http://schemas.xmlsoap.org/wsdl/soap/"
  xmlns:tns="http://demo-bank.example/settlement" xmlns:xsd="http://www.w3.org/2001/XMLSchema">
  <message name="RecordSettlementRequest">
    <part name="PaymentId" type="xsd:string"/>
    <part name="Merchant" type="xsd:string"/>
    <part name="Amount" type="xsd:decimal"/>
  </message>
  <message name="RecordSettlementResponse">
    <part name="Status" type="xsd:string"/>
    <part name="Reference" type="xsd:string"/>
  </message>
  <portType name="SettlementPort">
    <operation name="RecordSettlement">
      <input message="tns:RecordSettlementRequest"/>
      <output message="tns:RecordSettlementResponse"/>
    </operation>
  </portType>
  <binding name="SettlementBinding" type="tns:SettlementPort">
    <soap:binding style="document" transport="http://schemas.xmlsoap.org/soap/http"/>
    <operation name="RecordSettlement"><soap:operation soapAction="RecordSettlement"/></operation>
  </binding>
  <service name="SettlementService">
    <port name="SettlementPort" binding="tns:SettlementBinding">
      <soap:address location="http://127.0.0.1:8000/soap/bank"/>
    </port>
  </service>
</definitions>"""


@app.post("/soap/bank", tags=["6. Other API styles"], summary="SOAP: the bank's older system (XML in, XML out)")
async def bank_soap(request: Request):
    xml = (await request.body()).decode("utf-8", "replace")
    try:
        root = ET.fromstring(xml)
        ns = {"bank": "http://demo-bank.example/settlement"}
        payment_id = root.find(".//bank:PaymentId", ns).text
        root.find(".//bank:Amount", ns)
    except Exception:
        return Response(SOAP_FAULT.format(reason="The envelope does not follow the WSDL contract."),
                        status_code=500, media_type="text/xml")
    reference = "BNK-" + "".join(random.choices(string.digits, k=6))
    return Response(SOAP_RESPONSE.format(reference=reference, payment_id=payment_id), media_type="text/xml")


@app.get("/soap/bank", tags=["6. Other API styles"], summary="The bank's WSDL contract (add ?wsdl)")
def bank_wsdl():
    return Response(WSDL, media_type="text/xml")


def deliver_assign_rider(order: dict) -> dict:
    """Delivery service. In production the Order service would call this over gRPC."""
    rider = random.choice(RIDERS)
    return {**rider, "phone_masked": "+91 9XXXX X" + str(random.randint(1000, 9999))}


def after_payment(base: str, order_id: int):
    try:
        _after_payment(base, order_id)
    except KeyError:
        pass  # the demo was reset while this order was running


def _after_payment(base: str, order_id: int):
    order = STATE["orders"][order_id]
    # 1) SOAP: Payment API records the payment with the bank's older system (real HTTP call, XML)
    time.sleep(0.8)
    soap_body = SOAP_REQUEST.format(payment_id=order["payment"]["payment_id"], amount=order["total"])
    req = urllib.request.Request(base + "/soap/bank", data=soap_body.encode(), method="POST",
                                 headers={"Content-Type": "text/xml; charset=utf-8", "SOAPAction": '"RecordSettlement"',
                                          "User-Agent": "QuickBite-Internal/1.0"})
    try:
        soap_reply = urllib.request.urlopen(req, timeout=10).read().decode()
    except Exception as exc:
        soap_reply = f"<error>{exc}</error>"
    emit("soap", title="Payment API talked to the bank in strict XML", frm="QuickBite Payment API", to="Bank (older system)",
         request={"method": "POST", "url": "/soap/bank", "headers": {"Content-Type": "text/xml", "SOAPAction": "RecordSettlement"},
                  "body": soap_body}, response={"status": 200, "body": soap_reply}, order_id=order_id)

    # 2) gRPC (simulated): Order service asks Delivery service for a rider
    time.sleep(0.9)
    rider = deliver_assign_rider(order)
    order["rider"] = rider
    emit("grpc", title="Order service called Delivery service: AssignRider()", frm="Order service", to="Delivery service",
         request={"rpc": "quickbite.delivery.v1.DeliveryService/AssignRider",
                  "message": {"order_id": order_id, "restaurant_id": order["restaurant"]["id"], "drop_area": "Indiranagar"},
                  "wire": "Protocol Buffers (binary) over HTTP/2"},
         response={"status": "OK", "message": {"rider_id": rider["id"], "name": rider["name"], "eta_min": 24}},
         note="Simulated in this demo: a real system would make this a gRPC call between two services.", order_id=order_id)

    # 3) WebSocket: live tracking updates
    track(order_id)


TRACK_STEPS = [  # (status, label, seconds to wait before it)
    ("CONFIRMED", "Order confirmed", 0.6),
    ("PREPARING", "Restaurant preparing", 3.0),
    ("PICKED_UP", "Rider picked up", 4.0),
    ("OUT_FOR_DELIVERY", "Out for delivery", 1.5),
]
PATH = [(18, 74), (30, 70), (38, 58), (52, 54), (60, 42), (70, 36), (80, 26)]  # rider route on the mini map (0-100)


def tracking_message(order: dict) -> dict:
    t = order.get("tracking") or {}
    return {"order_id": order["order_id"], "status": order["status"], "label": order["status_label"],
            "eta_min": t.get("eta_min"), "rider": order.get("rider"), "location": t.get("location"), "at": now()}


def push(order: dict, kind: str = "status"):
    hub.publish(f"order:{order['order_id']}", {"type": kind, **tracking_message(order)})


def set_status(order: dict, status: str, label: str):
    order["status"], order["status_label"] = status, label
    order["timeline"].append({"status": status, "label": label, "at": now()})
    push(order, "status")


def track(order_id: int):
    order = STATE["orders"].get(order_id)
    if order is None:
        return
    order["tracking"] = {"eta_min": 24, "location": {"x": PATH[0][0], "y": PATH[0][1]}}
    for status, label, wait in TRACK_STEPS:
        time.sleep(wait)
        order["tracking"]["eta_min"] = max(order["tracking"]["eta_min"] - 4, 2)
        set_status(order, status, label)
    # rider moves along the route; each move is pushed over the WebSocket
    steps = 18
    for i in range(1, steps + 1):
        time.sleep(0.75)
        pos = i / steps * (len(PATH) - 1)
        a, b = PATH[int(pos)], PATH[min(int(pos) + 1, len(PATH) - 1)]
        f = pos - int(pos)
        order["tracking"]["location"] = {"x": round(a[0] + (b[0] - a[0]) * f, 1), "y": round(a[1] + (b[1] - a[1]) * f, 1)}
        order["tracking"]["eta_min"] = max(1, round(12 * (1 - i / steps)))
        push(order, "location")
    order["tracking"]["eta_min"] = 0
    set_status(order, "DELIVERED", "Delivered. Enjoy your meal!")


@app.websocket("/ws/orders/{order_id}")
async def ws_order(ws: WebSocket, order_id: int):
    """WebSocket: one handshake, then the server pushes every status change and rider move."""
    await ws.accept()
    channel = f"order:{order_id}"
    await hub.join(channel, ws)
    order = STATE["orders"].get(order_id)
    await ws.send_text(json.dumps({"type": "hello", "message": f"Connected. Live updates for order {order_id} will arrive here.",
                                   **(tracking_message(order) if order else {"order_id": order_id})}))
    emit("ws", title=f"WebSocket opened for order {order_id}", frm="QuickBite app", to="Tracking API", order_id=order_id)
    try:
        while True:
            await ws.receive_text()   # keep the line open; clients may send pings
    except WebSocketDisconnect:
        hub.leave(channel, ws)


@app.websocket("/ws/events")
async def ws_events(ws: WebSocket):
    """Behind-the-scenes feed for the QuickBite app: gateway logs, webhook, SOAP, gRPC events."""
    await ws.accept()
    await hub.join("events", ws)
    try:
        while True:
            await ws.receive_text()
    except WebSocketDisconnect:
        hub.leave("events", ws)


# ---------------------------------------------------------------------------
# Streaming - help chat answers word by word (Server-Sent Events)
# ---------------------------------------------------------------------------
class ChatIn(BaseModel):
    message: str = Field(..., examples=["Where is my order?"])
    order_id: Optional[int] = Field(None, examples=[501])


def bot_answer(message: str, order_id: Optional[int]) -> str:
    text = message.lower()
    order = STATE["orders"].get(order_id) if order_id else None
    if any(w in text for w in ("where", "track", "late", "status", "order")):
        if order:
            rider = (order.get("rider") or {}).get("name", "Your rider")
            eta = (order.get("tracking") or {}).get("eta_min")
            eta_text = f"about {eta} minutes" if eta else "a few minutes"
            return (f"Your order #{order['order_id']} from {order['restaurant']['name']} is now: {order['status_label']}. "
                    f"{rider} will reach you in {eta_text}. You can watch the rider move live on the tracking screen.")
        return "I could not find an active order. Place an order first, then ask me again and I will track it for you."
    if any(w in text for w in ("refund", "cancel", "money")):
        return ("Sorry to hear that! You can cancel before the rider picks up your food. "
                "Refunds go back to your UPI account in 3 to 5 working days.")
    if any(w in text for w in ("veg", "suggest", "hungry", "recommend")):
        return ("Try Dosa Corner for a quick South Indian breakfast, or Green Bowl Kitchen if you want something healthy. "
                "Both deliver in under 30 minutes today.")
    return ("Hi! I am the QuickBite help bot. Ask me where your order is, how refunds work, or what to eat. "
            "Notice how my answer arrives word by word: that is streaming, the same way AI chat apps reply.")


@app.post("/help/chat", tags=["6. Other API styles"], summary="Streaming: the answer arrives in small pieces",
          dependencies=[Depends(api_key_header)])
async def help_chat(body: ChatIn):
    answer = bot_answer(body.message, body.order_id)

    async def stream():
        for word in answer.split(" "):
            yield f"data: {json.dumps({'token': word + ' '})}\n\n"
            await asyncio.sleep(0.09)
        yield "data: [DONE]\n\n"

    return StreamingResponse(stream(), media_type="text/event-stream", headers={"Cache-Control": "no-cache"})


# ---------------------------------------------------------------------------
# WebRTC signaling - the server only introduces the two browsers
# ---------------------------------------------------------------------------
@app.websocket("/ws/signal/{room}")
async def ws_signal(ws: WebSocket, room: str):
    await ws.accept()
    channel = f"signal:{room}"
    await hub.join(channel, ws)
    try:
        while True:
            raw = await ws.receive_text()
            msg = json.loads(raw)
            emit("signal", title=f"Signaling: {msg.get('type')} from {msg.get('from')}", frm=msg.get("from"),
                 to="the other phone", signal_type=msg.get("type"))
            await hub._send(channel, msg, skip=ws)   # relay to the other side, nothing else
    except WebSocketDisconnect:
        hub.leave(channel, ws)


# ---------------------------------------------------------------------------
# Accessibility types: partner and private (internal) APIs
# ---------------------------------------------------------------------------
@app.get("/partner/orders", tags=["5. Access types"], summary="Partner API: a restaurant's billing software pulls its orders",
         dependencies=[Depends(api_key_header)])
def partner_orders(restaurant_id: int = 101):
    r = find_restaurant(restaurant_id)
    orders = [{"order_id": o["order_id"], "items": o["items"], "total": o["total"], "status": o["status"]}
              for o in STATE["orders"].values() if o["restaurant"]["id"] == restaurant_id]
    return {"partner": f"{r['name']} billing software", "restaurant_id": restaurant_id, "orders": orders}


@app.post("/internal/delivery/assign", tags=["5. Access types"], summary="Private API: only QuickBite's own services (gateway blocks you)")
def internal_assign(order_id: int = 501):
    order = find_order(order_id)
    return {"rider": deliver_assign_rider(order)}


# ---------------------------------------------------------------------------
# GraphQL - one endpoint, ask for exactly the fields you need
# ---------------------------------------------------------------------------
try:
    import strawberry
    from strawberry.fastapi import GraphQLRouter

    @strawberry.type
    class MenuItem:
        id: int
        name: str
        price: int
        veg: bool

    @strawberry.type
    class Restaurant:
        id: int
        name: str
        cuisine: str
        rating: float
        delivery_time: str
        price_for_one: int
        area: str
        address: str
        emoji: str

        @strawberry.field
        def menu(self) -> List[MenuItem]:
            return [MenuItem(**i) for i in MENUS[self.id]]

    def to_gql(r: dict) -> "Restaurant":
        return Restaurant(**{k: r[k] for k in ("id", "name", "cuisine", "rating", "delivery_time",
                                               "price_for_one", "area", "address", "emoji")})

    @strawberry.type
    class Query:
        @strawberry.field
        def restaurants(self) -> List[Restaurant]:
            return [to_gql(r) for r in RESTAURANTS]

        @strawberry.field
        def restaurant(self, id: int) -> Optional[Restaurant]:
            return next((to_gql(r) for r in RESTAURANTS if r["id"] == id), None)

    app.include_router(GraphQLRouter(strawberry.Schema(query=Query)), prefix="/graphql", tags=["6. Other API styles"])
except ImportError:
    @app.post("/graphql", tags=["6. Other API styles"])
    def graphql_missing():
        raise HTTPException(501, "GraphQL needs the strawberry-graphql package: pip install strawberry-graphql")


if __name__ == "__main__":
    import sys
    import webbrowser
    import uvicorn
    port = int(os.environ.get("PORT", "8000"))
    if "--open" in sys.argv:   # start.bat / start.sh open the app once the server is up
        threading.Timer(1.5, lambda: webbrowser.open(f"http://127.0.0.1:{port}")).start()
    uvicorn.run(app, host="127.0.0.1", port=port, access_log=False)
