# Complete Line-by-Line Guide to `Backend/main.py`

This guide breaks down **`Backend/main.py`** section by section and line by line in simple, plain English. For every line, you will see:
- **What it does** (the mechanics)
- **Why it is there** (the engineering reason—what would break if you removed it)

---

## Big-Picture Summary

`main.py` is the **FastAPI web server & REST API layer** of CraveBite. It sits between the React frontend (`cravebite-nine.vercel.app`) and `MenuManager` (`menu_manager.py`). Its job is to:
1. Receive HTTP requests (`GET`, `POST`, `PUT`, `DELETE`).
2. Let Pydantic (`models.py`) validate incoming JSON and format outgoing JSON.
3. Call the right `MenuManager` method.
4. Translate Python exceptions (`ValueError`, `PermissionError`, `None`) into proper HTTP status codes (`400`, `404`, `500`).
5. Handle CORS and serve dish photos from `/images`.

---

## 0. Imports & Dual-Context Import Fallback (Lines 1–13)

```python
import os
from typing import Optional

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles

try:
    from Backend.menu_manager import MenuManager
    from Backend.models import MenuItem, MenuItemCreate, MenuStats
except ImportError:
    from menu_manager import MenuManager
    from models import MenuItem, MenuItemCreate, MenuStats
```

### Line-by-Line Breakdown

| Lines | Code | What it does | Why it's there |
| :--- | :--- | :--- | :--- |
| **1** | `import os` | Imports Python's OS utilities. | Needed to read `ALLOWED_ORIGINS` (`os.getenv`), build the `menu_images` folder path (`os.path.join`), and create the folder (`os.makedirs`). |
| **2** | `from typing import Optional` | Imports the `Optional` type hint. | Used in `read_menu(category: Optional[str] = None)` so FastAPI knows the `?category=` query parameter is optional. |
| **4** | `from fastapi import FastAPI, HTTPException` | Imports the main `FastAPI` app class and `HTTPException`. | `FastAPI` creates the web server; `HTTPException` lets us return clean HTTP errors (`400`, `404`, `500`) with JSON `{"detail": "..."}` messages instead of crashing with raw tracebacks. |
| **5** | `from fastapi.middleware.cors import CORSMiddleware` | Imports FastAPI's built-in CORS middleware. | Browsers block frontend JavaScript (on Vercel or `localhost:5173`) from calling a backend on a different domain/port unless the backend explicitly allows it via CORS headers. |
| **6** | `from fastapi.staticfiles import StaticFiles` | Imports FastAPI's static file server. | Lets FastAPI serve `.jpg` dish images directly from `menu_images/` over HTTP at `/images/<filename>`. |
| **8–13** | `try: from Backend... except ImportError: from ...` | First tries importing as a package (`Backend.menu_manager`); if that fails, falls back to local direct imports (`menu_manager`). | **Super practical fix:** When you run `uvicorn Backend.main:app` from the project root, Python needs `Backend.menu_manager`. When Render or `Testing/test_backend.py` runs directly from inside `Backend/`, Python needs `menu_manager`. This `try/except` makes **both** work seamlessly. |

---

## 1. App Creation, CORS, Static Images & Manager Singleton (Lines 15–44)

```python
app = FastAPI(
    title="Restaurant Menu API",
    description="A simple FastAPI + Pandas + OOP backend for performing CRUD operations on a restaurant menu.",
    version="1.1.0",
)

# Enable CORS for local dev and deployed Vercel origins (configurable via ALLOWED_ORIGINS)
raw_origins = os.getenv(
    "ALLOWED_ORIGINS",
    "http://localhost:5173,http://127.0.0.1:5173",
)
allowed_origins = [origin.strip() for origin in raw_origins.split(",") if origin.strip()]

app.add_middleware(
    CORSMiddleware,
    allow_origins=allowed_origins,
    allow_origin_regex=r"https://.*\.vercel\.app",
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Serve locally downloaded dish photos from root/menu_images at /images/<filename>
MENU_IMAGES_DIR = os.path.abspath(
    os.path.join(os.path.dirname(__file__), "..", "menu_images")
)
os.makedirs(MENU_IMAGES_DIR, exist_ok=True)
app.mount("/images", StaticFiles(directory=MENU_IMAGES_DIR), name="images")

manager = MenuManager()
```

### Line-by-Line Breakdown

