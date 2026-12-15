# Complete Line-by-Line Guide to `Backend/menu_manager.py`

This guide breaks down **`Backend/menu_manager.py`** section by section and line by line in simple, plain English. For every line, you will see:
- **What it does** (the mechanics)
- **Why it is there** (the engineering reason—what would break if you removed it)

---

## Big-Picture Summary

`MenuManager` is the **database + business logic layer** of CraveBite. Instead of using SQL (like PostgreSQL or SQLite), it keeps the restaurant menu in a **Pandas DataFrame** (an in-memory table) and saves every change to a local CSV file (`Database/menu.csv`).

---

## 0. Imports & Module-Level Constants (Lines 1–34)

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

SEED_MENU_ITEMS = [
    {"id": 1, "name": "Tomato Soup", "category": "Starter", "price": 120.0, "available": True, "image": "/images/tomato_soup.jpg"},
    ... # 20 items total
]
```

### Line-by-Line Breakdown

| Lines | Code | What it does | Why it's there |
| :--- | :--- | :--- | :--- |
| **1** | `import os` | Imports Python's operating-system module. | Needed to build file paths (`os.path.join`), check if files exist (`os.path.exists`), create folders (`os.makedirs`), and read environment variables (`os.getenv`). |
| **2** | `import threading` | Imports Python's threading tools. | Needed for `threading.Lock()` so two simultaneous API requests don't corrupt `menu.csv` or the DataFrame. |
| **3** | `from typing import Optional` | Imports the `Optional` type hint. | Lets us clearly annotate parameters/return values that can be either a value or `None` (e.g., `Optional[dict]`). |
| **5** | `import numpy as np` | Imports NumPy. | Used in `get_stats()` for fast math (`np.mean`, `np.min`, `np.max`). |
| **6** | `import pandas as pd` | Imports Pandas. | Powers the in-memory table (`DataFrame`) and reading/writing `menu.csv`. |
| **8–11** | `DEFAULT_CSV_PATH = os.getenv(...)` | Checks if a `CSV_PATH` environment variable is set; if not, builds the absolute path to `../Database/menu.csv` relative to this file (`__file__`). | **Why `os.getenv`?** In cloud deployments (like Render), you may want to point the CSV to a persistent disk path via env vars. **Why `os.path.dirname(__file__)` instead of `"Database/menu.csv"`?** Relative paths break depending on which folder you run `uvicorn` from. Anchoring to `__file__` works from anywhere. |
| **13–34** | `SEED_MENU_ITEMS = [...]` | A hardcoded list of 20 starter menu dishes (5 Starters, 7 Main Courses, 5 Desserts, 3 Beverages) with local image paths. | So the app works immediately on a fresh machine or cloud server even if `Database/menu.csv` doesn't exist yet. |

---

## 1. Class Setup & `__init__` (Lines 37–46)

**Plain-English Summary:** Runs once when `MenuManager()` is created. It sets up the CSV path, expected columns, a thread lock, loads the menu into memory, and computes the next available ID.

```python
class MenuManager:
    """Manages restaurant menu items using a Pandas DataFrame backed by a local CSV file."""

    def __init__(self, csv_path: str = DEFAULT_CSV_PATH):
        self.csv_path = csv_path
        self.columns = ["id", "name", "category", "price", "available", "image"]
        self._lock = threading.Lock()
        self.df = self._load_data()
        # Monotonic ID counter prevents reusing IDs after deletions
        self.next_id = 1 if self.df.empty else int(self.df["id"].max()) + 1
