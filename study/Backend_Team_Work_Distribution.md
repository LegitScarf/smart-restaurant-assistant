# CraveBite — Backend Team Work Distribution (6-Member Squad)

- **Live Website:** http://cravebite-nine.vercel.app/
- **Backend Stack:** FastAPI, Uvicorn, Pydantic v2, Pandas, NumPy, CSV Persistence, `unittest`
- **Core Backend Files:** `Backend/main.py`, `Backend/models.py`, `Backend/menu_manager.py`, `Database/menu.csv`, `Testing/test_backend.py`, `Backend/requirements.txt`

---

## 1. High-Level Architecture & Ownership Map

To mimic a real agile backend engineering squad, the backend is divided into **six clear, interconnected ownership domains** covering FastAPI routing & middleware, Pydantic schema validation, CSV/Pandas persistence, thread-safe write operations, read/analytics APIs, and automated QA/deployment.

```mermaid
flowchart LR
    Client["React Frontend\n(cravebite-nine.vercel.app)"] -->|"HTTP / JSON + CORS"| Arpan["Arpan\nFastAPI Core, CORS\n& Static /images"]
    Arpan -->|"Request Validation\n& Response Models"| Anjali["Anjali\nPydantic Schemas\n(models.py)"]
    Arpan -->|"GET /menu, /stats, /{id}"| Rohit["Rohit\nRead APIs, Filtering\n& NumPy Analytics"]
    Arpan -->|"POST, PUT, DELETE"| Shreyas["Shreyas\nWrite APIs, Locking\n& Business Rules"]
    Rohit -->|"DataFrame Queries"| Unmesha["Unmesha\nCSV Storage, Seeding\n& Type Normalization"]
    Shreyas -->|"Thread-Safe CSV Saves"| Unmesha
    Unmesha <-->|"Read / Write"| CSV[("Database/menu.csv")]
    Priyanshu["Priyanshu\nUnit & Live E2E Tests\n(test_backend.py)"] -.->|"Verifies All Layers"| Arpan
    Priyanshu -.->|"Verifies All Layers"| Unmesha
```

---

## 2. Quick-Reference Responsibility Matrix

| Team Member | Role Title | Primary Files Owned | Core Logic Pillar |
| :--- | :--- | :--- | :--- |
| **Arpan** *(Lead)* | Backend Lead & FastAPI Core Architect | `Backend/main.py` (L1–L52) | FastAPI app setup, CORS, Static image mount, Health check, Integration |
| **Anjali** | API Contract & Validation Engineer | `Backend/models.py` (L1–L30) | Pydantic v2 schemas, field constraints, whitespace stripping, 422 validation |
| **Unmesha** | Database & Storage Engineer | `Database/menu.csv`, `Backend/menu_manager.py` (L1–L94) | CSV persistence, 20-item seeding, Pandas type enforcement, JSON-safe conversion |
| **Shreyas** | Core Write-Logic & Mutation Engineer | `Backend/menu_manager.py` (L110–L173), `Backend/main.py` (L77–L135) | Thread-safe CRUD writes, monotonic IDs, duplicate prevention, HTTP error mapping |
| **Rohit** | Read-API & Analytics Engineer | `Backend/menu_manager.py` (L96–L108, L175–L191), `Backend/main.py` (L55–L74) | Read endpoints, case-insensitive filtering, NumPy price stats, route ordering |
| **Priyanshu** | Backend QA, Testing & Deployment Engineer | `Testing/test_backend.py` (L1–L225), `Backend/requirements.txt` | Isolated unit tests, live Uvicorn E2E tests, edge-case verification, Render config |

---

## 3. Detailed Individual Contributions & Viva Prep

---

### 1. Arpan (Backend Lead — FastAPI Core, Middleware, Static Assets & Integration)

**Primary Ownership:**
- `Backend/main.py` (Lines 1–52)

