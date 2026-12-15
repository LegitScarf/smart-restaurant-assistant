# Order Functionality — Top 10 Probable SME Questions & Backend Logic Flows

> **Owner Scope:** End-to-End Customer Ordering Experience — Browsing & Filtering Menu Items, Managing the Cart, Placing an Order, Server-Side Price & Stock Verification, Saving Orders to `Database/orders.csv`, and Live Real-Time Order Tracking.

---

## Architecture Snapshot (How Order Flows End-to-End)

```text
Customer React UI (DishCard.jsx -> CartDrawer.jsx -> OrderTrackerModal.jsx)
        │
        │  HTTP JSON via Frontend/src/api/menuApi.js
        ▼
FastAPI Router (Backend/main.py)
  ├── GET  /menu               (Browse dishes)
  ├── POST /orders             (Place a new order -> HTTP 201)
  └── GET  /orders/{order_id}  (Track live kitchen status -> HTTP 200)
        │
        ▼
Pydantic Validation Layer (Backend/models.py)
  ├── OrderItemRequest  (item_id, quantity between 1 and 20)
  ├── OrderCreate       (customer_name, customer_contact, items list)
  └── Order             (id, items snapshot, total_amount, status, created_at)
        │
        ▼
OOP Business Logic Layer (Backend/order_manager.py -> OrderManager)
  ├── Cross-checks every item_id against MenuManager (exists? available? real price?)
  ├── Protects concurrent writes with threading.Lock()
  └── Persists Pandas DataFrame to Database/orders.csv (items serialized as JSON)
```

---

## Question 1: "How does an order get placed from the moment the customer clicks 'Place Order'? Walk me through the complete backend flow."

### Simple Explanation
When a customer fills in their name and contact/address in the Cart Drawer and clicks **Place Order**, the frontend does **not** send prices or totals to the backend—it only sends who the customer is and which `item_id`s and `quantity` values they want. The backend validates the input format, looks up the real prices and stock availability from the live menu, calculates the bill on the server, assigns a unique Order ID (starting from `101`), saves the order to `orders.csv` with initial status `"Placed"`, and returns the confirmed receipt.

### Step-by-Step Backend Flow
1. **Frontend Trigger (`CartDrawer.jsx` -> `menuApi.placeOrder`):**
   Sends an HTTP `POST /orders` request with JSON:
   ```json
   {
     "customer_name": "Arpan",
     "customer_contact": "9876543210 • Flat 402",
     "items": [{ "item_id": 2, "quantity": 2 }, { "item_id": 4, "quantity": 1 }]
   }
   ```
2. **Pydantic Schema Gate (`Backend/models.py` -> `OrderCreate` & `OrderItemRequest`):**
   Before our route function even runs, FastAPI validates the JSON against `OrderCreate`:
   - Automatically strips leading/trailing spaces (`str_strip_whitespace=True`).
   - Ensures `customer_name` and `customer_contact` are not empty (`min_length=1`).
   - Ensures `items` has at least 1 dish (`min_length=1`) and every item's `quantity` is between `1` and `20` (`ge=1, le=20`).
   - If any check fails, FastAPI immediately rejects the request with **`422 Unprocessable Entity`**.
3. **FastAPI Endpoint (`Backend/main.py` -> `create_order` at `POST /orders`):**
   Converts each validated Pydantic `OrderItemRequest` into a plain Python dictionary using `item.model_dump()` and calls `order_manager.create_order(...)`.
4. **Business Logic & Server-Side Pricing (`Backend/order_manager.py` -> `OrderManager.create_order`):**
   - Acquires a thread lock (`with self._lock:`) so two customers ordering at the exact same millisecond cannot clash.
   - Loops through each requested item and calls `self.menu_manager.get_item_by_id(item_id)`:
     - If the dish ID doesn't exist -> raises `ValueError` (mapped to **`400 Bad Request`**).
     - If `menu_item["available"]` is `False` (Sold Out) -> raises `ValueError` (mapped to **`400 Bad Request`**).
   - Pulls the official `price` from `MenuManager`, computes `subtotal = round(price * qty, 2)`, and adds it to `total`.
   - Assigns `order_id = self.next_id` (starts at `101`), increments `self.next_id`, and stamps `created_at` with the current timestamp (`YYYY-MM-DD HH:MM:SS`).
5. **CSV Persistence & HTTP `201 Created` Response:**
   - Serializes the resolved items list into a JSON string (`items_json`) so a multi-item order fits cleanly in one CSV row, appends the row to the Pandas DataFrame (`pd.concat`), and writes it to `Database/orders.csv`.
   - Returns the full `Order` JSON with HTTP status **`201 Created`**. The React app clears the cart, stores the Order ID in `localStorage`, and opens the Live Order Tracker modal.