```

### Line-by-Line Breakdown

| Line | Code | What it does | Why it's there |
| :--- | :--- | :--- | :--- |
| **40** | `def __init__(self, csv_path: str = DEFAULT_CSV_PATH):` | Constructor that defaults to `DEFAULT_CSV_PATH` but lets you pass a custom path. | Allowing a custom `csv_path` makes unit testing easy—`Testing/test_backend.py` passes a temporary test CSV so tests never touch the real `menu.csv`. |
| **41** | `self.csv_path = csv_path` | Stores the CSV file path on the instance. | Used later by `_load_data()` and `_save_data()`. |
| **42** | `self.columns = ["id", "name", "category", "price", "available", "image"]` | Stores the exact list and order of columns. | Acts as a single source of truth so the DataFrame always has the same schema, even when empty. |
| **43** | `self._lock = threading.Lock()` | Creates a mutual-exclusion lock (mutex). | FastAPI runs normal `def` routes in multiple threads at the same time. Without a lock, two users adding/editing items simultaneously could cause race conditions (duplicate IDs or half-written CSVs). |
| **44** | `self.df = self._load_data()` | Loads `menu.csv` (or seeds it) into `self.df`. | Keeps the menu in RAM so reads are super fast without hitting the disk on every `GET` request. |
| **46** | `self.next_id = 1 if self.df.empty else int(self.df["id"].max()) + 1` | Sets the next ID to `1` if the table is empty, otherwise `highest existing ID + 1`. | **Why not `len(self.df) + 1`?** If you have items 1–20, delete item 5 (leaving 19 items), `len(df) + 1` would generate `20` again—a duplicate ID! Using `max + 1` (and incrementing it) guarantees IDs are never reused. |

> **10-Second Viva Summary:** "`__init__` wires up the CSV path, creates a `threading.Lock` for safe concurrent writes, loads the CSV into an in-memory DataFrame, and sets a monotonic `next_id` counter so deleted IDs are never reused."

---

## 2. `_load_data(self)` (Lines 48–72)

**Plain-English Summary:** Reads `menu.csv` from disk, cleans and enforces the right data types on every column, or creates a fresh 20-item `menu.csv` if the file doesn't exist yet. *(The leading underscore `_` is a Python convention meaning "internal helper method, not meant to be called directly from outside the class.")*

```python
    def _load_data(self) -> pd.DataFrame:
        """Load menu data from CSV, or create a default 20-item starter menu if no CSV exists."""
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
            if "image" not in df.columns:
                df["image"] = ""
            df["image"] = df["image"].astype(object).fillna("").astype(str).str.strip()
            return df[self.columns].reset_index(drop=True)

        # Seed initial 20-item menu on first run
        df = pd.DataFrame(SEED_MENU_ITEMS, columns=self.columns)
        parent_dir = os.path.dirname(self.csv_path)
        if parent_dir:
            os.makedirs(parent_dir, exist_ok=True)
        df.to_csv(self.csv_path, index=False)
        return df
```

### Line-by-Line Breakdown

| Line | Code | What it does | Why it's there |
| :--- | :--- | :--- | :--- |
| **50** | `if os.path.exists(self.csv_path):` | Checks whether `menu.csv` already exists on disk. | Branches into "load existing data" vs. "seed starter data." |
| **51** | `df = pd.read_csv(self.csv_path)` | Reads the CSV file into a Pandas DataFrame. | Standard way to load tabular CSV data into memory. |
| **52** | `df = df.dropna(how="all")` | Drops any rows where **every** column is blank/`NaN`. | If someone edits `menu.csv` in Excel or Notepad and leaves trailing blank lines, this prevents crashes during type casting. |
| **53–54** | `if df.empty: return pd.DataFrame(columns=self.columns)` | If the CSV had headers but zero data rows, returns an empty DataFrame with the 6 expected columns. | Prevents `astype(int)` / `.str.strip()` from failing on an empty table, while keeping column names intact. |
| **56** | `df["id"] = df["id"].astype(int)` | Forces `id` to integer. | Pandas sometimes reads numeric columns as `float` (`1.0`) if there were blank rows. |
| **57–58** | `df["name"] = ...str.strip()` / `df["category"] = ...str.strip()` | Converts `name` and `category` to strings and trims leading/trailing spaces. | Prevents subtle bugs where `"Starter "` fails to match `"Starter"`. |
| **59** | `df["price"] = df["price"].astype(float)` | Forces `price` to floating-point numbers. | Ensures consistent decimal math and JSON output (`120.0`). |
| **60** | `df["available"] = df["available"].astype(bool)` | Forces `available` to boolean (`True`/`False`). | Ensures consistent boolean values for the frontend. |
| **61–62** | `if "image" not in df.columns: df["image"] = ""` | Adds an empty `image` column if it's missing from the CSV. | **Backwards compatibility!** Older versions of `menu.csv` might not have had the `image` column—this prevents a `KeyError`. |
| **63** | `df["image"] = df["image"].astype(object).fillna("").astype(str).str.strip()` | Replaces `NaN` (blank image cells) with `""`, converts to string, and strips spaces. | **Why `.astype(object)` first?** If *all* image cells are empty, Pandas infers the column as `float64` (`NaN`). Converting to `object` before `fillna("")` avoids a Pandas dtype warning/error and prevents `"nan"` from becoming a literal string. |
| **64** | `return df[self.columns].reset_index(drop=True)` | Reorders columns to the exact canonical order and resets row indices to `0, 1, 2...`. | Keeps the DataFrame clean and drops any extra unwanted columns or gaps in row numbering. |
| **67** | `df = pd.DataFrame(SEED_MENU_ITEMS, columns=self.columns)` | Builds a fresh 20-row DataFrame from `SEED_MENU_ITEMS`. | Runs when `menu.csv` doesn't exist yet (first launch). |
| **68–70** | `parent_dir = ...; if parent_dir: os.makedirs(parent_dir, exist_ok=True)` | Extracts the folder path (e.g., `Database/`) and creates it if it doesn't exist. | `to_csv()` crashes with `FileNotFoundError` if the parent folder is missing. `exist_ok=True` means "don't error if the folder is already there." |
| **71** | `df.to_csv(self.csv_path, index=False)` | Writes the seeded DataFrame to `menu.csv`. | `index=False` stops Pandas from writing its internal `0, 1, 2...` row numbers as an extra unnamed column in the CSV. |
| **72** | `return df` | Returns the newly seeded DataFrame to `__init__`. | Completes initialization. |

> **10-Second Viva Summary:** "`_load_data` reads `menu.csv` if it exists—cleaning blank lines, enforcing strict column types, and safely handling missing `image` values—or auto-seeds 20 default dishes on first run."

---

## 3. `_save_data(self)` (Lines 74–79)

**Plain-English Summary:** Saves the current in-memory DataFrame (`self.df`) back to `menu.csv` on disk.

```python
    def _save_data(self) -> None:
        """Persist the current DataFrame to the local CSV file."""
        parent_dir = os.path.dirname(self.csv_path)
        if parent_dir:
            os.makedirs(parent_dir, exist_ok=True)
        self.df.to_csv(self.csv_path, index=False)