| Lines | Code | What it does | Why it's there |
| :--- | :--- | :--- | :--- |
| **15–19** | `app = FastAPI(title=..., description=..., version="1.1.0")` | Creates the FastAPI application instance with metadata. | `app` is the ASGI server entry point that Uvicorn runs. The `title`, `description`, and `version` appear automatically in the interactive Swagger UI at `/docs`. |
| **22–25** | `raw_origins = os.getenv("ALLOWED_ORIGINS", "http://localhost:5173,http://127.0.0.1:5173")` | Reads a comma-separated list of allowed frontend URLs from the `ALLOWED_ORIGINS` env var, defaulting to Vite's local dev URLs. | Lets you configure production domains in Render's dashboard without editing code, while working out of the box locally with Vite (`5173`). |
| **26** | `allowed_origins = [origin.strip() for origin in raw_origins.split(",") if origin.strip()]` | Splits the string by commas, strips accidental spaces, and ignores empty entries. | Prevents a typo like `"https://site.com, "` from adding an invalid blank origin or space-padded URL that breaks CORS matching. |
| **28–35** | `app.add_middleware(CORSMiddleware, ...)` | Registers CORS middleware on every request/response. | **Why `allow_origin_regex=r"https://.*\.vercel\.app"`?** Automatically allows `cravebite-nine.vercel.app` and any Vercel preview URLs over HTTPS without hardcoding each one. **`allow_methods=["*"]` & `allow_headers=["*"]`** allow `GET`, `POST`, `PUT`, `DELETE`, `OPTIONS` preflight requests, and `Content-Type: application/json`. |
| **38–40** | `MENU_IMAGES_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "menu_images"))` | Computes the absolute path to the root `menu_images/` folder relative to `main.py`. | Works regardless of which working directory Uvicorn is launched from. |
| **41** | `os.makedirs(MENU_IMAGES_DIR, exist_ok=True)` | Ensures the `menu_images/` directory exists before mounting it. | `StaticFiles(directory=...)` crashes at startup with `RuntimeError` if the folder doesn't exist. |
| **42** | `app.mount("/images", StaticFiles(directory=MENU_IMAGES_DIR), name="images")` | Maps any URL starting with `/images/...` to serve the matching file from `menu_images/`. | When a dish has `"image": "/images/tomato_soup.jpg"`, the browser fetches `https://<backend>/images/tomato_soup.jpg` and gets the actual JPEG image. |
| **44** | `manager = MenuManager()` | Instantiates a single shared `MenuManager` object at startup. | Loads `menu.csv` into RAM **once** when the server boots instead of re-reading the CSV on every single API request. |

> **10-Second Viva Summary:** "The top of `main.py` initializes FastAPI, handles dual local/package imports, configures CORS for local Vite and Vercel deployments, mounts `menu_images/` at `/images`, and creates a single shared `MenuManager` instance."

---

## 2. `home()` — `GET /` (Lines 47–52)

**Plain-English Summary:** A lightweight health-check endpoint at the root URL that confirms the API is running.

```python
@app.get("/", tags=["General"])
def home():
    """Health check and welcome message."""
    return {
        "message": "Welcome to the Restaurant Menu API! Visit /docs to test the endpoints."
    }
```

### Line-by-Line Breakdown

| Lines | Code | What it does | Why it's there |
| :--- | :--- | :--- | :--- |
| **47** | `@app.get("/", tags=["General"])` | Registers `home()` as the handler for `GET /` and groups it under `"General"` in Swagger `/docs`. | Gives Render health checks, the frontend's `checkHealth()`, and humans opening the base URL a clean `200 OK` instead of a `404`. |
| **48–52** | `def home(): return {"message": ...}` | Returns a simple JSON welcome dict. | Points developers directly to `/docs` to explore and test the API. |

---

## 3. `read_menu()` — `GET /menu` (Lines 55–58)

**Plain-English Summary:** Returns all dishes in the menu, or filters them by category if `?category=...` is passed in the URL.

```python
@app.get("/menu", response_model=list[MenuItem], tags=["Menu CRUD"])
def read_menu(category: Optional[str] = None):
    """Get all menu items, optionally filtered by category."""
    return manager.get_all_items(category=category)
```

### Line-by-Line Breakdown