**What Arpan Built:**
1. **FastAPI Application Bootstrap:** Configured the `FastAPI` instance (`title`, `description`, `version="1.1.0"`) and instantiated the shared `MenuManager()` singleton (`manager = MenuManager()`).
2. **Dual-Context Module Imports:** Implemented the `try / except ImportError` import pattern (`from Backend.menu_manager` vs. `from menu_manager`) so the server runs reliably both from the repository root (`uvicorn Backend.main:app`) and from inside `Backend/` (such as in Render deployments or standalone scripts).
3. **CORS Security & Vercel Integration:** Configured `CORSMiddleware` reading comma-separated `ALLOWED_ORIGINS` from environment variables (defaulting to local Vite dev origins `http://localhost:5173` and `http://127.0.0.1:5173`) plus `allow_origin_regex=r"https://.*\.vercel\.app"` so the live site (`cravebite-nine.vercel.app`) and Vercel preview URLs can communicate with the API without CORS failures.
4. **Static Dish Image Serving:** Mounted `menu_images/` at `/images` using `StaticFiles` (`app.mount("/images", StaticFiles(directory=MENU_IMAGES_DIR), name="images")`), with `os.makedirs(..., exist_ok=True)` so startup never crashes if the folder is missing.
5. **Health Check Endpoint & Team Integration:** Built `GET /` for uptime/health monitoring and integrated PRs across the schema, storage, CRUD, analytics, and QA tracks.

**Key Questions Arpan Should Be Ready to Answer:**
- *Why did you use both `allow_origins` and `allow_origin_regex` in CORS?*
  `allow_origins` handles local development and explicitly configured production domains via `ALLOWED_ORIGINS`, while `allow_origin_regex=r"https://.*\.vercel\.app"` seamlessly supports Vercel production and preview deployments without redeploying the backend for every preview URL.
- *How are dish images served to the frontend?*
  FastAPI mounts the local `menu_images/` directory at `/images` via `StaticFiles`. The CSV stores relative paths like `/images/tomato_soup.jpg`, and the frontend resolves them against `API_BASE_URL`.
- *Why is `MenuManager()` instantiated once at module level?*
  It acts as a shared in-memory DataFrame cache backed by `menu.csv`, avoiding re-reading the CSV from disk on every HTTP request.

---

### 2. Anjali (API Contract & Validation Engineer — Pydantic Schema Logic)

**Primary Ownership:**
- `Backend/models.py` (Lines 1–30)

**What Anjali Built:**
1. **Input Validation Schema (`MenuItemCreate`):**
   - Configured `model_config = ConfigDict(str_strip_whitespace=True)` so leading/trailing spaces (e.g., `"  Veg Manchurian  "`) are automatically stripped before validation, causing whitespace-only strings (`"   "`) to fail `min_length=1`.
   - Enforced strict field rules via `Field(...)`: `name` (`min_length=1`), `category` (`min_length=1`), `price` (`gt=0`, preventing zero or negative prices), `available: bool = True`, and `image: Optional[str] = ""`.
   - Added OpenAPI `examples` so Swagger UI (`/docs`) displays realistic restaurant payloads out of the box.
2. **Response Schema Inheritance (`MenuItem`):**
   - Inherited from `MenuItemCreate` and added `id: int`, adhering to DRY principles so request and response schemas never drift apart while ensuring clients cannot inject their own `id` on creation.
3. **Analytics Response Schema (`MenuStats`):**
   - Defined `total_items: int`, `avg_price: float`, `min_price: float`, and `max_price: float` to guarantee a strict contract for the dashboard stats bar.
4. **Frontend–Backend Contract Alignment:**
   - Coordinated with the frontend's `menuApi.js` error parser so FastAPI's automatic `422 Unprocessable Entity` Pydantic validation arrays (`loc` + `msg`) display human-readable form errors.

**Key Questions Anjali Should Be Ready to Answer:**
- *What happens if someone sends `price: -50` or `name: "   "` to `POST /menu`?*
  Pydantic strips whitespace first (`str_strip_whitespace=True`), then validates `min_length=1` and `gt=0`. FastAPI automatically rejects the request with HTTP `422 Unprocessable Entity` before the route handler or database logic ever executes.
- *Why separate `MenuItemCreate` and `MenuItem` instead of using one model?*
  When creating or updating a dish, the `id` is generated or specified in the URL path—not in the JSON body. Inheriting `MenuItem(MenuItemCreate)` reuses all validation rules while adding `id: int` only to outgoing responses.
- *How does `response_model` in FastAPI help?*
  It validates and filters outgoing data against `MenuItem` or `MenuStats`, ensuring consistent JSON types and auto-generating accurate OpenAPI documentation.

---

### 3. Unmesha (Database & Storage Engineer — CSV Persistence, Seeding & Serialization)

**Primary Ownership:**
- `Database/menu.csv`
- `Backend/menu_manager.py` (Lines 1–94: `DEFAULT_CSV_PATH`, `SEED_MENU_ITEMS`, `__init__`, `_load_data`, `_save_data`, `_to_native_dict`)

