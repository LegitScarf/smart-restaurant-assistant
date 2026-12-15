# Admin Functionality — Complete Step-by-Step Codebase Walkthrough

> **Goal of this document:** Walk through every single file, class, method, route, and schema powering the **Restaurant Admin** functionality (`MenuManager`, Admin API endpoints, Order Queue management, NumPy statistics, and Admin UI integration) in simple, easy-to-present language.

---

## Files Covered in This Guide
1. **`Backend/models.py`** (Admin Menu & Order Status Pydantic Schemas)
2. **`Backend/menu_manager.py`** (Complete line-by-line walkthrough of `MenuManager`, Pandas CRUD, & NumPy Analytics)
3. **`Backend/order_manager.py`** (Admin Order Listing & Status Transition methods)
4. **`Backend/main.py`** (CORS, Static Images, Admin Menu CRUD, Analytics, RAG Sync Hook, & Admin Order Routes)
5. **Frontend Integration (`AdminPinModal.jsx`, `AdminOrders.jsx`, `DishModal.jsx`, `DeleteModal.jsx`, `DishCard.jsx`)**

---

## Part 1: Admin Pydantic Schemas (`Backend/models.py`)

### 1. `MenuItemCreate` (Lines 6–20)
```python
class MenuItemCreate(BaseModel):
    """Schema for creating or updating a menu item (request body)."""

    model_config = ConfigDict(str_strip_whitespace=True)

    name: str = Field(..., min_length=1, examples=["Paneer Tikka"])
    category: str = Field(..., min_length=1, examples=["Starter"])
    price: float = Field(..., gt=0, examples=[250.0])
    available: bool = True
    image: Optional[str] = ""
    description: Optional[str] = ""
    spice_level: Optional[str] = ""
    flavor_tags: Optional[str] = ""
    ingredients: Optional[str] = ""
```
- **Purpose:** Validates incoming JSON for both `POST /menu` (Add Dish) and `PUT /menu/{item_id}` (Edit Dish / Toggle Availability).
- **`str_strip_whitespace=True`:** Trims accidental spaces around `"  Veg Manchurian  "` -> `"Veg Manchurian"`. Also prevents blank names like `"   "` (becomes `""`, failing `min_length=1` with HTTP `422`).
- **`price: float = Field(..., gt=0)`:** Enforces `price > 0` (`gt` = strictly greater than). Zero or negative prices (`-50.0`) are rejected automatically with HTTP `422`.
- **Optional Metadata Fields:** `image`, `description`, `spice_level`, `flavor_tags`, and `ingredients` default to `""` so the Admin can quickly add a dish with just Name, Category, and Price, or optionally supply rich culinary metadata for RAG.

### 2. `MenuItem` (Lines 22–26)
```python
class MenuItem(MenuItemCreate):
    """Schema for returning a menu item with its unique ID (response body)."""

    id: int
```
- Uses **OOP Inheritance**: inherits all 9 fields of `MenuItemCreate` and adds the server-generated `id: int`.

### 3. `MenuStats` (Lines 28–35)
```python
class MenuStats(BaseModel):
    """Schema for summary price statistics across the menu."""

    total_items: int
    avg_price: float
    min_price: float
    max_price: float
```
- Contract for `GET /menu/stats`, ensuring all 4 NumPy-computed analytics metrics are returned as clean numbers.

### 4. `OrderStatusUpdate` (Lines 76–80)
```python
class OrderStatusUpdate(BaseModel):
    """Payload used by the restaurant admin to advance or cancel an order."""

    status: Literal["Preparing", "Out for Delivery", "Delivered", "Cancelled"]
```
- Contract for `PATCH /orders/{order_id}/status`. Using `typing.Literal` restricts the Admin to the 4 valid target statuses at the schema level.

---

## Part 2: Complete Line-by-Line Walkthrough of `Backend/menu_manager.py`

`MenuManager` encapsulates 100% of menu storage, validation, CRUD operations, and NumPy price statistics.

