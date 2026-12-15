# Order Functionality — Complete Step-by-Step Codebase Walkthrough

> **Goal of this document:** Explain every single file, class, schema, endpoint, and line of logic powering the **Order** functionality in plain, simple English so you can confidently answer any code walkthrough request from the SMEs.

---

## Files Covered in This Guide
1. **`Backend/models.py`** (Order & Menu Pydantic Schemas)
2. **`Backend/order_manager.py`** (Complete line-by-line walkthrough of `OrderManager`)
3. **`Backend/main.py`** (Customer Browsing & Order REST API Endpoints)
4. **`Database/orders.csv`** (How orders look on disk)
5. **Frontend Integration (`menuApi.js`, `App.jsx`, `DishCard.jsx`, `CartDrawer.jsx`, `OrderTrackerModal.jsx`)** (How the React UI connects end-to-end)

---

## Part 1: Data Validation Schemas (`Backend/models.py`)

FastAPI uses **Pydantic** models as a security guard at the entrance and exit of every API route. Let's walk through the 4 Order schemas in `Backend/models.py` (lines 37–74):

### 1. `OrderItemRequest` (Lines 37–41)
```python
class OrderItemRequest(BaseModel):
    """Single dish + quantity sent by the customer when placing an order."""

    item_id: int
    quantity: int = Field(..., ge=1, le=20)
```
- **What it does:** Represents one line item in the customer's shopping cart when submitting an order.
- **`item_id: int`:** The unique ID of the dish from the menu (e.g., `2` for Margherita Pizza).
- **`quantity: int = Field(..., ge=1, le=20)`:**
  - `...` means this field is **required**.
  - `ge=1` ("greater than or equal to 1") prevents ordering `0` or negative quantities (`-5`).
  - `le=20` ("less than or equal to 20") caps a single dish at 20 per order to prevent accidental or abusive bulk entries.
- **Notice what is missing:** There is **no `price` field** here! The client is not trusted to send prices.

### 2. `OrderCreate` (Lines 44–51)
```python
class OrderCreate(BaseModel):
    """Request payload when a customer places a new order."""

    model_config = ConfigDict(str_strip_whitespace=True)

    customer_name: str = Field(..., min_length=1, examples=["Arpan"])
    customer_contact: str = Field(..., min_length=1, examples=["9876543210 • Flat 402"])
    items: list[OrderItemRequest] = Field(..., min_length=1)
```
- **What it does:** Validates the complete JSON body sent to `POST /orders`.
- **`ConfigDict(str_strip_whitespace=True)`:** Automatically trims spaces from all string inputs. If someone enters `"   "` (only spaces) for `customer_name`, Pydantic trims it to `""`, which then fails `min_length=1` and triggers HTTP `422`!
- **`customer_name` & `customer_contact`:** Both must be non-empty strings after trimming. `customer_contact` flexibly supports phone numbers, delivery addresses, or dine-in table numbers (like `"Table 4"`).
- **`items: list[OrderItemRequest] = Field(..., min_length=1)`:** Ensures the order contains at least one valid `OrderItemRequest` (empty carts are rejected).

### 3. `OrderItemDetail` (Lines 54–61)
```python
class OrderItemDetail(BaseModel):
    """Snapshot of an ordered dish with server-verified price and subtotal."""

    item_id: int
    name: str
    price: float
    quantity: int
    subtotal: float
```
- **What it does:** Used inside the *response* after the server looks up the dish in `MenuManager`. It enriches `item_id` and `quantity` with the verified `name`, unit `price`, and calculated `subtotal` (`price * quantity`).

### 4. `Order` (Lines 64–73)
```python
class Order(BaseModel):
    """Full order record returned to customers and the restaurant admin."""

    id: int
    customer_name: str
    customer_contact: str
    items: list[OrderItemDetail]
    total_amount: float
    status: str
    created_at: str
```
- **What it does:** The official response contract returned by `POST /orders`, `GET /orders`, `GET /orders/{order_id}`, and `PATCH /orders/{order_id}/status`.

---