```

### Line-by-Line Breakdown

| Line | Code | What it does | Why it's there |
| :--- | :--- | :--- | :--- |
| **76–78** | `parent_dir = os.path.dirname(self.csv_path)` + `os.makedirs(..., exist_ok=True)` | Makes sure the parent directory (`Database/`) exists before writing. | Defensive programming: even if someone deleted the folder while the server was running, saving still succeeds. |
| **79** | `self.df.to_csv(self.csv_path, index=False)` | Overwrites `menu.csv` with the latest DataFrame contents without row index numbers. | Persists `add`, `update`, and `delete` changes so data survives server restarts. *(Note: if the CSV is open in Excel on Windows, this raises `PermissionError`, which `main.py` catches and turns into a friendly HTTP 500 message.)* |

---

## 4. `_to_native_dict(row)` (Lines 81–94)

**Plain-English Summary:** Converts a single Pandas row (`pd.Series`) into a regular Python dictionary with plain Python types (`int`, `str`, `float`, `bool`).

```python
    @staticmethod
    def _to_native_dict(row: pd.Series) -> dict:
        """Convert a Pandas row into a dict with native Python types for safe JSON serialization."""
        img = row.get("image", "")
        if pd.isna(img):
            img = ""
        return {
            "id": int(row["id"]),
            "name": str(row["name"]),
            "category": str(row["category"]),
            "price": float(row["price"]),
            "available": bool(row["available"]),
            "image": str(img),
        }