### 1. Imports, Default Path, and Seed Data (Lines 1–177)
```python
import os
import threading
from typing import Optional

import numpy as np
import pandas as pd

DEFAULT_CSV_PATH = os.getenv(
    "CSV_PATH",
    os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "Database", "menu.csv")),
)
```
- Computes the absolute file path to `Database/menu.csv` regardless of which folder `uvicorn` is launched from, while supporting `CSV_PATH` overrides.
- **`SEED_MENU_ITEMS` (Lines 13–174):** Contains the 20 curated dishes across 4 categories (`5 Starters`, `7 Main Courses`, `5 Desserts`, `3 Beverages`), each enriched with local `/images/<dish>.jpg`, `description`, `spice_level` (`None`, `Mild`, `Medium`, `Spicy`), `flavor_tags`, and `ingredients`.
- **`TEXT_METADATA_COLS` (Line 176):**
  ```python
  TEXT_METADATA_COLS = ["image", "description", "spice_level", "flavor_tags", "ingredients"]
  ```
  Keeps the 5 optional string metadata column names in one constant list to avoid repeating column names across `_load_data` and `_to_native_dict`.

---

### 2. Constructor: `MenuManager.__init__` (Lines 179–189)
```python
class MenuManager:
    def __init__(self, csv_path: str = DEFAULT_CSV_PATH):
        self.csv_path = csv_path
        self.columns = ["id", "name", "category", "price", "available"] + TEXT_METADATA_COLS
        self._lock = threading.Lock()
        self.df = self._load_data()
        # Monotonic ID counter prevents reusing IDs after deletions
        self.next_id = 1 if self.df.empty else int(self.df["id"].max()) + 1
```
- **`self.columns`:** Defines the 10-column schema of `menu.csv`.
- **`self._lock = threading.Lock()`:** Ensures thread-safe mutations when multiple Admin or API requests arrive concurrently.
- **`self.df = self._load_data()`:** Loads `menu.csv` into an in-memory Pandas DataFrame once at startup (making reads ultra-fast in RAM).
- **`self.next_id`:** Sets the next ID to `max(id) + 1` (e.g., `21` on the 20-item starter menu), or `1` if empty. Never decrements on delete.

---

### 3. Loading, Cleaning & Auto-Seeding CSV Data: `_load_data` & `_save_data` (Lines 190–223)
```python
    def _load_data(self) -> pd.DataFrame:
        if os.path.exists(self.csv_path):
            df = pd.read_csv(self.csv_path)
            df = df.dropna(how="all")
            if df.empty:
                return pd.DataFrame(columns=self.columns)

            df["id"] = df["id"].astype(int)
            df["name"] = df["name"].astype(str).str.strip()
            df["category"] = df["category"].astype(str).str.strip()
            df["price"] = df["price"].astype(float)
            df["available"] = df["available"].astype(bool)
            for col in TEXT_METADATA_COLS:
                if col not in df.columns:
                    df[col] = ""
                df[col] = df[col].astype(object).fillna("").astype(str).str.strip()
            return df[self.columns].reset_index(drop=True)

        # Seed initial 20-item menu on first run
        df = pd.DataFrame(SEED_MENU_ITEMS, columns=self.columns)
        parent_dir = os.path.dirname(self.csv_path)
        if parent_dir:
            os.makedirs(parent_dir, exist_ok=True)
        df.to_csv(self.csv_path, index=False)
        return df
```
- **Why `fillna("")` on `TEXT_METADATA_COLS` is critical:** When Pandas reads an empty cell (`""`) from a CSV file, it converts it to `NaN` (Not-a-Number, a `float`)! If `NaN` were passed to FastAPI expecting a `str`, Pydantic would crash with a response validation error. `.fillna("").astype(str).str.strip()` converts every `NaN` safely back to `""`.
- **Self-healing seed:** If `menu.csv` does not exist yet, creates the directory and writes all 20 `SEED_MENU_ITEMS` to disk automatically.
- **`_save_data` (Lines 217–222):** Persists `self.df.to_csv(self.csv_path, index=False)` after every `add_item`, `update_item`, or `delete_item`.

---

### 4. Converting Pandas Rows to Safe Python Dicts: `_to_native_dict` (Lines 224–237)
```python
    @staticmethod
    def _to_native_dict(row: pd.Series) -> dict:
        result = {
            "id": int(row["id"]),
            "name": str(row["name"]),
            "category": str(row["category"]),
            "price": float(row["price"]),
            "available": bool(row["available"]),
        }
        for col in TEXT_METADATA_COLS:
            val = row.get(col, "")
            result[col] = "" if pd.isna(val) else str(val)
        return result
```
- Converts NumPy types (`np.int64`, `np.float64`, `np.bool_`) into standard Python `int`, `float`, `bool`, and `str`, double-checking `pd.isna(val)` so `NaN` can never leak into JSON responses.

---