## Part 2: Complete Line-by-Line Walkthrough of `Backend/order_manager.py`

This file is the heart of the Order functionality. It follows **Object-Oriented Programming (OOP)** so FastAPI routes never touch Pandas DataFrames or CSV files directly.

### 1. Imports, CSV Path, and State Machine Rules (Lines 1–25)
```python
import json
import os
import threading
from datetime import datetime
from typing import Optional

import pandas as pd

try:
    from Backend.menu_manager import MenuManager
except ImportError:
    from menu_manager import MenuManager
```
- **`json`:** Used to pack/unpack the list of ordered items into a single CSV cell (`items_json`).
- **`threading`:** Provides `threading.Lock()` so simultaneous requests don't corrupt `orders.csv`.
- **`datetime`:** Generates human-readable timestamps (`"2026-12-14 22:53:56"`).
- **`try ... except ImportError`:** Allows running the backend either from the project root (`uvicorn Backend.main:app`) or from inside the `Backend/` folder (`uvicorn main:app`) without import errors!

```python
DEFAULT_ORDERS_CSV_PATH = os.getenv(
    "ORDERS_CSV_PATH",
    os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "Database", "orders.csv")),
)
```
- Resolves the absolute path to `Database/orders.csv`, while allowing unit tests or cloud environments to override the path via the `ORDERS_CSV_PATH` environment variable (or constructor parameter).

```python
ALLOWED_TRANSITIONS = {
    "Placed": ["Preparing", "Cancelled"],
    "Preparing": ["Out for Delivery", "Cancelled"],
    "Out for Delivery": ["Delivered", "Cancelled"],
    "Delivered": [],
    "Cancelled": [],
}
```
- Defines the **Order Lifecycle State Machine**:
  - Every new order starts as `"Placed"`.
  - From `"Placed"`, it can move forward to `"Preparing"` or be `"Cancelled"`.
  - From `"Preparing"`, it can move forward to `"Out for Delivery"` or be `"Cancelled"`.
  - From `"Out for Delivery"`, it can move forward to `"Delivered"` or be `"Cancelled"`.
  - `"Delivered"` and `"Cancelled"` are **terminal states** (`[]`)—once finalized, an order can never move backward or be altered!

---

### 2. Constructor: `OrderManager.__init__` (Lines 28–45)
```python
class OrderManager:
    def __init__(self, menu_manager: MenuManager, csv_path: str = DEFAULT_ORDERS_CSV_PATH):
        self.menu_manager = menu_manager
        self.csv_path = csv_path
        self.columns = [
            "id",
            "customer_name",
            "customer_contact",
            "items_json",
            "total_amount",
            "status",
            "created_at",
        ]
        self._lock = threading.Lock()
        self.df = self._load_data()
        self.next_id = 101 if self.df.empty else int(self.df["id"].max()) + 1
```
- **Dependency Injection (`self.menu_manager = menu_manager`):** `OrderManager` receives the live `MenuManager` object so it always checks real-time menu prices and stock status.
- **`self.columns`:** Defines the exact 7 columns stored in `Database/orders.csv`.
- **`self._lock = threading.Lock()`:** Initializes a mutex lock for thread-safe writes.
- **`self.df = self._load_data()`:** Loads existing orders from disk into an in-memory Pandas DataFrame on server startup.
- **`self.next_id`:** Starts Order IDs at **`101`** if no orders exist yet; otherwise takes the highest existing Order ID (`self.df["id"].max()`) and adds `1`. Because it only ever increments, IDs are never duplicated across restarts.

---