```

### Line-by-Line Breakdown

| Line | Code | What it does | Why it's there |
| :--- | :--- | :--- | :--- |
| **81** | `@staticmethod` | Marks this method as not needing `self`. | It only transforms the `row` passed into it—it doesn't read or modify `self.df`. |
| **84** | `img = row.get("image", "")` | Safely grabs the `image` field, defaulting to `""` if missing. | Avoids `KeyError` if a row somehow lacks an `image` key. |
| **85–86** | `if pd.isna(img): img = ""` | Checks if `img` is Pandas/NumPy `NaN` and converts it to `""`. | JSON does not support `NaN` properly, and `str(np.nan)` would turn an empty image into the broken text `"nan"`. |
| **87–94** | `return { "id": int(...), ... }` | Builds a dictionary casting every field to native Python types. | Pandas stores numbers and booleans as NumPy types (`np.int64`, `np.float64`, `np.bool_`). Standard JSON encoders and some validators choke on NumPy scalars—casting to native Python types makes JSON serialization 100% safe. |

> **10-Second Viva Summary:** "`_to_native_dict` converts a Pandas row's NumPy types and `NaN` values into pure Python types so FastAPI can serialize them cleanly into JSON."

---

## 5. `get_all_items(self, category=None)` (Lines 96–101)

**Plain-English Summary:** Returns all menu items as a list of dictionaries, or only items matching a specific category (ignoring uppercase/lowercase).

```python
    def get_all_items(self, category: Optional[str] = None) -> list[dict]:
        """Return all menu items, optionally filtered by category (case-insensitive)."""
        data = self.df
        if category:
            data = data[data["category"].str.lower() == category.strip().lower()]
        return [self._to_native_dict(row) for _, row in data.iterrows()]
```

### Line-by-Line Breakdown

| Line | Code | What it does | Why it's there |
| :--- | :--- | :--- | :--- |
| **96** | `def get_all_items(self, category: Optional[str] = None) -> list[dict]:` | Accepts an optional `category` filter (defaults to `None`). | Powers both `GET /menu` (all items) and `GET /menu?category=Starter` (filtered). |
| **98** | `data = self.df` | Points a local variable `data` to the full DataFrame. | So filtering reassigns `data` without mutating `self.df`. |
| **99–100** | `if category: data = data[data["category"].str.lower() == category.strip().lower()]` | If a category was provided, filters rows where lowercase category equals lowercase trimmed input. | Makes filtering user-friendly—searching `"starter"`, `"STARTER"`, or `" Starter "` all match `"Starter"`. |
| **101** | `return [self._to_native_dict(row) for _, row in data.iterrows()]` | Loops over each matching row (`_` ignores the row index) and converts it via `_to_native_dict`. | Returns a clean `list[dict]` ready for FastAPI's `response_model=list[MenuItem]`. |

---

## 6. `get_item_by_id(self, item_id)` (Lines 103–108)

**Plain-English Summary:** Finds and returns a single menu item by its numeric ID, or returns `None` if no item has that ID.

```python
    def get_item_by_id(self, item_id: int) -> Optional[dict]:
        """Return a single menu item by ID, or None if not found."""
        match = self.df[self.df["id"] == item_id]
        if match.empty:
            return None
        return self._to_native_dict(match.iloc[0])
```

### Line-by-Line Breakdown

| Line | Code | What it does | Why it's there |
| :--- | :--- | :--- | :--- |
| **105** | `match = self.df[self.df["id"] == item_id]` | Filters `self.df` for rows whose `id` equals `item_id`. | Produces a 0-row or 1-row DataFrame. |
| **106–107** | `if match.empty: return None` | If no row matched, returns `None`. | Cleanly signals "not found" to `main.py`, which then raises HTTP `404 Not Found`. |
| **108** | `return self._to_native_dict(match.iloc[0])` | Grabs the first (and only) matching row using `.iloc[0]` and converts it to a native Python dict. | `match` is still a DataFrame; `.iloc[0]` extracts the single `pd.Series` row so `_to_native_dict` can process it. |

---

## 7. `add_item(...)` (Lines 110–134)

**Plain-English Summary:** Safely adds a new dish to the menu (rejecting duplicate names), assigns the next unique ID, saves to `menu.csv`, and returns the newly created item.

```python
    def add_item(
        self,
        name: str,
        category: str,
        price: float,
        available: bool = True,
        image: str = "",
    ) -> dict:
        """Add a new item to the menu and save to CSV."""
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
            }
            self.next_id += 1
            self.df = pd.concat([self.df, pd.DataFrame([new_item])], ignore_index=True)
            self._save_data()
            return new_item