| Line | Code | What it does | Why it's there |
| :--- | :--- | :--- | :--- |
| **55** | `@app.get("/menu", response_model=list[MenuItem], tags=["Menu CRUD"])` | Maps `GET /menu` and enforces that the response is a JSON list of `MenuItem` objects. | `response_model=list[MenuItem]` validates outgoing data against `models.py` and auto-generates the exact JSON schema in `/docs`. |
| **56** | `def read_menu(category: Optional[str] = None):` | Declares an optional query parameter `category` (defaults to `None`). | Because `category` is not in the URL path `"/menu"`, FastAPI automatically reads it from the query string (e.g., `/menu?category=Starter`). |
| **58** | `return manager.get_all_items(category=category)` | Delegates filtering and retrieval to `MenuManager` and returns the list. | Keeps `main.py` thin (routing only) and leaves all Pandas logic inside `menu_manager.py` (clean separation of concerns). |

---

## 4. `read_stats()` — `GET /menu/stats` (Lines 61–65)

**Plain-English Summary:** Returns summary pricing statistics (`total_items`, `avg_price`, `min_price`, `max_price`) for the menu.

```python
# IMPORTANT: Static route '/menu/stats' must be declared BEFORE '/menu/{item_id}'
@app.get("/menu/stats", response_model=MenuStats, tags=["Analytics"])
def read_stats():
    """Get summary statistics (count, average, min, and max price) of the menu."""
    return manager.get_stats()
```

### Line-by-Line Breakdown

| Line | Code | What it does | Why it's there |
| :--- | :--- | :--- | :--- |
| **61** | `# IMPORTANT: Static route '/menu/stats' must be declared BEFORE '/menu/{item_id}'` | Documents the critical FastAPI route-ordering rule. | **Favorite viva question!** FastAPI matches routes top-to-bottom. If `/menu/{item_id}` were declared first, a request to `/menu/stats` would match `{item_id} = "stats"`, try to parse `"stats"` as an `int`, and crash with `422 Unprocessable Entity`! |
| **62** | `@app.get("/menu/stats", response_model=MenuStats, tags=["Analytics"])` | Maps `GET /menu/stats`, validates output against `MenuStats`, and tags it under `"Analytics"`. | Guarantees the frontend stats dashboard always receives the exact 4 numeric fields. |
| **65** | `return manager.get_stats()` | Calls `MenuManager.get_stats()` (which uses NumPy). | Returns the computed stats dict. |

---

## 5. `read_item()` — `GET /menu/{item_id}` (Lines 68–74)

**Plain-English Summary:** Fetches a single dish by its numeric ID, or returns `404 Not Found` if it doesn't exist.

```python
@app.get("/menu/{item_id}", response_model=MenuItem, tags=["Menu CRUD"])
def read_item(item_id: int):
    """Get a single menu item by its ID."""
    item = manager.get_item_by_id(item_id)
    if not item:
        raise HTTPException(status_code=404, detail=f"Menu item with ID {item_id} not found.")
    return item
```

### Line-by-Line Breakdown

| Line | Code | What it does | Why it's there |
| :--- | :--- | :--- | :--- |
| **68** | `@app.get("/menu/{item_id}", response_model=MenuItem, tags=["Menu CRUD"])` | Defines a dynamic path parameter `{item_id}` and expects a single `MenuItem` response. | Allows fetching any specific dish like `GET /menu/2`. |
| **69** | `def read_item(item_id: int):` | Extracts `item_id` from the URL and automatically converts/validates it as an `int`. | If someone requests `/menu/abc`, FastAPI automatically rejects it with `422 Unprocessable Entity` before our code even runs. |
| **71** | `item = manager.get_item_by_id(item_id)` | Looks up the item in `MenuManager` (returns `dict` or `None`). | Separates data lookup from HTTP status handling. |
| **72–73** | `if not item: raise HTTPException(status_code=404, detail=...)` | Returns HTTP `404 Not Found` with a clear message if `item` is `None`. | REST best practice: never return `200 OK` with `null` when a requested resource ID doesn't exist. |
| **74** | `return item` | Returns the found dish as JSON with `200 OK`. | Validated against `MenuItem`. |

---

## 6. `create_item()` — `POST /menu` (Lines 77–94)

**Plain-English Summary:** Creates a new dish after Pydantic validates the request body, and translates duplicate or file-lock errors into proper HTTP status codes.