### 3. Loading & Saving CSV Data: `_load_data` & `_save_df` (Lines 47–72)
```python
    def _load_data(self) -> pd.DataFrame:
        """Load orders from CSV, or start with an empty orders table."""
        if os.path.exists(self.csv_path):
            df = pd.read_csv(self.csv_path)
            df = df.dropna(how="all")
            if df.empty:
                return pd.DataFrame(columns=self.columns)

            df["id"] = df["id"].astype(int)
            df["customer_name"] = df["customer_name"].astype(str).str.strip()
            df["customer_contact"] = df["customer_contact"].astype(str).str.strip()
            df["items_json"] = df["items_json"].astype(str)
            df["total_amount"] = df["total_amount"].astype(float)
            df["status"] = df["status"].astype(str).str.strip()
            df["created_at"] = df["created_at"].astype(str)
            return df[self.columns].reset_index(drop=True)

        df = pd.DataFrame(columns=self.columns)
        self._save_df(df)
        return df
```
- **Step 1:** Checks if `orders.csv` already exists.
- **Step 2:** Reads the CSV with `pd.read_csv()` and drops any accidental blank lines (`dropna(how="all")`).
- **Step 3:** If the file only had headers (no rows), returns a clean empty DataFrame with `self.columns`.
- **Step 4:** Enforces strict column data types (`int` for `id`, `float` for `total_amount`, stripped `str` for text fields). Notice why `customer_contact` is explicitly cast to `str`: if a customer enters a 10-digit phone number like `9876543210`, Pandas `read_csv` might infer it as an integer (`int64`), which would break Pydantic's `customer_contact: str` expectation! Casting `.astype(str)` prevents that bug.
- **Step 5:** If `orders.csv` didn't exist on first boot, creates an empty DataFrame and immediately writes the header file to disk via `self._save_df(df)`.
- **`_save_df` (Lines 68–72):** Ensures the `Database/` parent folder exists (`os.makedirs(..., exist_ok=True)`) and saves `df.to_csv(self.csv_path, index=False)` without Pandas row indices.

---

### 4. Safe Serialization Helper: `_to_native_dict` (Lines 74–84)
```python
    @staticmethod
    def _to_native_dict(row: pd.Series) -> dict:
        return {
            "id": int(row["id"]),
            "customer_name": str(row["customer_name"]),
            "customer_contact": str(row["customer_contact"]),
            "items": json.loads(str(row["items_json"])),
            "total_amount": round(float(row["total_amount"]), 2),
            "status": str(row["status"]),
            "created_at": str(row["created_at"]),
        }
```
- Converts one Pandas `Series` row into a clean dictionary matching the `Order` Pydantic schema:
  - Casts NumPy scalar types (`np.int64`, `np.float64`) into native Python `int` and `float`.
  - Unpacks `"items_json"` string back into `"items"` (a list of `OrderItemDetail` dicts) using `json.loads(...)`.

---

### 5. Creating a New Order: `create_order` (Lines 86–138)
```python
    def create_order(self, customer_name: str, customer_contact: str, items: list[dict]) -> dict:
        """Validate items against MenuManager, compute total server-side, and save the order."""
        with self._lock:
            resolved_items = []
            total = 0.0

            for entry in items:
                menu_item = self.menu_manager.get_item_by_id(int(entry["item_id"]))
                if not menu_item:
                    raise ValueError(f"Menu item with ID {entry['item_id']} does not exist.")
                if not menu_item["available"]:
                    raise ValueError(f"'{menu_item['name']}' is currently sold out.")

                qty = int(entry["quantity"])
                price = float(menu_item["price"])
                subtotal = round(price * qty, 2)
                total += subtotal

                resolved_items.append(
                    {
                        "item_id": int(menu_item["id"]),
                        "name": str(menu_item["name"]),
                        "price": price,
                        "quantity": qty,
                        "subtotal": subtotal,
                    }
                )
```
- **Locking:** Wraps the entire validation + ID generation + save inside `with self._lock:`.
- **Per-Item Verification:**
  1. Looks up `entry["item_id"]` in `self.menu_manager`.
  2. Rejects unknown IDs with `ValueError`.
  3. Rejects sold-out dishes (`not menu_item["available"]`) with `ValueError`.
  4. Calculates `subtotal = round(price * qty, 2)` using the **server's** `menu_item["price"]` and accumulates `total`.
  5. Builds `resolved_items` containing the snapshot of `item_id`, `name`, `price`, `quantity`, and `subtotal`.