**What Unmesha Built:**
1. **Configurable CSV Database Path:** Configured `DEFAULT_CSV_PATH` to read from the `CSV_PATH` environment variable with an OS-independent `os.path.abspath` fallback to `Database/menu.csv`.
2. **Initial 20-Item Menu Seeding (`SEED_MENU_ITEMS`):** Designed the default 20-dish starter dataset across 4 categories (*Starter*, *Main Course*, *Dessert*, *Beverage*) with mapped `/images/*.jpg` paths, automatically written to disk on first run if `menu.csv` does not exist.
3. **Defensive Data Loading & Schema Normalization (`_load_data`):**
   - Drops completely blank CSV rows (`dropna(how="all")`) and safely handles empty files by returning an empty DataFrame with canonical `self.columns`.
   - Explicitly casts every column (`int`, trimmed `str`, `float`, `bool`) to prevent Pandas type inference bugs.
   - Added backwards-compatibility for legacy CSVs missing the `image` column (`if "image" not in df.columns: df["image"] = ""`) and converts `NaN` values to `""` via `.astype(object).fillna("")`.
4. **Disk Persistence (`_save_data`):** Ensures parent directories exist before writing `self.df.to_csv(self.csv_path, index=False)`.
5. **NumPy-to-Python Serialization (`_to_native_dict`):** Built the static helper that converts Pandas `Series` rows (which hold `numpy.int64`, `numpy.float64`, `numpy.bool_`, or `NaN`) into pure Python `int`, `str`, `float`, and `bool` types so FastAPI's JSON encoder never throws serialization errors.

**Key Questions Unmesha Should Be Ready to Answer:**
- *Why do you need `_to_native_dict()` when Pandas already has `.to_dict()`?*
  Pandas rows contain NumPy scalar types (`np.int64`, `np.bool_`) and `np.nan` for missing image fields, which can cause JSON serialization issues or turn empty strings into `NaN`. Explicitly casting to native Python types guarantees clean JSON responses.
- *What happens if `menu.csv` is deleted or missing on a fresh server?*
  `_load_data()` detects that the file does not exist, builds a DataFrame from `SEED_MENU_ITEMS`, creates the `Database/` directory if needed, writes `menu.csv`, and returns the populated DataFrame.
- *Why use `index=False` in `to_csv()`?*
  So Pandas doesn't write an extra unnamed row-index column (`Unnamed: 0`) into `menu.csv` on every save.

---

### 4. Shreyas (Core Write-Logic Engineer — Thread-Safe Mutations & Business Rules)

**Primary Ownership:**
- `Backend/menu_manager.py` (Lines 43, 46, 110–173: `_lock`, `next_id`, `add_item`, `update_item`, `delete_item`)
- `Backend/main.py` (Lines 77–135: `POST /menu`, `PUT /menu/{item_id}`, `DELETE /menu/{item_id}`)

**What Shreyas Built:**
1. **Concurrency Safety (`threading.Lock`):** Because FastAPI runs synchronous (`def`) endpoints in a thread pool, concurrent write requests could corrupt the shared in-memory DataFrame or `menu.csv`. Wrapped all mutating methods (`add_item`, `update_item`, `delete_item`) in `with self._lock:`.
2. **Monotonic ID Generation (`self.next_id`):** Initialized `next_id` as `max(id) + 1` (or `1` if empty) and incremented it on every insert—ensuring deleted IDs are never reused and preventing accidental collisions.
3. **Create Logic & Duplicate Prevention (`add_item` + `POST /menu`):**
   - Enforces case-insensitive uniqueness on dish names (`self.df["name"].str.lower() == name.lower()`), raising `ValueError` on duplicates.
   - Appends the new row via `pd.concat(..., ignore_index=True)`, persists to CSV, and returns HTTP `201 Created`.
4. **Update Logic (`update_item` + `PUT /menu/{item_id}`):**
   - Locates the target row with boolean mask `mask = self.df["id"] == item_id`; returns `None` (mapped to `404`) if missing.
   - Checks for duplicate names *excluding the item being updated* using `(self.df["name"].str.lower() == name.lower()) & (~mask)` so updating a dish's price or availability without changing its name succeeds.
   - Updates fields in-place using `self.df.loc[mask, ...]` and saves to CSV.