```python
@app.post("/menu", response_model=MenuItem, status_code=201, tags=["Menu CRUD"])
def create_item(item: MenuItemCreate):
    """Add a new item to the restaurant menu."""
    try:
        return manager.add_item(
            name=item.name,
            category=item.category,
            price=item.price,
            available=item.available,
            image=item.image or "",
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    except PermissionError:
        raise HTTPException(
            status_code=500,
            detail="Could not save menu.csv. Please close it if open in Excel and try again.",
        )
```

### Line-by-Line Breakdown

| Lines | Code | What it does | Why it's there |
| :--- | :--- | :--- | :--- |
| **77** | `@app.post("/menu", response_model=MenuItem, status_code=201, tags=["Menu CRUD"])` | Maps `POST /menu`, sets the success status code to `201 Created`, and returns the newly created `MenuItem` (including its generated `id`). | REST standard: creating a new resource returns `201 Created` (not `200 OK`). |
| **78** | `def create_item(item: MenuItemCreate):` | Tells FastAPI to parse and validate the JSON request body using the `MenuItemCreate` Pydantic schema. | Automatically strips whitespace and rejects empty names or `price <= 0` with `422 Unprocessable Entity` before `add_item()` is ever called. |
| **80–87** | `try: return manager.add_item(..., image=item.image or "")` | Passes validated fields to `MenuManager.add_item()`. | `item.image or ""` converts `None` (since `image` is `Optional[str]`) to an empty string `""`. |
| **88–89** | `except ValueError as exc: raise HTTPException(status_code=400, detail=str(exc))` | Catches `ValueError` (raised by `add_item` on duplicate dish names) and converts it into HTTP `400 Bad Request`. | Keeps `MenuManager` HTTP-agnostic (it raises standard Python `ValueError`), while `main.py` translates it to the proper HTTP client error (`400`). |
| **90–94** | `except PermissionError: raise HTTPException(status_code=500, detail=...)` | Catches OS file-lock errors when writing `menu.csv` and returns a helpful `500 Internal Server Error`. | On Windows, if a developer has `Database/menu.csv` open in Microsoft Excel, Pandas raises `PermissionError`. This gives a human-friendly fix message instead of a silent crash. |

---

## 7. `update_item()` — `PUT /menu/{item_id}` (Lines 97–119)

**Plain-English Summary:** Updates an existing dish by ID, handling duplicate name conflicts (`400`), file locks (`500`), and missing IDs (`404`).

```python
@app.put("/menu/{item_id}", response_model=MenuItem, tags=["Menu CRUD"])
def update_item(item_id: int, item: MenuItemCreate):
    """Update an existing menu item by its ID."""
    try:
        updated = manager.update_item(
            item_id=item_id,
            name=item.name,
            category=item.category,
            price=item.price,
            available=item.available,
            image=item.image or "",
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    except PermissionError:
        raise HTTPException(
            status_code=500,
            detail="Could not save menu.csv. Please close it if open in Excel and try again.",
        )

    if not updated:
        raise HTTPException(status_code=404, detail=f"Menu item with ID {item_id} not found.")
    return updated
```

### Line-by-Line Breakdown