---

## Question 2: "What happens if a user tries to hack the browser request and send a fake price like ₹1 for a ₹299 Pizza?"

### Simple Explanation
It is **100% impossible** to manipulate prices from the browser because the backend completely ignores client-side prices—in fact, the request schema doesn't even accept a `price` or `total_amount` field!

### Step-by-Step Backend Flow
1. Look at `OrderItemRequest` in `Backend/models.py`:
   ```python
   class OrderItemRequest(BaseModel):
       item_id: int
       quantity: int = Field(..., ge=1, le=20)
   ```
   The client can only submit `item_id` and `quantity`. Any extra `"price": 1.0` field sent by an attacker in Postman or DevTools is ignored/stripped by Pydantic.
2. Inside `OrderManager.create_order()` (`Backend/order_manager.py`), the backend looks up the authoritative dish record directly from `MenuManager` in memory:
   ```python
   menu_item = self.menu_manager.get_item_by_id(int(entry["item_id"]))
   price = float(menu_item["price"])
   subtotal = round(price * qty, 2)
   ```
3. Therefore, `subtotal` and `total_amount` are always computed server-side from `Database/menu.csv`. The frontend cart total is purely for display convenience.

---

## Question 3: "What happens if a dish is in a customer's cart, and right before they click 'Place Order', the Admin marks that dish as Sold Out?"

### Simple Explanation
The backend catches this race condition immediately and **blocks the order** with a clear `400 Bad Request` error telling the customer which specific dish just sold out, instead of letting the kitchen receive an impossible order.

### Step-by-Step Backend Flow
1. In `Backend/main.py`, both `MenuManager` (`manager`) and `OrderManager` (`order_manager = OrderManager(menu_manager=manager)`) share the **exact same `MenuManager` instance** in memory.
2. When the Admin toggles a dish to Sold Out (`PUT /menu/{id}`), `manager.df` immediately updates `available = False`.
3. Seconds later, when the customer submits `POST /orders`, `OrderManager.create_order()` iterates over every item in the cart and checks live availability:
   ```python
   if not menu_item["available"]:
       raise ValueError(f"'{menu_item['name']}' is currently sold out.")
   ```
4. Because this `ValueError` is raised *before* `self.next_id` is incremented or `self.df` is modified, **no partial order is saved** (atomic all-or-nothing validation).
5. `Backend/main.py` catches the `ValueError` and returns `HTTPException(status_code=400, detail="'Tomato Soup' is currently sold out.")`.
6. `CartDrawer.jsx` catches the error from `menuApi.placeOrder()` and displays the exact message in `<div className="form-error">` inside the drawer so the customer can remove the sold-out item and re-submit.

---

## Question 4: "A single order can contain 1 dish or 10 dishes, yet you store orders in a flat CSV file (`orders.csv`). How did you design that without breaking CSV rows?"

### Simple Explanation
Flat CSV files only have rows and columns—they don't natively support nested lists. We solved this cleanly by storing order-level fields (`id`, `customer_name`, `total_amount`, `status`, `created_at`) as normal CSV columns, and serializing the list of ordered dishes into a **JSON string column** named `items_json`.

### Step-by-Step Backend Flow
1. **Writing to CSV (`OrderManager.create_order`):**
   `resolved_items` is a Python list of dictionaries (each containing `item_id`, `name`, `price`, `quantity`, `subtotal`). Before inserting into the Pandas DataFrame, we convert it to a single JSON string:
   ```python
   "items_json": json.dumps(resolved_items)
   ```
   Pandas automatically escapes quotes when writing `orders.csv`, keeping every order strictly on one row.
2. **Reading from CSV (`OrderManager._to_native_dict`):**
   Whenever FastAPI reads an order (`GET /orders` or `GET /orders/{id}`), `_to_native_dict()` parses `items_json` back into a structured Python list using `json.loads()`:
   ```python
   "items": json.loads(str(row["items_json"]))
   ```
3. **Why we store a snapshot (`name`, `price`, `subtotal`) inside `items_json`:**
   Suppose Margherita Pizza costs ₹299 today when Order `#101` is placed, and tomorrow the Admin changes the menu price to ₹349 or deletes the dish. Because Order `#101` saved a **historical snapshot** of the name, price, and subtotal inside `items_json` at purchase time, past receipts and revenue totals remain 100% accurate!

---

