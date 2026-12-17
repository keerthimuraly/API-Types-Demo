# QuickBite – Smart Food Ordering App (API demo)

ProITBridge · Module 9 – Types of APIs · practical demonstration

QuickBite is a small, fictional food-ordering app with a **real API server** behind it.
Students tap through the app (restaurants → menu → cart → order → pay → live tracking) while a
panel beside the phone shows **every API request and response** as it happens.

All eight API styles from the deck appear in one flow:

| Style | One word | Where it shows up in QuickBite |
|---|---|---|
| REST | Simple | Restaurants, menu, cart, orders: `GET` `POST` `PUT` `DELETE` |
| SOAP | Strict | After payment, the Payment API records it with the "bank" in XML |
| gRPC | Fast | Order service → Delivery service `AssignRider()` (simulated, see below) |
| GraphQL | Exact | Home → "Light cards · GraphQL", or the GraphQL box in the lab |
| Webhook | Notify | About 2 s after you pay, the payment provider calls `POST /webhooks/payment` |
| WebSocket | Live | Tracking screen: status and rider location pushed on one open line |
| Streaming | Word by word | Tracking → Help chat |
| WebRTC | Direct | Tracking → Call rider (the server only introduces the two phones) |

It also shows **API access**: public, customer key, partner key, private (internal) and a composite API,
all checked by an **API gateway** that logs every request in the terminal.

---

## What's in the folder

```
quickbite-demo/
├── start.bat                  ← Windows: double-click to run
├── start.sh                   ← macOS / Linux: ./start.sh
├── quickbite.http             ← all requests, to send from VS Code (REST Client)
├── .vscode/                   ← press F5 in VS Code to start the server
├── backend/
│   ├── main.py                ← the API server (FastAPI, one file, commented)
│   └── requirements.txt
├── frontend/
│   └── index.html             ← the QuickBite app + API inspector (served by the server)
└── postman/
    └── QuickBite.postman_collection.json   ← 24 ready requests
```

---

## Step 1 – One-time setup (about 5 minutes)

1. Install **Python 3.10 or newer** from python.org.
   On Windows, tick **"Add python.exe to PATH"** on the first screen of the installer.
2. Unzip `quickbite-demo.zip` anywhere (for example, your Desktop).
3. (For the Postman part) install **Postman** from postman.com.

The first start downloads three Python packages, so do it once **before class** with internet on.

## Step 2 – Start the demo

- **Windows:** double-click `start.bat`
- **macOS / Linux:** open a terminal in the folder and run `./start.sh`
- **By hand (any OS):**
  ```
  cd backend
  python -m pip install -r requirements.txt
  python main.py
  ```
  then open **http://127.0.0.1:8000**

The browser opens the QuickBite app. The pill at the top right should say **LIVE · 127.0.0.1:8000**.
Keep the terminal window visible: it prints one `[GATEWAY]` line for every request
(who called, which API, which access level, status code, time).

Useful pages while the server runs:

| Page | URL |
|---|---|
| QuickBite app + inspector | http://127.0.0.1:8000 |
| Interactive API docs (Swagger) | http://127.0.0.1:8000/docs |
| GraphQL playground (GraphiQL) | http://127.0.0.1:8000/graphql |
| Bank's SOAP contract (WSDL) | http://127.0.0.1:8000/soap/bank?wsdl |

### Or run it in VS Code

1. **File → Open Folder** → choose `quickbite-demo`. Accept the popup that offers the
   recommended extensions (Python, Python Debugger, REST Client).
2. First time only: **Terminal → New Terminal**, then
   ```
   python -m pip install -r backend/requirements.txt
   ```
   (if `python` is not found, use `py` instead).
3. Press **F5** (or **Run → Start Debugging**) and pick **QuickBite API server** if asked.
   The server starts in VS Code's terminal and the app opens in your browser.
   Without F5: in the terminal run `cd backend` then `python main.py`.
4. To send requests from inside VS Code, open `quickbite.http` and click **Send Request**
   above any request. Request 8 (place order) saves the order id for the requests after it.