| Lines | Code | What it does | Why it's there |
| :--- | :--- | :--- | :--- |
| **97–98** | `@app.put("/menu/{item_id}", ...)` + `def update_item(item_id: int, item: MenuItemCreate):` | Combines a **path parameter** (`item_id: int`) with a **JSON request body** (`item: MenuItemCreate`). | Reuses `MenuItemCreate` so updates follow the exact same validation rules as creates, while `item_id` comes from the URL so clients can't accidentally change an item's ID. |
| **100–108** | `try: updated = manager.update_item(...)` | Attempts to update the matching row in `MenuManager`. | Returns the updated dict if found, or `None` if `item_id` doesn't exist. |
| **109–115** | `except ValueError -> 400` / `except PermissionError -> 500` | Translates duplicate name conflicts (renaming to *another* existing dish's name) to `400`, and CSV lock errors to `500`. | Same clean domain-to-HTTP error translation pattern as `create_item()`. |
| **117–118** | `if not updated: raise HTTPException(status_code=404, ...)` | Checks if `update_item()` returned `None` and raises `404 Not Found`. | Placed cleanly after the `try/except` block so `HTTPException` isn't accidentally caught by anything else. |
| **119** | `return updated` | Returns the updated `MenuItem` with `200 OK`. | Frontend immediately updates the dish card with the server's confirmed values. |

---

## 8. `delete_item()` — `DELETE /menu/{item_id}` (Lines 122–135)

**Plain-English Summary:** Deletes a dish by ID, returning `200 OK` with a confirmation message, `404` if it wasn't found, or `500` if `menu.csv` couldn't be saved.

```python
@app.delete("/menu/{item_id}", tags=["Menu CRUD"])
def delete_item(item_id: int):
    """Delete a menu item by its ID."""
    try:
        deleted = manager.delete_item(item_id)
    except PermissionError:
        raise HTTPException(
            status_code=500,
            detail="Could not save menu.csv. Please close it if open in Excel and try again.",
        )

    if not deleted:
        raise HTTPException(status_code=404, detail=f"Menu item with ID {item_id} not found.")
    return {"message": f"Menu item with ID {item_id} deleted successfully."}
```

### Line-by-Line Breakdown

| Lines | Code | What it does | Why it's there |
| :--- | :--- | :--- | :--- |
| **122–123** | `@app.delete("/menu/{item_id}", tags=["Menu CRUD"])` + `def delete_item(item_id: int):` | Maps `DELETE /menu/{item_id}` and validates `item_id` as an integer. | Notice there is no `response_model=MenuItem` here because the endpoint returns a simple confirmation message dict, not a dish object. |
| **125–131** | `try: deleted = manager.delete_item(item_id)` + `except PermissionError -> 500` | Calls `MenuManager.delete_item()` (returns `True` or `False`) and handles CSV file-lock errors. | No `except ValueError` is needed here because deleting an item cannot cause a duplicate-name conflict. |
| **133–134** | `if not deleted: raise HTTPException(status_code=404, ...)` | Returns `404 Not Found` if the ID didn't exist (or was already deleted). | Prevents silent false positives when deleting a non-existent ID. |
| **135** | `return {"message": f"Menu item with ID {item_id} deleted successfully."}` | Returns a JSON confirmation message with `200 OK`. | Displayed as a toast notification in the React frontend and asserted in `Testing/test_backend.py`. |

---

## Quick Cheat Sheet: HTTP Status Codes Used in `main.py`

| Status Code | Meaning | When `main.py` Returns It |
| :--- | :--- | :--- |
| **200 OK** | Request succeeded | `GET /`, `GET /menu`, `GET /menu/stats`, `GET /menu/{id}`, `PUT /menu/{id}`, `DELETE /menu/{id}` |
| **201 Created** | New resource created | `POST /menu` when a dish is successfully added |
| **400 Bad Request** | Business-rule violation | Duplicate dish name (`ValueError` from `MenuManager`) on `POST` or `PUT` |
| **404 Not Found** | Resource ID doesn't exist | `GET`, `PUT`, or `DELETE` with an unknown `item_id` |
| **422 Unprocessable Entity** | Schema / type validation failed | Automatic from FastAPI + Pydantic (e.g., `price <= 0`, blank `"   "` name, or non-integer `/menu/abc`) |
| **500 Internal Server Error** | Server-side storage failure | `PermissionError` when `menu.csv` is locked (e.g., open in Excel) |

## Top "Why?" Questions an Interviewer Might Ask About `main.py`

1. **Why are all routes `def` instead of `async def`?**
   Because `MenuManager` uses synchronous Pandas/CSV file I/O and `threading.Lock()`. In FastAPI, standard `def` routes automatically run in a background thread pool so they don't block the main event loop.
2. **Why is `422` different from `400` in your API?**
   `422` is raised automatically by **Pydantic** when the *format/shape* of the input is invalid (negative price, empty string, wrong type). `400` is raised by our **business logic** (`MenuManager`) when the input is well-formed, but violates a domain rule (duplicate dish name).
3. **Why does `main.py` catch `ValueError` instead of `MenuManager` raising `HTTPException` directly?**
   Separation of concerns! Keeping `MenuManager` free of FastAPI imports means it can be reused in CLI scripts, Streamlit, or unit tests without needing an HTTP server.
4. **Why must `/menu/stats` come before `/menu/{item_id}`?**
   Because FastAPI matches routes in top-to-bottom order. If `/menu/{item_id}` came first, `"stats"` would be captured as `item_id`, fail `int` conversion, and return a `422` error.