### 5. Read Operations: `get_all_items` & `get_item_by_id` (Lines 239–252)
- **`get_all_items(category=None)`:** If `category` is passed, filters using vectorized Pandas string matching (`data["category"].str.lower() == category.strip().lower()`), then converts rows to native dicts.
- **`get_item_by_id(item_id)`:** Filters `self.df[self.df["id"] == item_id]`. Returns `None` if `match.empty`, else `_to_native_dict(match.iloc[0])`.

---

### 6. Create Operation: `add_item` (Lines 253–285)
```python
    def add_item(self, name: str, category: str, price: float, available: bool = True, ...) -> dict:
        with self._lock:
            if not self.df.empty and (self.df["name"].str.lower() == name.lower()).any():
                raise ValueError(f"Item '{name}' already exists in the menu.")

            new_item = {
                "id": self.next_id,
                "name": name,
                "category": category,
                "price": float(price),
                "available": bool(available),
                "image": str(image or ""),
                "description": str(description or ""),
                "spice_level": str(spice_level or ""),
                "flavor_tags": str(flavor_tags or ""),
                "ingredients": str(ingredients or ""),
            }
            self.next_id += 1
            self.df = pd.concat([self.df, pd.DataFrame([new_item])], ignore_index=True)
            self._save_data()
            return new_item
```
- Thread-locked (`with self._lock:`).
- Case-insensitive duplicate check prevents adding `"tomato soup"` if `"Tomato Soup"` already exists.
- Assigns monotonic `self.next_id`, increments counter, appends via `pd.concat`, saves CSV, and returns `new_item`.

---

### 7. Update Operation: `update_item` (Lines 287–326)
```python
    def update_item(self, item_id: int, name: str, category: str, price: float, available: bool, ...) -> Optional[dict]:
        with self._lock:
            mask = self.df["id"] == item_id
            if not mask.any():
                return None

            duplicate_mask = (self.df["name"].str.lower() == name.lower()) & (~mask)
            if duplicate_mask.any():
                raise ValueError(f"Another item named '{name}' already exists in the menu.")

            existing = self.get_item_by_id(item_id)
            self.df.loc[mask, [...]] = [
                name,
                category,
                float(price),
                bool(available),
                str(image or ""),
                str(existing["description"] if description is None or description == "" else description),
                str(existing["spice_level"] if spice_level is None or spice_level == "" else spice_level),
                str(existing["flavor_tags"] if flavor_tags is None or flavor_tags == "" else flavor_tags),
                str(existing["ingredients"] if ingredients is None or ingredients == "" else ingredients),
            ]
            self._save_data()
            return self.get_item_by_id(item_id)
```
- **Step 1:** Builds boolean mask `self.df["id"] == item_id`. Returns `None` if ID doesn't exist (triggers HTTP `404`).
- **Step 2:** Smart duplicate check using `& (~mask)`—allows keeping the *same* dish's name when editing its price/stock, while blocking renaming Dish #2 to `"Tomato Soup"` (which belongs to Dish #1)!
- **Step 3:** Updates row in place with `self.df.loc[mask, ...]` while preserving existing RAG metadata fields if blank/None.
- **Step 4:** Saves to `menu.csv` and returns the fresh dictionary.

---