5. **Delete Logic (`delete_item` + `DELETE /menu/{item_id}`):**
   - Removes the matching row via `self.df = self.df[~mask].reset_index(drop=True)` and persists.
6. **Domain-to-HTTP Error Translation:** Mapped `ValueError` → `400 Bad Request`, missing records → `404 Not Found`, and Windows/Excel file-lock `PermissionError` → `500 Internal Server Error` with an actionable message.

**Key Questions Shreyas Should Be Ready to Answer:**
- *Why did you use `threading.Lock()` in `MenuManager`?*
  FastAPI executes standard `def` route handlers concurrently across worker threads. Without a lock, two simultaneous `POST`/`PUT`/`DELETE` calls could assign duplicate `next_id` values or overwrite each other's CSV writes.
- *Why not compute the new ID as `len(self.df) + 1`?*
  If you have 20 items, delete item 10, and use `len(df) + 1`, you'd generate ID `20` again—causing a primary-key collision. A monotonic `next_id` counter guarantees unique IDs even after deletions.
- *How do you prevent a dish from conflicting with itself during `PUT /menu/{item_id}`?*
  By combining the case-insensitive name check with `~mask` (not the current item's row). That way, renaming to *another* existing dish raises `400`, while keeping the same name works smoothly.

---

### 5. Rohit (Read-API & Analytics Engineer — Querying, Filtering & NumPy Stats)

**Primary Ownership:**
- `Backend/menu_manager.py` (Lines 96–108, 175–191: `get_all_items`, `get_item_by_id`, `get_stats`)
- `Backend/main.py` (Lines 55–74: `GET /menu`, `GET /menu/stats`, `GET /menu/{item_id}`)

**What Rohit Built:**
1. **Menu Listing & Case-Insensitive Filtering (`get_all_items` + `GET /menu`):**
   - Implemented optional query parameter `category: Optional[str] = None`.
   - Uses vectorized Pandas string matching (`data["category"].str.lower() == category.strip().lower()`) so `?category=starter` and `?category=Starter` return identical results.
2. **Single-Item Lookup (`get_item_by_id` + `GET /menu/{item_id}`):**
   - Filters `self.df[self.df["id"] == item_id]`, returns `None` when empty, and raises `HTTPException(status_code=404)` at the FastAPI layer.
3. **NumPy Price Analytics (`get_stats` + `GET /menu/stats`):**
   - Converts the price column to a NumPy float array (`self.df["price"].to_numpy(dtype=float)`) and computes `total_items`, `avg_price` (`round(float(np.mean(prices)), 2)`), `min_price`, and `max_price`.
   - Handles the empty-menu edge case gracefully by returning all zeroes (`0`, `0.0`, `0.0`, `0.0`) instead of crashing on `np.min`/`np.max` of an empty array.
4. **FastAPI Route-Ordering Architecture:**
   - Explicitly declared static route `/menu/stats` **before** dynamic path parameter route `/menu/{item_id}` so requests to `/menu/stats` are not intercepted by `{item_id: int}` (which would otherwise fail with a `422` integer parsing error).

**Key Questions Rohit Should Be Ready to Answer:**
- *Why must `@app.get("/menu/stats")` be placed above `@app.get("/menu/{item_id}")`?*
  FastAPI evaluates routes in declaration order. If `/menu/{item_id}` came first, FastAPI would try to parse `"stats"` as an `int` for `item_id` and return a `422 Unprocessable Entity` error.
- *What happens to `/menu/stats` if all dishes are deleted from the menu?*
  `np.mean`, `np.min`, and `np.max` would raise a `ValueError` or return `NaN` on an empty array. Our `if self.df.empty:` guard short-circuits and returns clean zeroes matching the `MenuStats` schema.
- *Why cast `np.mean`, `np.min`, `np.max` with Python's `float()`?*
  NumPy returns `np.float64` scalars; casting to native `float` ensures clean Pydantic validation and JSON serialization.

---

### 6. Priyanshu (Backend QA, Automated Testing & Deployment Engineer)

**Primary Ownership:**
- `Testing/test_backend.py` (Lines 1–225)
- `Backend/requirements.txt` (Lines 1–4)

**What Priyanshu Built:**
1. **Isolated Unit Test Suite (`TestMenuManager` — 6 tests):**
   - Uses `tempfile.TemporaryDirectory()` in `setUp`/`tearDown` so tests never pollute the real `Database/menu.csv`.
   - Verifies: 20-item auto-seeding, case-insensitive category filtering, monotonic ID increment after deletion (`21` deleted → next is `22`), duplicate name rejection (`ValueError`), item update + `None` on missing ID, and empty-menu stats + reload persistence across fresh `MenuManager` instances.
2. **Live End-to-End HTTP Test Suite (`TestFastAPIEndpoints` — 6 tests):**
   - Dynamically binds a free ephemeral localhost port using Python's `socket`, swaps `main.manager` to a temporary CSV-backed instance, and boots a real `uvicorn.Server` in a background daemon thread.
   - Built a zero-dependency `_http_request()` helper using `urllib.request` to test real HTTP status codes and JSON payloads end-to-end:
     - `test_01_home_and_read_menu`: `200` on `/` and `/menu`.
     - `test_02_filter_and_stats_route_order`: `/menu?category=dessert` and `/menu/stats` (confirming route precedence).
     - `test_03_read_single_and_not_found`: `200` on `/menu/2`, `404` on `/menu/999`.
     - `test_04_create_validation_and_duplicate`: `201` with whitespace trimming, `400` on case-insensitive duplicate, `422` on negative price (`-50.0`) and blank name (`"   "`).
     - `test_05_update_and_delete`: `200` on valid `PUT`/`DELETE`, `404` on missing or already-deleted IDs.
     - `test_06_static_image_serving`: Confirms `/images/tomato_soup.jpg` serves binary image data (>5 KB) with `200 OK`.
3. **Dependency & Deployment Packaging:**
   - Maintained minimal, clean production dependencies in `Backend/requirements.txt` (`fastapi`, `uvicorn`, `pandas`, `numpy`) for fast Render builds and verified environment variable integration (`ALLOWED_ORIGINS`, `CSV_PATH`) with the Vercel-hosted React frontend.

**Key Questions Priyanshu Should Be Ready to Answer:**
- *How do you run automated API tests without corrupting the production `Database/menu.csv`?*
  Both test classes use `tempfile.TemporaryDirectory()` to create a throwaway CSV path, and `TestFastAPIEndpoints` temporarily swaps `main.manager` in `setUpClass` and restores `cls.original_manager` in `tearDownClass`.
- *Why bind port `0` with `socket` when starting the test Uvicorn server?*
  Binding `("127.0.0.1", 0)` asks the OS for any available ephemeral port, so tests never fail with `Address already in use` even if a dev server is already running on port `8000`.
- *How do you verify both Pydantic validation and business-logic validation in tests?*
  In `test_04_create_validation_and_duplicate`, we assert `422` for schema violations (negative price, whitespace-only name) handled by Pydantic, and `400` for domain violations (case-insensitive duplicate dish name) handled by `MenuManager`.

---

## 4. How the Team Worked Together (Realistic Workflow Story)

If the panel asks *"How did you collaborate and divide the work without stepping on each other's toes?"*, here is the exact sequence that mirrors real engineering practice:

1. **Phase 1 — Contract & Architecture Lock (Arpan + Anjali + Unmesha):**
   - Agreed on the 6-column schema (`id, name, category, price, available, image`) and JSON contract up front.
   - **Anjali** froze `Backend/models.py` first so both backend routes and the React frontend could code against stable Pydantic models.
   - **Unmesha** built the CSV loader, 20-item seed dataset, and DataFrame-to-dict serializer.
2. **Phase 2 — Parallel Feature Development (Arpan + Shreyas + Rohit):**
   - **Arpan** scaffolded `Backend/main.py` with FastAPI, CORS, and `/images` static serving.
   - **Rohit** implemented the read/query methods (`get_all_items`, `get_item_by_id`, `get_stats`) and `GET` endpoints (ensuring `/menu/stats` sat above `/menu/{item_id}`).
   - **Shreyas** implemented thread-safe writes (`_lock`, `next_id`, `add_item`, `update_item`, `delete_item`) and `POST`/`PUT`/`DELETE` endpoints with proper HTTP error codes.
3. **Phase 3 — Verification & Deployment (Priyanshu + Arpan):**
   - **Priyanshu** wrote the 12-test unit + live Uvicorn E2E suite in `Testing/test_backend.py`, catching edge cases like whitespace-only names, empty-menu stats, and ID reuse after deletes.
   - **Arpan** and **Priyanshu** finalized `requirements.txt`, CORS regex for Vercel, and deployed the backend to connect with `http://cravebite-nine.vercel.app/`.