```

### Line-by-Line Breakdown

| Line | Code | What it does | Why it's there |
| :--- | :--- | :--- | :--- |
| **119** | `with self._lock:` | Acquires the thread lock before modifying data and automatically releases it when the block ends (even if an error is raised). | Prevents two simultaneous `POST /menu` requests from getting the same `self.next_id` or clobbering `menu.csv`. |
| **120–121** | `if not self.df.empty and (self.df["name"].str.lower() == name.lower()).any(): raise ValueError(...)` | Checks if any existing dish already has the same name (case-insensitive). If so, raises `ValueError`. | Business rule: prevents duplicate dishes like `"Tomato Soup"` and `"tomato soup"`. `main.py` catches `ValueError` and returns HTTP `400 Bad Request`. *(Checking `not self.df.empty` first avoids unnecessary work on an empty table.)* |
| **123–130** | `new_item = { ... }` | Builds the new item dictionary with `self.next_id` and normalized types (`float(price)`, `bool(available)`, `str(image or "")`). | `image or ""` guarantees `None` becomes `""` instead of `"None"`. |
| **131** | `self.next_id += 1` | Increments the ID counter by 1. | Ensures the next inserted item gets a brand-new ID. |
| **132** | `self.df = pd.concat([self.df, pd.DataFrame([new_item])], ignore_index=True)` | Wraps `new_item` in a 1-row DataFrame and appends it to `self.df`, resetting the row index cleanly. | Modern Pandas way to append a row (`df.append()` was removed in Pandas 2.0). `ignore_index=True` keeps row indices sequential (`0, 1, 2...`). |
| **133** | `self._save_data()` | Writes the updated DataFrame to `menu.csv`. | Persists the new dish to disk immediately. |
| **134** | `return new_item` | Returns the created item dict (including its new `id`). | Sent back by `POST /menu` with HTTP `201 Created`. |

> **10-Second Viva Summary:** "`add_item` locks the manager, blocks case-insensitive duplicate names, assigns the monotonic `next_id`, appends the row with `pd.concat`, saves to CSV, and returns the new item."

---

## 8. `update_item(...)` (Lines 136–163)

**Plain-English Summary:** Safely updates an existing dish by ID—checking that the ID exists and the new name doesn't clash with a *different* dish—then saves to `menu.csv`.

```python
    def update_item(
        self,
        item_id: int,
        name: str,
        category: str,
        price: float,
        available: bool,
        image: str = "",
    ) -> Optional[dict]:
        """Update an existing menu item by ID. Returns updated item or None if not found."""
        with self._lock:
            mask = self.df["id"] == item_id
            if not mask.any():
                return None

            duplicate_mask = (self.df["name"].str.lower() == name.lower()) & (~mask)
            if duplicate_mask.any():
                raise ValueError(f"Another item named '{name}' already exists in the menu.")

            self.df.loc[mask, ["name", "category", "price", "available", "image"]] = [
                name,
                category,
                float(price),
                bool(available),
                str(image or ""),
            ]
            self._save_data()
            return self.get_item_by_id(item_id)
```

### Line-by-Line Breakdown

| Line | Code | What it does | Why it's there |
| :--- | :--- | :--- | :--- |
| **146** | `with self._lock:` | Acquires the thread lock. | Keeps concurrent updates/deletes from colliding. |
| **147** | `mask = self.df["id"] == item_id` | Creates a boolean Series (`True` only for the row with `id == item_id`). | Reusable selector for checking existence, excluding self, and updating the row in-place. |
| **148–149** | `if not mask.any(): return None` | If no row is `True` in `mask`, the item doesn't exist → returns `None`. | Tells `main.py` to return HTTP `404 Not Found`. |
| **151–153** | `duplicate_mask = (self.df["name"].str.lower() == name.lower()) & (~mask)` + `if duplicate_mask.any(): raise ValueError(...)` | Checks if any **other** row (`~mask` means "NOT this row") already has the same name. | **Why `& (~mask)` is crucial:** If you edit Tomato Soup's *price* from 120 to 140 while keeping its name `"Tomato Soup"`, without `~mask` it would falsely think Tomato Soup is a duplicate of itself! |
| **155–161** | `self.df.loc[mask, [...]] = [...]` | Updates all 5 editable columns of the matched row in-place using `.loc`. | `.loc` is the safe, official Pandas way to modify cells directly in `self.df` (avoiding `SettingWithCopyWarning`). Notice `id` is intentionally not updated. |
| **162** | `self._save_data()` | Saves the modified DataFrame to `menu.csv`. | Persists the edit to disk. |
| **163** | `return self.get_item_by_id(item_id)` | Fetches and returns the freshly updated item as a native Python dict. | Guarantees the API response reflects the exact state stored in `self.df`. |

---

## 9. `delete_item(self, item_id)` (Lines 165–173)

**Plain-English Summary:** Safely deletes a menu item by ID, saves to `menu.csv`, and returns `True` (deleted) or `False` (not found).

```python
    def delete_item(self, item_id: int) -> bool:
        """Delete a menu item by ID. Returns True if deleted, False if not found."""
        with self._lock:
            mask = self.df["id"] == item_id
            if not mask.any():
                return False
            self.df = self.df[~mask].reset_index(drop=True)
            self._save_data()
            return True
