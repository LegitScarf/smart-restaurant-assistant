# Backend Implementation Action Plan (FastAPI + OOP + Pandas)

> **Scope:** Backend implementation only (`requirements.txt`, `models.py`, `menu_manager.py`, `main.py`, and local testing).  
> **Out of Scope:** `app.py` (Streamlit frontend — handled separately).  
> **Reference:** [Restaurant_API_Analysis.md](file:///c:/Users/arpakuma/OneDrive%20-%20Capgemini/Desktop/Restaurant/Restaurant_API_Analysis.md)

---

## 1. Step-by-Step Implementation Action Plan

### Phase 1: Environment & Dependency Setup
**Goal:** Prepare a clean, reproducible local Python environment for the backend.

- [ ] **1.1 Create `requirements.txt`** with backend-only dependencies:
  - `fastapi`
  - `uvicorn`
  - `pandas`
  - `numpy`
- [ ] **1.2 Install dependencies locally** (`pip install -r requirements.txt`) and verify imports work without version conflicts.
- [ ] **1.3 Freeze the API Contract** before writing code so the separate `app.py` implementation has guaranteed field names, URLs, and status codes:
  - Fields: `id (int)`, `name (str)`, `category (str)`, `price (float)`, `available (bool)`
  - Base URL: `http://127.0.0.1:8000`
  - Endpoints: `GET /`, `GET /menu`, `GET /menu/stats`, `GET /menu/{item_id}`, `POST /menu`, `PUT /menu/{item_id}`, `DELETE /menu/{item_id}`

---

### Phase 2: Data Models & Validation (`models.py`)
**Goal:** Define strict, self-documenting request and response schemas using Pydantic.

- [ ] **2.1 Define `MenuItemCreate`** (used for `POST` and `PUT` request bodies):
  - `name`: non-empty string (trimmed of leading/trailing whitespace).
  - `category`: non-empty string (e.g., `Starter`, `Main Course`, `Dessert`, `Beverage`).
  - `price`: float strictly greater than `0`.
  - `available`: boolean defaulting to `True`.
- [ ] **2.2 Define `MenuItem(MenuItemCreate)`** (used for API responses):
  - Inherits all fields from `MenuItemCreate` and adds `id: int`.
- [ ] **2.3 Define `MenuStats`** (optional but clean for Swagger docs):
  - `total_items: int`, `avg_price: float`, `min_price: float`, `max_price: float`.

---

### Phase 3: OOP Data Layer (`menu_manager.py`)
**Goal:** Encapsulate all Pandas DataFrame and `menu.csv` logic inside a single, clean `MenuManager` class.

- [ ] **3.1 Initialize & Load (`__init__`, `_load_data`, `_save_data`)**:
  - Load `menu.csv` with explicit column types if it exists; otherwise seed 4–5 starter dishes and write `menu.csv`.
  - Initialize a monotonic `self.next_id` counter (`1` if empty, else `int(self.df["id"].max()) + 1`).
  - Add a simple `threading.Lock()` to guard write operations (`add`, `update`, `delete`).
- [ ] **3.2 Implement Read Methods**:
  - `get_all_items(category: str | None = None)` — case-insensitive category filtering, returns native Python `list[dict]`.
  - `get_item_by_id(item_id: int)` — returns `dict` or `None`.
  - `get_stats()` — computes `total_items`, `avg_price`, `min_price`, `max_price` using NumPy, handling the empty-DataFrame case safely.
- [ ] **3.3 Implement Write Methods**:
  - `add_item(...)` — validates against duplicate dish names (optional/recommended), assigns `self.next_id`, increments counter, appends row, saves CSV.
  - `update_item(item_id, ...)` — checks existence, updates row via `.loc`, saves CSV, returns updated dict or `None`.
  - `delete_item(item_id)` — checks existence, drops row, resets index, saves CSV, returns `bool`.

---

### Phase 4: FastAPI Endpoints (`main.py`)
**Goal:** Expose clean HTTP endpoints with proper routing order and status codes.

- [ ] **4.1 Instantiate `FastAPI` and `MenuManager`**:
  - Configure title, description, and version so `/docs` looks polished for the trainer.
- [ ] **4.2 Register Endpoints in Correct Order**:
  1. `GET /` — health/welcome message.
  2. `GET /menu` — supports optional `?category=...` query parameter (`200 OK`).
  3. `GET /menu/stats` — **must be registered before `/menu/{item_id}`** (`200 OK`).
  4. `GET /menu/{item_id}` — returns item (`200 OK`) or raises `HTTPException(404)`.
  5. `POST /menu` — creates item (`201 Created`) or raises `400`/`409` if duplicate check is enabled.
  6. `PUT /menu/{item_id}` — updates item (`200 OK`) or raises `HTTPException(404)`.
  7. `DELETE /menu/{item_id}` — deletes item (`200 OK`) or raises `HTTPException(404)`.

---

### Phase 5: Verification & Handoff for `app.py`
**Goal:** Prove the backend works end-to-end before the Streamlit frontend is connected.

- [ ] **5.1 Start Local Server**: Run `uvicorn main:app --reload` and verify `http://127.0.0.1:8000/docs` loads cleanly.
- [ ] **5.2 Execute Test Matrix (via Swagger UI `/docs`)**:
  - `GET /menu` returns seeded dishes.
  - `GET /menu?category=Starter` filters accurately (and handles lowercase `starter`).
  - `GET /menu/stats` returns accurate count/avg/min/max.
  - `POST /menu` creates a new item with status `201` and persists it to `menu.csv`.
  - `POST /menu` with `price: -50` or empty `name: ""` fails cleanly with `422`.
  - `PUT /menu/{id}` updates an existing item (`200`) and returns `404` for an invalid ID (`999`).
  - `DELETE /menu/{id}` removes an item (`200`) and returns `404` if deleted a second time.
  - **Persistence check:** Restart `uvicorn` and verify `GET /menu` still reflects changes from `menu.csv`.
  - **Empty-menu check:** Delete all items, call `GET /menu/stats` (must return zeros, not crash), then `POST /menu` (must succeed cleanly).

---

## 2. Downside Risks & Mitigations

Because this project intentionally uses a **Pandas DataFrame + local CSV** instead of a traditional database, there are specific technical and operational risks to be aware of. Knowing these upfront will also help you answer tough questions from your trainer!

| # | Risk | Severity | What Could Go Wrong | Mitigation Strategy |
| :--- | :--- | :---: | :--- | :--- |
| **1** | **Concurrent Writes / Race Conditions** | Medium | Pandas + `to_csv()` is not thread-safe. Simultaneous `POST`/`PUT`/`DELETE` requests could overwrite each other or corrupt `menu.csv`. | Keep Uvicorn running with a **single worker** (default) and wrap write methods in `menu_manager.py` with Python's built-in `threading.Lock()`. |
| **2** | **Windows File Lock (`PermissionError`)** | Medium | Opening `menu.csv` in Microsoft Excel while FastAPI is running locks the file on Windows; the next `POST`/`PUT`/`DELETE` will crash with `PermissionError`. | Never open `menu.csv` in Excel during a live demo (use VS Code or Notepad in read-only mode if inspecting it). Optionally catch `PermissionError` and return a clear `500` message. |
| **3** | **Pandas/NumPy JSON Serialization Errors** | Medium | Returning raw `np.int64`, `np.float64`, or `NaN` from Pandas/NumPy causes FastAPI to crash with `TypeError: Object of type int64 is not JSON serializable`. | Cast all numeric/boolean values to native Python `int()`, `float()`, `bool()`, use `response_model` in FastAPI, and guard against `NaN` on empty DataFrames. |
| **4** | **CSV Data Type Drift / Corruption** | Low–Med | Manual edits to `menu.csv` can turn `price` into text or introduce blank rows, causing Pandas operations (`np.mean`) to fail on startup. | Pass explicit `dtype` mappings to `pd.read_csv(...)` and drop completely empty rows (`dropna(how="all")`) during `_load_data()`. |
| **5** | **In-Memory vs. Disk Desync** | Low | Editing `menu.csv` manually while FastAPI is running won't update `self.df` in RAM, and the next API write will silently overwrite those manual edits. | Treat FastAPI as the **single source of truth** while running. Restart the server if `menu.csv` is ever edited manually. |
| **6** | **ID Reuse After Deletion** | Low | Computing `max(id) + 1` reuses the last deleted ID. If `app.py` still holds an old ID in memory, it might update/delete the wrong newly added item. | Maintain a monotonic `self.next_id` counter inside `MenuManager` (initialized from `max(id) + 1` on startup and incremented on every `add_item`). |
| **7** | **API Contract Drift with `app.py`** | Medium | Since `app.py` is developed separately, changing field names (e.g., `available` vs `in_stock`) or endpoint paths later will break the frontend. | Lock the schemas in `models.py` and route URLs in `main.py` in Phase 1, and share `http://127.0.0.1:8000/docs` as the official contract for the `app.py` developer. |
| **8** | **Scaling & Performance Ceiling** | Low (for demo) | Holding all rows in RAM and rewriting the entire CSV on every change is unsuitable for large production traffic. | **Accepted educational trade-off** for a small menu (10–200 items). Because `MenuManager` isolates all Pandas logic, swapping Pandas for SQLite/PostgreSQL later only requires changing `menu_manager.py` — `main.py` and `app.py` remain untouched. |
| **9** | **Whitespace-Only or Duplicate Entries** | Low | Users could submit `"   "` as a dish name or accidentally add two identical `"Paneer Tikka"` items. | Strip whitespace in `models.py` (`str_strip_whitespace = True` / validator) and optionally reject case-insensitive duplicate dish names on `POST` with `400 Bad Request`. |

---

## 3. Ready-to-Execute Checklist Summary

1. Create `requirements.txt` and install packages.
2. Build `models.py` with Pydantic validation.
3. Build `menu_manager.py` with OOP encapsulation, `threading.Lock()`, monotonic `next_id`, explicit dtypes, and NumPy stats.
4. Build `main.py` with all 7 endpoints in proper route order and clean `HTTPException` handling.
5. Run `uvicorn main:app --reload` and complete the Phase 5 Swagger UI verification matrix.
6. Hand off the running API + `/docs` contract for `app.py` integration.