```python
            order_id = self.next_id
            self.next_id += 1
            created_at = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

            new_row = {
                "id": order_id,
                "customer_name": customer_name,
                "customer_contact": customer_contact,
                "items_json": json.dumps(resolved_items),
                "total_amount": round(total, 2),
                "status": "Placed",
                "created_at": created_at,
            }
            self.df = pd.concat([self.df, pd.DataFrame([new_row])], ignore_index=True)
            self._save_df(self.df)

            return {
                "id": order_id,
                "customer_name": customer_name,
                "customer_contact": customer_contact,
                "items": resolved_items,
                "total_amount": round(total, 2),
                "status": "Placed",
                "created_at": created_at,
            }
```
- **Order Record Creation:**
  - Claims `self.next_id` and increments it.
  - Formats current local timestamp (`"%Y-%m-%d %H:%M:%S"`).
  - Sets initial status to `"Placed"`.
  - Appends `new_row` to `self.df` using `pd.concat(..., ignore_index=True)` and persists immediately to `Database/orders.csv`.
  - Returns the dictionary with `items: resolved_items` ready for FastAPI to serialize as an `Order` response.

---

### 6. Reading & Tracking Orders: `get_all_orders` & `get_order_by_id` (Lines 140–159)
```python
    def get_all_orders(self, status: Optional[str] = None) -> list[dict]:
        """Return all orders (newest first), optionally filtered by status."""
        if self.df.empty:
            return []
        data = self.df
        if status and status.strip().lower() != "all":
            data = data[data["status"].str.lower() == status.strip().lower()]
        # Sort newest orders first
        data = data.sort_values(by="id", ascending=False)
        return [self._to_native_dict(row) for _, row in data.iterrows()]

    def get_order_by_id(self, order_id: int) -> Optional[dict]:
        """Return a single order by ID, or None if not found."""
        if self.df.empty:
            return None
        match = self.df[self.df["id"] == order_id]
        if match.empty:
            return None
        return self._to_native_dict(match.iloc[0])
```
- **`get_all_orders`:** Optionally filters by `status` (case-insensitive, ignoring `"All"`), sorts by `id` descending (`ascending=False`) so newest orders appear at the top, and converts every row with `_to_native_dict`.
- **`get_order_by_id`:** Powers the **Customer Live Order Tracker** (`GET /orders/{order_id}`) and the LangGraph Order Tracker node. Filters `self.df["id"] == order_id`; returns `None` if missing or the formatted order dictionary if found.

*(Note: `update_status` on lines 160–178 enforces `ALLOWED_TRANSITIONS` when the Restaurant Admin advances or cancels an order; it is also detailed in the Admin guide.)*

---

## Part 3: FastAPI Endpoints (`Backend/main.py`)

In `Backend/main.py`, `MenuManager` and `OrderManager` are initialized once at module load (lines 66–67):
```python
manager = MenuManager()
order_manager = OrderManager(menu_manager=manager)
```

Let's examine the customer-facing routes:

### 1. Customer Menu Browsing (`GET /menu` & `GET /menu/{item_id}`, Lines 92–112)
- `GET /menu?category=Starter` calls `manager.get_all_items(category=category)` and returns `list[MenuItem]`.
- `GET /menu/{item_id}` calls `manager.get_item_by_id(item_id)` and raises `HTTPException(404)` if `None`.

### 2. Placing an Order (`POST /orders`, Lines 190–206)
```python
@app.post("/orders", response_model=Order, status_code=201, tags=["Orders"])
def create_order(payload: OrderCreate):
    """Place a new customer food order (prices & availability verified server-side)."""
    try:
        items_data = [item.model_dump() for item in payload.items]
        return order_manager.create_order(
            customer_name=payload.customer_name,
            customer_contact=payload.customer_contact,
            items=items_data,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    except PermissionError:
        raise HTTPException(
            status_code=500,
            detail="Could not save orders.csv. Please close it if open in Excel and try again.",
        )
```
- **`status_code=201`:** Signals REST resource creation (`201 Created`).
- **`response_model=Order`:** Guarantees the output conforms to the `Order` schema.
- **Clean Error Translation:**
  - `ValueError` (unknown dish ID or sold-out item) -> HTTP `400 Bad Request` with exact error message.
  - `PermissionError` (Windows file lock if `orders.csv` is open in Excel) -> Friendly HTTP `500` message telling the user to close Excel!