```

### Line-by-Line Breakdown

| Line | Code | What it does | Why it's there |
| :--- | :--- | :--- | :--- |
| **167** | `with self._lock:` | Acquires the thread lock. | Prevents race conditions during deletion and CSV writes. |
| **168** | `mask = self.df["id"] == item_id` | Finds the row matching `item_id`. | Identifies whether the item exists and which row to drop. |
| **169–170** | `if not mask.any(): return False` | If no row matched, returns `False`. | Tells `main.py` to return HTTP `404 Not Found`. |
| **171** | `self.df = self.df[~mask].reset_index(drop=True)` | Keeps every row **except** the matched one (`~mask` inverts `True`↔`False`) and resets the row index cleanly. | Cleanly removes the dish from memory without leaving index gaps. Note that `self.next_id` is **not** decremented, so this ID is never reused. |
| **172** | `self._save_data()` | Persists the smaller DataFrame to `menu.csv`. | Ensures the deletion survives a server restart. |
| **173** | `return True` | Signals success to `main.py`. | `main.py` responds with `200 OK` and a confirmation message. |

---

## 10. `get_stats(self)` (Lines 175–191)

**Plain-English Summary:** Calculates summary price analytics across the entire menu (`total_items`, `avg_price`, `min_price`, `max_price`) using NumPy.

```python
    def get_stats(self) -> dict:
        """Calculate basic menu price statistics using NumPy."""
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

### Line-by-Line Breakdown

| Line | Code | What it does | Why it's there |
| :--- | :--- | :--- | :--- |
| **177–183** | `if self.df.empty: return { ... zeroes ... }` | Guard clause: if all items have been deleted, immediately returns `0` / `0.0` for every metric. | Calling `np.min()` or `np.max()` on an empty array crashes with `ValueError`, and `np.mean()` returns `NaN` (invalid JSON). This guard prevents a 500 crash on an empty menu. |
| **185** | `prices = self.df["price"].to_numpy(dtype=float)` | Extracts the `price` column as a fast 1D NumPy array of floats. | Lets NumPy run vectorized C-speed aggregations directly on the prices. |
| **187** | `"total_items": int(len(prices))` | Counts how many items are in the menu and casts to native `int`. | Matches `MenuStats.total_items: int`. |
| **188** | `"avg_price": round(float(np.mean(prices)), 2)` | Computes the average price, converts `np.float64` → Python `float`, and rounds to 2 decimal places. | Prevents ugly floating-point numbers like `189.24999999999997` in the UI. |
| **189–190** | `"min_price": float(np.min(prices))`, `"max_price": float(np.max(prices))` | Finds the cheapest and most expensive dish prices, cast to native `float`. | Matches `MenuStats` schema and guarantees JSON-safe types. |

---

## Quick Cheat Sheet: Top "Why?" Questions an Interviewer Might Ask

1. **Why is `threading.Lock()` only on `add_item`, `update_item`, and `delete_item`?**
   Because those three methods *mutate* `self.df`, `self.next_id`, and `menu.csv`. Locking writes prevents race conditions like duplicate IDs or corrupted CSV files.
2. **Why `~mask` in `update_item` and `delete_item`?**
   `~` is Pandas' bitwise NOT operator on boolean masks. In `update_item`, `& (~mask)` means "check all *other* rows for duplicate names." In `delete_item`, `self.df[~mask]` means "keep all rows *except* the one being deleted."
3. **Why convert Pandas/NumPy values using `int()`, `float()`, `bool()`, `str()`?**
   Because Pandas/NumPy return types like `np.int64` and `np.float64` (plus `np.nan`), which can break JSON serialization or Pydantic validation.
4. **Why `index=False` in `to_csv()`?**
   To stop Pandas from saving its internal row index (`0, 1, 2...`) as an extra unnamed column every time `menu.csv` is written.
5. **Why `self.next_id` instead of `len(self.df) + 1`?**
   To guarantee monotonically increasing unique IDs even after items are deleted.