5. Stop with the red square in the debug toolbar (or **Ctrl+C** in the terminal).

Teaching extra: open `backend/main.py`, put a breakpoint (click left of the line number) inside
`place_order`, then tap **Place order** in the app. VS Code pauses on the server line that is
handling the request, so students can see the order arrive.

> **No Python on the class PC?** Open `frontend/index.html` directly in Chrome or Edge.
> The pill then says **DEMO MODE · simulated**: same screens and the same requests and responses,
> answered by a simulator built into the page. Postman needs the real server.

## Step 3 – Run the class demo (about 30 minutes)

Before you start, click **Reset demo** (top right) so the first order is #501.
Each step lists what to click, what students see, and the slide it connects to.

**1. The request–response loop · REST · slide 5 (How APIs work)**
The app loads restaurants on open: `GET /restaurants` → `200 OK` with JSON.
Point at the strip at the top: *QuickBite app → API gateway → Restaurant API*, then the
**Request** pane (method, URL, headers) and the **Response** pane (status, headers, JSON body).

**2. The four verbs · REST · slide 7**
- Tap **Green Bowl Kitchen** → `GET /restaurants/101` and `GET /restaurants/101/menu`
- Tap **ADD +** twice on a dish, once on the juice → `POST /cart/items` → **201 Created**
- Tap the bin next to the juice → `DELETE /cart/items/4`
- **View cart** → `GET /cart` → **Place order** → `POST /orders` → **201 Created**, order #501
- **Change address** → `PUT /orders/501/address`

**3. Who is allowed to call? · API access · slide 6**
- Switch **API key** (top bar) to **No key** and tap **ADD +** on any dish →
  **401**, blocked by the gateway (the strip turns red). Try **Wrong key** → **403**. Switch back to **Customer app key**.
- Open **Access & API lab** (bottom tabs):
  public (no key needed) · partner key → **200** · customer key on the partner API → **403** ·
  private internal API → **403** · composite summary (after an order exists).

**4. Pay and watch what happens behind the scenes · slide 8 (API gateway)**
Tap **Pay ₹… with UPI · demo** → `POST /payments` → **202 Accepted** (accepted, the result comes later).
Without anyone clicking, the call log fills up:
1. **Webhook** – the payment provider calls `POST /webhooks/payment` by itself (with a signature)
2. **SOAP** – the Payment API sends an XML envelope to the bank, behind the gateway
3. **gRPC** – Order service calls Delivery service `AssignRider()`, inside QuickBite
4. **WebSocket** – the tracking screen opens and starts receiving pushed messages

**5. Live tracking · WebSocket**
Click the **WebSocket** row in the call log: its messages keep arriving as the rider moves.
Tap **Check status (REST)** to compare: with REST the app has to *ask*; with the WebSocket the server *tells*.

**6. Exact data · GraphQL**
Back on Home, switch on **Light cards · GraphQL**: the query asks only for name, emoji, rating and
delivery time, so cuisine and price never arrive. In the lab, edit the query (add `priceForOne`,
or `menu { name price }`) and run it again.

**7. Word by word · Streaming**
Tracking → **Help chat** → "Where is my order?" The answer arrives in chunks (Server-Sent Events);
the inspector lists each chunk.

**8. Direct · WebRTC**
Tracking → **Call rider**. The steps show the offer and answer passing through the signaling server.
Then a direct phone-to-phone connection opens and the messages no longer touch the server.
The demo sends text, so no microphone is needed.

**9. The same API from Postman**
Import the collection (next section) and send requests folder by folder.
Every Postman request also appears in the QuickBite call log as **Postman → …**,
and in the terminal: one server, many clients.

**10. Wrap up · Takeaway**
Scroll the call log: one app, one gateway, many APIs, each style used for the job it fits.

## Step 4 – Postman