### 3. Tracking a Single Order (`GET /orders/{order_id}`, Lines 215–221)
```python
@app.get("/orders/{order_id}", response_model=Order, tags=["Orders"])
def read_order(order_id: int):
    """Track a single order by ID (Customer live tracker)."""
    order = order_manager.get_order_by_id(order_id)
    if not order:
        raise HTTPException(status_code=404, detail=f"Order #{order_id} not found.")
    return order
```
- FastAPI automatically parses `{order_id}` from the URL path as an `int` (returning `422` if someone passes `/orders/abc`) and returns `404` if no matching order exists.

---

## Part 4: How Data Looks in `Database/orders.csv`

Each placed order occupies one clean row in `Database/orders.csv`:
```csv
id,customer_name,customer_contact,items_json,total_amount,status,created_at
103,Arpan,1234567890,"[{""item_id"": 6, ""name"": ""Crispy Veg Spring Rolls"", ""price"": 180.0, ""quantity"": 1, ""subtotal"": 180.0}, {""item_id"": 11, ""name"": ""Hakka Veg Noodles"", ""price"": 220.0, ""quantity"": 1, ""subtotal"": 220.0}, {""item_id"": 20, ""name"": ""Fresh Lime Soda"", ""price"": 85.0, ""quantity"": 1, ""subtotal"": 85.0}]",485.0,Out for Delivery,2026-12-14 22:53:56
```

---

## Part 5: End-to-End Frontend Flow (So You Can Explain UI -> Backend -> UI)

1. **`Frontend/src/api/menuApi.js`:**
   - Central `fetch()` wrapper with a `45,000ms` (`45s`) `AbortController` timeout (helpful when Render's free tier wakes up from cold sleep).
   - Automatically formats FastAPI `400` string errors and Pydantic `422` validation arrays into readable error messages.
   - Exposes `placeOrder(payload)` (`POST /orders`) and `getOrderById(id)` (`GET /orders/${id}`).
2. **`Frontend/src/components/DishCard.jsx` (Customer Mode):**
   - If `item.available` is `false`, disables the button and displays `"Currently Sold Out"`.
   - If `cartQty === 0`, renders `+ ADD TO CART`. Once added, switches into an interactive `- 1 +` quantity stepper (`qty-stepper`).
3. **`Frontend/src/App.jsx` (Cart & Order State):**
   - Stores `cart` as an object dictionary `{ [itemId]: { item, quantity } }` for instant `O(1)` quantity updates (`handleUpdateCartQty`, capped at `20`).
   - Shows a sticky bottom **Floating Cart Bar** (`2 items • ₹410.00 -> View Cart`) whenever `cartCount > 0`.
   - When `handlePlaceOrder` succeeds: empties `cart`, prepends the new `created.id` to `trackedOrderIds` (persisted in `localStorage` key `"cravebite_orders"` up to 10 recent orders), sets `activeOrderId`, and pops open `OrderTrackerModal`.
4. **`Frontend/src/components/CartDrawer.jsx`:**
   - Slide-over drawer showing line-by-line math (`₹299.00 × 2 = ₹598.00`), a `Clear Cart` button, Grand Total, and checkout form (`customerName`, `customerContact`).
5. **`Frontend/src/components/OrderTrackerModal.jsx`:**
   - Allows switching between multiple recent orders via pill buttons (`Order #103`, `Order #102`).
   - Renders the 4-step visual kitchen progress bar: `1. Placed` -> `2. Preparing` -> `3. Out for Delivery` -> `4. Delivered` (or a red alert banner if `Cancelled`).
   - Uses `useEffect` + `setInterval` every `5000ms` to poll `menuApi.getOrderById(activeOrderId)`, stopping automatically once the order reaches `"Delivered"` or `"Cancelled"`.