## Question 5: "How does Live Order Tracking work without user login accounts or WebSockets?"

### Simple Explanation
We combine **browser `localStorage`** (to remember the customer's recent Order IDs on their device) with **5-second HTTP polling** (`GET /orders/{order_id}`) that automatically stops once the order reaches a final state (`Delivered` or `Cancelled`).

### Step-by-Step Backend & Frontend Flow
1. **Saving Order IDs Locally (`App.jsx`):**
   Since CraveBite is frictionless (no signup wall), when `POST /orders` returns the created order (e.g., `id: 103`), `App.jsx` saves the latest 10 Order IDs in `localStorage` under the key `"cravebite_orders"`. Even if the customer refreshes the page, their order history stays pinned in the navbar (`Track Orders`).
2. **Fetching Live Status (`GET /orders/{order_id}` in `Backend/main.py`):**
   - Calls `order_manager.get_order_by_id(order_id)`.
   - Uses Pandas boolean indexing: `match = self.df[self.df["id"] == order_id]`.
   - If `match.empty`, returns `None`, and FastAPI raises **`404 Not Found`** (`"Order #999 not found."`).
   - Otherwise, converts `match.iloc[0]` via `_to_native_dict()` and returns the `Order` JSON (`200 OK`).
3. **Smart 5-Second Polling (`OrderTrackerModal.jsx`):**
   - While `OrderTrackerModal` is open, a `setInterval` calls `GET /orders/{activeOrderId}` every `5000ms` (5 seconds).
   - As soon as the Admin advances the order in the kitchen (`Placed` -> `Preparing` -> `Out for Delivery` -> `Delivered`), the progress bar updates automatically within 5 seconds.
   - Optimization: Once `latest.status === "Delivered"` or `"Cancelled"`, the modal calls `clearInterval(interval)` so it stops making unnecessary API calls!

---

## Question 6: "What happens if two customers place an order at the exact same instant? How do you prevent duplicate Order IDs or corrupted CSV writes?"

### Simple Explanation
We protect all write operations inside `OrderManager` using Python's **`threading.Lock()`** (`self._lock`) and a **monotonic in-memory counter** (`self.next_id`).

### Step-by-Step Backend Flow
1. In `OrderManager.__init__()`, we create `self._lock = threading.Lock()` and initialize:
   ```python
   self.next_id = 101 if self.df.empty else int(self.df["id"].max()) + 1
   ```
   (Starting Order IDs at `101` makes order numbers look clean and distinct from Menu Item IDs `1–20`).
2. Notice that `create_order` in `Backend/main.py` is declared as a standard `def` route (not `async def`), which FastAPI executes in a threadpool.
3. If Thread A and Thread B call `order_manager.create_order()` simultaneously:
   - Thread A enters `with self._lock:`. Thread B waits at the lock gate.
   - Thread A validates stock, claims `order_id = 101`, increments `self.next_id` to `102`, updates `self.df`, and finishes writing `Database/orders.csv`.
   - Thread A releases the lock.
   - Thread B enters `with self._lock:`, gets `order_id = 102`, and appends cleanly after `101`.
4. Neither thread can overwrite the other's CSV row or get the same Order ID.

---

## Question 7: "Why do you have `_to_native_dict()` in `OrderManager` and `MenuManager` instead of returning the Pandas row directly to FastAPI?"

### Simple Explanation
Pandas stores numbers and booleans using **NumPy data types** (like `numpy.int64`, `numpy.float64`, `numpy.bool_`), not standard Python `int`, `float`, and `bool`. Converting them explicitly prevents JSON serialization crashes and floating-point display bugs.

### Step-by-Step Backend Flow
1. When you index a Pandas DataFrame row (`match.iloc[0]`), `row["id"]` is a `numpy.int64` and `row["total_amount"]` is a `numpy.float64`.
2. Standard Python `json.dumps()` and strict Pydantic serializers can fail or behave unexpectedly on raw NumPy scalar types or `NaN` values.
3. `_to_native_dict(row: pd.Series)` explicitly casts every field to clean Python primitives:
   - `int(row["id"])` -> Python `int`
   - `str(row["customer_name"])` -> Python `str`
   - `json.loads(str(row["items_json"]))` -> Python `list[dict]`
   - `round(float(row["total_amount"]), 2)` -> Python `float` rounded to 2 decimal places (avoiding `369.00000000000006` IEEE floating-point noise).

---

## Question 8: "How do customer menu browsing, category filtering, search, and sorting split responsibility between the Backend and Frontend?"

### Simple Explanation
The backend handles **data serving and category filtering** (`GET /menu?category=...`) plus **static image hosting** (`/images/...`), while the React frontend handles **instant keystroke search, stock filtering, and price/name sorting** in memory using `useMemo` for zero-lag UX.

### Step-by-Step Backend & Frontend Flow
1. **Initial Load (`App.jsx` -> `refreshData`):**
   Fires `Promise.all([menuApi.getMenu("All"), menuApi.getMenu(selectedCategory), menuApi.getStats()])` in parallel so the page loads in one network round-trip.
2. **Backend Category Filter (`GET /menu` -> `MenuManager.get_all_items`):**
   Accepts an optional query parameter `?category=Starter`. In `MenuManager.get_all_items()`, Pandas filters case-insensitively:
   ```python
   if category:
       data = data[data["category"].str.lower() == category.strip().lower()]
   ```
   So `?category=starter` and `?category=Starter` both work identically.
3. **Backend Image Serving (`Backend/main.py` line 64):**
   `app.mount("/images", StaticFiles(directory=MENU_IMAGES_DIR), name="images")` serves the 20 local food photos directly from `menu_images/<file>.jpg`. `resolveImageUrl()` in `menuApi.js` prepends `API_BASE_URL` so images work both locally (`http://127.0.0.1:8000/images/...`) and on Vercel + Render.
4. **Frontend Instant Search & Sort (`App.jsx` -> `displayedItems`):**
   Filters `menuItems` by `searchQuery` (matching dish name or category), `availabilityFilter` (`all`, `available`, `soldout`), and sorts by `price-asc`, `price-desc`, or `name-asc` instantaneously without hitting the server on every keystroke.

---

## Question 9: "What HTTP status codes can the Order endpoints return, and when does each one trigger?"

### Simple Explanation
Our Order endpoints follow strict REST conventions—returning `200`, `201`, `400`, `404`, `422`, or `500` depending on the exact outcome so the frontend always knows whether the client input was bad, the business rule rejected it, or the server had a file error.

### Complete Status Code Breakdown
| Status Code | Endpoint(s) | Exact Backend Trigger |
| :--- | :--- | :--- |
| **`201 Created`** | `POST /orders` | Valid order successfully created and persisted to `Database/orders.csv`. |
| **`200 OK`** | `GET /orders`, `GET /orders/{id}`, `PATCH /orders/{id}/status` | Order(s) fetched or status successfully updated. |
| **`422 Unprocessable Entity`** | `POST /orders`, `PATCH /orders/{id}/status` | **Pydantic schema validation failed** — e.g., empty `customer_name` (`"   "` stripped to `""`), empty `items: []`, `quantity: 0` or `quantity: 25` (violates `ge=1, le=20`), or non-integer `item_id`. |
| **`400 Bad Request`** | `POST /orders`, `PATCH /orders/{id}/status` | **Business rule failed (`ValueError`)** — e.g., ordering a non-existent `item_id` (`999`), ordering a Sold-Out dish, or an invalid status transition (like cancelling an already `Delivered` order). |
| **`404 Not Found`** | `GET /orders/{id}`, `PATCH /orders/{id}/status` | The requested `order_id` does not exist in `orders.csv`. |
| **`500 Internal Server Error`** | `POST /orders`, `PATCH /orders/{id}/status` | **`PermissionError`** when saving `orders.csv` (for example, if someone has `orders.csv` locked open in Microsoft Excel on Windows!). |

---

## Question 10: "Can an order also be placed through the AI Chatbot instead of the Cart Drawer? Does it duplicate the order validation code?"

### Simple Explanation
Yes, customers can place orders either via the **Cart Drawer form** OR conversationally via the **AI Chat Assistant**—and **zero order logic is duplicated**! Both paths funnel into the exact same `order_manager.create_order()` method.

### Step-by-Step Backend Flow
1. In `Backend/main.py`, a single `order_manager` instance is created at startup and passed into both the `/orders` REST routes and `CraveBiteAgent(menu_manager=manager, order_manager=order_manager)`.
2. Whether the customer clicks **Place Order** in `CartDrawer.jsx` (`POST /orders`) or replies **"Yes"** to confirm a staged checkout in `ChatWidget.jsx` (`POST /chat` -> `checkout_node`), both invoke:
   ```python
   order_manager.create_order(customer_name=..., customer_contact=..., items=...)
   ```
3. That guarantees identical server-side price calculation, sold-out checks, thread-safe ID assignment (`#101`, `#102`, ...), and instant visibility in both the Customer Live Order Tracker and the Restaurant Admin Dashboard!