### 8. Delete Operation: `delete_item` (Lines 328–336)
```python
    def delete_item(self, item_id: int) -> bool:
        with self._lock:
            mask = self.df["id"] == item_id
            if not mask.any():
                return False
            self.df = self.df[~mask].reset_index(drop=True)
            self._save_data()
            return True
```
- Keeps all rows where `~mask` (ID does *not* match), resets DataFrame index cleanly, saves `menu.csv`, and returns `True` (or `False` if ID wasn't found).

---

### 9. NumPy Menu Analytics: `get_stats` (Lines 338–354)
```python
    def get_stats(self) -> dict:
        if self.df.empty:
            return {
                "total_items": 0,
                "avg_price": 0.0,
                "min_price": 0.0,
                "max_price": 0.0,
            }

        prices = self.df["price"].to_numpy(dtype=float)
        return {
            "total_items": int(len(prices)),
            "avg_price": round(float(np.mean(prices)), 2),
            "min_price": float(np.min(prices)),
            "max_price": float(np.max(prices)),
        }
```
- Converts Pandas column to a NumPy float array and computes count, mean (rounded to 2 decimals), min, and max.

---

## Part 3: Admin Order Management in `Backend/order_manager.py`

Two methods in `OrderManager` power the Admin Live Orders tab:

1. **`get_all_orders(status=None)` (Lines 140–150):**
   - Filters `self.df` if a specific status filter is passed (ignoring `"All"`).
   - Sorts newest orders first (`data.sort_values(by="id", ascending=False)`) so incoming orders pop up right at the top of the kitchen screen.
2. **`update_status(order_id, new_status)` (Lines 160–178):**
   - Acquires `with self._lock:`.
   - Returns `None` if `self.df.empty` or `order_id` is not found (triggers HTTP `404`).
   - Validates `new_status` against `ALLOWED_TRANSITIONS[current_status]` (raises `ValueError` -> HTTP `400` if invalid).
   - Updates `self.df.loc[mask, "status"] = new_status`, persists `Database/orders.csv`, and returns the updated order.

---

## Part 4: Admin Routes & Server Infrastructure in `Backend/main.py`

1. **CORS Configuration (Lines 43–57):**
   - Reads `ALLOWED_ORIGINS` (defaults to `http://localhost:5173,http://127.0.0.1:5173`) AND sets `allow_origin_regex=r"https://.*\.vercel\.app"` so both production and preview Vercel deployments can call Render's FastAPI endpoints without CORS errors.
2. **Static Image Hosting (Lines 59–64):**
   - `app.mount("/images", StaticFiles(directory=MENU_IMAGES_DIR), name="images")` serves dish images from `menu_images/`.
3. **Automatic RAG Vector Sync Hook (Lines 79–81):**
   - `_sync_rag_if_loaded()` is called at the end of `create_item` (`POST /menu`), `update_item` (`PUT /menu/{item_id}`), and `delete_item` (`DELETE /menu/{item_id}`) so menu edits propagate immediately to ChromaDB.
4. **Admin Endpoints Summary:**
   - `GET /menu/stats` (Line 99) -> `manager.get_stats()` (`200 OK`, declared before `/menu/{item_id}`).
   - `POST /menu` (Line 114) -> `manager.add_item(...)` + `_sync_rag_if_loaded()` (`201 Created`, `400` on duplicate, `422` on bad fields, `500` on Excel `PermissionError`).
   - `PUT /menu/{item_id}` (Line 140) -> `manager.update_item(...)` + `_sync_rag_if_loaded()` (`200 OK`, `400` on duplicate name, `404` if missing).
   - `DELETE /menu/{item_id}` (Line 170) -> `manager.delete_item(...)` + `_sync_rag_if_loaded()` (`200 OK`, `404` if missing).
   - `GET /orders` (Line 209) -> `order_manager.get_all_orders(status=status)` (`200 OK`).
   - `PATCH /orders/{order_id}/status` (Line 224) -> `order_manager.update_status(...)` (`200 OK`, `400` on illegal transition, `404` if missing).

---

## Part 5: End-to-End Admin Frontend Components

1. **`AdminPinModal.jsx`:**
   - Verifies Demo PIN `1234`, sets `sessionStorage.setItem("cravebite_admin_unlocked", "1")`, and switches `App.jsx` `role` from `"customer"` to `"admin"`.
2. **`AdminOrders.jsx` (Live Orders Tab):**
   - Polls `menuApi.getOrders("All")` every 5 seconds silently.
   - Renders the 4-box KPI strip (`Active Orders`, `In Kitchen`, `Delivered`, `Order Revenue`), status filter pills (`All`, `Placed`, `Preparing`, `Out for Delivery`, `Delivered`, `Cancelled`), and order cards.
   - Maps each active status to its one-click next step via `NEXT_STATE_MAP`:
     - `Placed` -> **"Accept & Prepare"** (`Preparing`)
     - `Preparing` -> **"Send Out for Delivery"** (`Out for Delivery`)
     - `Out for Delivery` -> **"Mark as Delivered"** (`Delivered`)
     - Plus a **"Cancel"** button on non-terminal orders.
   - Tracks `busyOrderId` while `PATCH` is in flight so double-clicking cannot fire duplicate status transitions.
3. **Menu Studio Tab (`DishCard.jsx` in `"admin"` mode + `DishModal.jsx` + `DeleteModal.jsx`):**
   - `DishCard.jsx` replaces the customer "Add to Cart" button with an **In Stock / Out of Stock toggle switch**, **Edit** button, and **Delete** button.
   - `DishModal.jsx` handles both `"add"` and `"edit"` modes (even allowing `+ Custom Category` creation dynamically!) and closes cleanly on `Escape`.
   - `DeleteModal.jsx` requires explicit two-step confirmation before calling `DELETE /menu/{id}` and refreshing the catalog + Hero NumPy stats.