1. Postman → **Import** → choose `postman/QuickBite.postman_collection.json`.
2. Run the folders in order: **0. Start fresh → 1 → 2 → 3 → 4 → 5 → 6**.
   - The collection's variables hold `baseUrl`, `customerKey`, `partnerKey` and `orderId`.
   - **Place the order** saves the new order id into `orderId` automatically (see its *Tests* tab).
   - Each request has a status-code test, so students see green ticks in **Test Results**.
3. WebSocket in Postman: **New → WebSocket**, URL `ws://127.0.0.1:8000/ws/orders/501`, **Connect**,
   then pay for order 501 (in the app or with the *Pay* request) and watch the messages arrive.

curl works too. In the app, pick any request and click **Copy as curl**.

## API reference

| Method | Path | Access | Style | What it does |
|---|---|---|---|---|
| GET | `/restaurants` | public | REST | List restaurants |
| GET | `/restaurants/{id}` | public | REST | One restaurant |
| GET | `/restaurants/{id}/menu` | public | REST | Its menu |
| GET | `/cart` | customer key | REST | See the cart |
| POST | `/cart/items` | customer key | REST | Add an item `{"item_id": 1, "qty": 2}` |
| DELETE | `/cart/items/{item_id}` | customer key | REST | Remove an item |
| POST | `/orders` | customer key | REST | Place an order from the cart → 201 |
| GET | `/orders/{id}` | customer key | REST | Order status |
| PUT | `/orders/{id}/address` | customer key | REST | Change the address |
| GET | `/orders/{id}/summary` | customer key | REST, composite | Order + payment + delivery in one call |
| POST | `/payments` | customer key | REST | Start payment → 202, result arrives by webhook |
| POST | `/webhooks/payment` | signature | Webhook | Called by the payment provider, not by the app |
| POST | `/soap/bank` | – | SOAP | The bank's older system, XML in and out |
| GET | `/soap/bank?wsdl` | – | SOAP | The bank's contract |
| POST | `/graphql` | public | GraphQL | Ask for exact fields |
| POST | `/help/chat` | customer key | Streaming | Help bot answer, word by word |
| GET | `/partner/orders?restaurant_id=101` | partner key | REST | A restaurant's billing software |
| POST | `/internal/delivery/assign` | private | REST | Always blocked from outside |
| WS | `/ws/orders/{id}` | – | WebSocket | Live status and rider location |
| WS | `/ws/signal/{room}` | – | WebRTC signaling | Introduces two browsers |
| POST | `/demo/reset` | public | REST | Clear cart and orders |

Keys go in the header **`X-API-Key`**: customer `qb_customer_demo_key`, partner `qb_partner_demo_key`.

## What is real and what is simulated

- **Real:** the HTTP API, the API keys and gateway checks, status codes, the webhook (a real HTTP call
  with an HMAC signature), the SOAP exchange (real XML over HTTP), GraphQL (Strawberry), the WebSocket,
  streaming (Server-Sent Events) and the WebRTC connection between two peers in the browser.
- **Simulated:** the gRPC call is a normal function call shown the way gRPC would carry it.
  The payment provider, the bank, the riders and the help bot are played by the server itself.
  No money moves and no real restaurant or person is involved.
- In DEMO MODE (no server), the page simulates all of the above in the browser.

## Troubleshooting

| Problem | Fix |
|---|---|
| `python` is not recognised | Reinstall Python and tick "Add python.exe to PATH", or try `py main.py` |
| `Missing packages` | `python -m pip install -r requirements.txt` inside `backend` |
| Port 8000 already in use | Close the other program, or run `set PORT=8001` (Windows) / `PORT=8001` (mac) before `python main.py`, then open that port and change `baseUrl` in Postman |
| The pill says DEMO MODE although the server runs | Open the app from http://127.0.0.1:8000 (not the file), then click the pill to look again |
| Swagger or GraphiQL page is blank | Those pages load their scripts from the internet; the app itself works offline |
| Call rider says "simulated" | That network blocked the direct path; real apps then use a relay (TURN) server |
| Windows firewall asks about Python | Allow it on private networks (the server only listens on this PC) |

Restaurants, riders and payments are fictional. Use the app for teaching only.
