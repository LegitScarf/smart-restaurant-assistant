# Restaurant Menu Management System — Technical Analysis & Blueprint

> **Target Audience:** Python Trainees (Capgemini)  
> **Core Stack:** Python, OOP, Pandas (with light NumPy), FastAPI, Streamlit  
> **Hosting:** 100% Local (`localhost`)  
> **Design Philosophy:** Maximum clarity, minimum complexity — every file has one clear job so students can trace data from UI click to DataFrame and back.

---

## 1. Executive Summary & Learning Goals

The goal of this project is to build a **locally hosted Restaurant Menu CRUD (Create, Read, Update, Delete) application** that demystifies how APIs work.

Many beginners struggle with two questions:
1. *"Why do we need a backend API if Python can already read/write data directly?"*
2. *"What is the actual difference between `GET`, `POST`, `PUT`, and `DELETE` endpoints?"*

This project answers both by separating the application into **three simple, distinct layers**:
- **Data Layer (OOP + Pandas):** Manages the menu data in a Pandas DataFrame (backed by a simple local CSV file).
- **API Layer (FastAPI):** Exposes clear HTTP endpoints (`GET`, `POST`, `PUT`, `DELETE`) to interact with the DataFrame.
- **UI Layer (Streamlit):** Provides an interactive web interface that **never touches the DataFrame directly** — instead, it talks to FastAPI over HTTP using Python's `requests` library.

### How Your Training Topics Fit Together

| Training Topic | Role in This Project |
| :--- | :--- |
| **OOP (Classes & Objects)** | `MenuManager` class encapsulates the DataFrame and all CRUD logic; Pydantic classes define menu item structure. |
| **Pandas** | Acts as the in-memory database (`DataFrame`) with simple `.csv` persistence so data survives restarts. |
| **NumPy** | Optional lightweight analytics (e.g., mean, min, max menu prices) on the price column. |
| **FastAPI** | Creates the REST API server, validates inputs automatically, and provides interactive `/docs` (Swagger UI). |
| **Streamlit** | Builds an interactive frontend in pure Python with zero HTML/CSS/JavaScript required. |

---

## 2. System Architecture

Everything runs locally on your machine across **two local servers** (two terminals):

```mermaid
flowchart LR
    User["User (Browser)"] --> UI["Streamlit UI<br/>localhost:8501"]
    UI -- "HTTP Requests<br/>(GET, POST, PUT, DELETE)" --> API["FastAPI Backend<br/>localhost:8000"]
    API -- "JSON Responses<br/>(200, 201, 404)" --> UI
    API --> OOP["MenuManager Class<br/>(OOP Logic)"]
    OOP --> DF["Pandas DataFrame<br/>(In-Memory Table)"]
    DF <--> CSV["menu.csv<br/>(Local Persistence)"]
```

### Tracing One Request End-to-End (Example: Adding a Dish)
1. **User** fills out the "Add Menu Item" form in Streamlit (`http://localhost:8501`) and clicks **Add**.
2. **Streamlit** sends an HTTP `POST` request with JSON data (`{"name": "Paneer Tikka", "category": "Starter", "price": 250.0, "available": true}`) to `http://localhost:8000/menu`.
3. **FastAPI** receives the request, validates the JSON against the `MenuItemCreate` Pydantic model, and calls `menu_manager.add_item(...)`.
4. **MenuManager (OOP)** assigns the next `id`, appends a new row to the **Pandas DataFrame**, and saves it to `menu.csv`.
5. **FastAPI** returns HTTP `201 Created` with the newly created item as JSON.
6. **Streamlit** reads the response and shows a green success banner to the user.

---

## 3. Recommended Project Structure

Keep the folder structure flat and clean so anyone can understand the entire project in 2 minutes:

```text
Restaurant/
├── menu.csv             # Auto-created sample menu data (acts as flat-file storage)
├── models.py            # Pydantic models (defines what a valid Menu Item looks like)
├── menu_manager.py      # OOP class wrapping the Pandas DataFrame (CRUD logic)
├── main.py              # FastAPI app (HTTP endpoints: GET, POST, PUT, DELETE)
├── app.py               # Streamlit UI (calls FastAPI endpoints via `requests`)
└── requirements.txt     # List of Python packages to install
```

> **Why separate `menu_manager.py` and `main.py`?**  
> Putting all Pandas code inside `main.py` makes the API routes messy. Separating them teaches **Separation of Concerns**: `main.py` only cares about HTTP (routes, status codes, JSON), while `menu_manager.py` only cares about data (Pandas rows and columns).

---

## 4. Data Design (Pandas DataFrame)

Instead of setting up SQL or a database server, we use a single **Pandas DataFrame** with 5 clear columns:

| Column | Data Type | Example | Notes |
| :--- | :--- | :--- | :--- |
| `id` | `int` | `1` | Unique identifier, auto-incremented (`max(id) + 1`) |
| `name` | `str` | `"Margherita Pizza"` | Name of the dish |
| `category` | `str` | `"Main Course"` | e.g., `Starter`, `Main Course`, `Dessert`, `Beverage` |
| `price` | `float` | `299.0` | Price in INR (must be `> 0`) |
| `available` | `bool` | `True` | Whether the dish is currently in stock |

### Why Back the DataFrame with `menu.csv`?
- **Pure in-memory DataFrame** works, *but* every time FastAPI reloads (`--reload`), your added items disappear.
- **DataFrame + `to_csv("menu.csv", index=False)`** is still 100% Pandas (just two lines of code: `pd.read_csv` on startup and `df.to_csv` after each write) and makes live demos to your trainer completely reliable.
- If `menu.csv` doesn't exist yet, `MenuManager.__init__()` can automatically seed it with 4–5 starter dishes so the app is never empty on first launch.

---

## 5. REST API Endpoint Design

This table directly addresses student confusion around **HTTP methods, URLs, and status codes**:

| Operation | HTTP Method | Endpoint | Input | Success Code | What It Does |
| :--- | :--- | :--- | :--- | :--- | :--- |
| **Read All** | `GET` | `/menu` | Optional query: `?category=Starter` | `200 OK` | Returns all menu items (or filtered by category) |
| **Read One** | `GET` | `/menu/{item_id}` | Path param: `item_id` | `200 OK` | Returns a single item by ID (or `404`) |
| **Stats** | `GET` | `/menu/stats` | None | `200 OK` | Returns count, average, min, and max price (uses NumPy/Pandas) |
| **Create** | `POST` | `/menu` | JSON Body (`name`, `category`, `price`, `available`) | `201 Created` | Adds a new dish and returns it with its new `id` |
| **Update** | `PUT` | `/menu/{item_id}` | Path param: `item_id` + JSON Body | `200 OK` | Updates an existing dish's details (or `404`) |
| **Delete** | `DELETE` | `/menu/{item_id}` | Path param: `item_id` | `200 OK` | Removes the dish from the DataFrame (or `404`) |

### Key API Concepts Demonstrated Clearly
1. **Path Parameters** (`/menu/{item_id}`): Used when targeting a *specific* resource (e.g., `/menu/3`).
2. **Query Parameters** (`/menu?category=Dessert`): Used for optional filtering without changing the URL structure.
3. **Request Body** (JSON in `POST` and `PUT`): Used when sending structured data to create or update a resource.
4. **HTTP Status Codes**:
   - `200 OK`: Request succeeded.
   - `201 Created`: New resource was successfully created.
   - `404 Not Found`: The requested `item_id` does not exist.
   - `422 Unprocessable Entity`: Automatically returned by FastAPI if the user sends invalid data (e.g., negative price or missing name).

> **Important FastAPI Route Order Note:**  
> Define `@app.get("/menu/stats")` **before** `@app.get("/menu/{item_id}")`. Otherwise, FastAPI will try to interpret `"stats"` as an integer `item_id` and fail with a validation error!

---

## 6. Simple Reference Implementation Blueprint

Below is the simplest, cleanest way to structure each file. Notice how every function is short (5–15 lines) and easy to read aloud during a code walkthrough.

### Step 1: `models.py` (Data Validation with Pydantic)
```python
from pydantic import BaseModel, Field

class MenuItemCreate(BaseModel):
    name: str = Field(..., min_length=1, example="Paneer Tikka")
    category: str = Field(..., min_length=1, example="Starter")
    price: float = Field(..., gt=0, example=250.0)
    available: bool = True

class MenuItem(MenuItemCreate):
    id: int
```
- **OOP Concept Used:** Inheritance! `MenuItem` inherits all fields from `MenuItemCreate` and simply adds `id: int`.

---

### Step 2: `menu_manager.py` (OOP + Pandas + NumPy)
```python
import os
import numpy as np
import pandas as pd

class MenuManager:
    def __init__(self, csv_path: str = "menu.csv"):
        self.csv_path = csv_path
        self.columns = ["id", "name", "category", "price", "available"]
        self.df = self._load_data()

    def _load_data(self) -> pd.DataFrame:
        if os.path.exists(self.csv_path):
            return pd.read_csv(self.csv_path)
        # Seed initial data if CSV does not exist
        initial_data = [
            {"id": 1, "name": "Tomato Soup", "category": "Starter", "price": 120.0, "available": True},
            {"id": 2, "name": "Margherita Pizza", "category": "Main Course", "price": 299.0, "available": True},
            {"id": 3, "name": "Gulab Jamun", "category": "Dessert", "price": 90.0, "available": True},
            {"id": 4, "name": "Cold Coffee", "category": "Beverage", "price": 110.0, "available": True},
        ]
        df = pd.DataFrame(initial_data, columns=self.columns)
        df.to_csv(self.csv_path, index=False)
        return df

    def _save_data(self):
        self.df.to_csv(self.csv_path, index=False)

    def get_all_items(self, category: str = None) -> list[dict]:
        data = self.df
        if category:
            data = data[data["category"].str.lower() == category.lower()]
        return data.to_dict(orient="records")

    def get_item_by_id(self, item_id: int) -> dict | None:
        match = self.df[self.df["id"] == item_id]
        if match.empty:
            return None
        return match.iloc[0].to_dict()

    def add_item(self, name: str, category: str, price: float, available: bool) -> dict:
        next_id = 1 if self.df.empty else int(self.df["id"].max()) + 1
        new_item = {
            "id": next_id,
            "name": name,
            "category": category,
            "price": float(price),
            "available": bool(available),
        }
        self.df = pd.concat([self.df, pd.DataFrame([new_item])], ignore_index=True)
        self._save_data()
        return new_item

    def update_item(self, item_id: int, name: str, category: str, price: float, available: bool) -> dict | None:
        mask = self.df["id"] == item_id
        if not mask.any():
            return None
        self.df.loc[mask, ["name", "category", "price", "available"]] = [
            name, category, float(price), bool(available)
        ]
        self._save_data()
        return self.get_item_by_id(item_id)

    def delete_item(self, item_id: int) -> bool:
        mask = self.df["id"] == item_id
        if not mask.any():
            return False
        self.df = self.df[~mask].reset_index(drop=True)
        self._save_data()
        return True

    def get_stats(self) -> dict:
        if self.df.empty:
            return {"total_items": 0, "avg_price": 0.0, "min_price": 0.0, "max_price": 0.0}
        prices = self.df["price"].to_numpy()
        return {
            "total_items": int(len(prices)),
            "avg_price": round(float(np.mean(prices)), 2),
            "min_price": float(np.min(prices)),
            "max_price": float(np.max(prices)),
        }
```

---

### Step 3: `main.py` (FastAPI Backend)
```python
from fastapi import FastAPI, HTTPException
from models import MenuItem, MenuItemCreate
from menu_manager import MenuManager

app = FastAPI(title="Restaurant Menu API", version="1.0")
manager = MenuManager()

@app.get("/")
def home():
    return {"message": "Welcome to the Restaurant Menu API! Visit /docs to test endpoints."}

@app.get("/menu", response_model=list[MenuItem])
def read_menu(category: str = None):
    return manager.get_all_items(category=category)

@app.get("/menu/stats")
def read_stats():
    return manager.get_stats()

@app.get("/menu/{item_id}", response_model=MenuItem)
def read_item(item_id: int):
    item = manager.get_item_by_id(item_id)
    if not item:
        raise HTTPException(status_code=404, detail=f"Item with ID {item_id} not found")
    return item

@app.post("/menu", response_model=MenuItem, status_code=201)
def create_item(item: MenuItemCreate):
    return manager.add_item(item.name, item.category, item.price, item.available)

@app.put("/menu/{item_id}", response_model=MenuItem)
def update_item(item_id: int, item: MenuItemCreate):
    updated = manager.update_item(item_id, item.name, item.category, item.price, item.available)
    if not updated:
        raise HTTPException(status_code=404, detail=f"Item with ID {item_id} not found")
    return updated

@app.delete("/menu/{item_id}")
def delete_item(item_id: int):
    deleted = manager.delete_item(item_id)
    if not deleted:
        raise HTTPException(status_code=404, detail=f"Item with ID {item_id} not found")
    return {"message": f"Item {item_id} deleted successfully"}
```

---

### Step 4: `app.py` (Streamlit Interactive Frontend)

Structure the UI into **4 clean tabs** — one for each CRUD operation — so the mapping between UI actions and HTTP methods is immediately obvious:

1. **Tab 1 — View Menu (`GET /menu` & `GET /menu/stats`)**
   - Displays summary metrics (`st.metric`) for Total Items, Avg Price, Min Price, Max Price.
   - Dropdown to filter by Category (`All`, `Starter`, `Main Course`, `Dessert`, `Beverage`).
   - Displays the menu as a clean table (`st.dataframe`).
2. **Tab 2 — Add Item (`POST /menu`)**
   - Form (`st.form`) with Name, Category, Price, and Available checkbox.
   - Calls `requests.post(f"{API_URL}/menu", json=payload)`.
3. **Tab 3 — Update Item (`PUT /menu/{id}`)**
   - Dropdown to pick an existing item (e.g., `"2 - Margherita Pizza"`).
   - Pre-fills the form with that item's current values so editing is effortless.
   - Calls `requests.put(f"{API_URL}/menu/{item_id}", json=payload)`.
4. **Tab 4 — Delete Item (`DELETE /menu/{id}`)**
   - Dropdown to pick an item and a **Delete** button.
   - Calls `requests.delete(f"{API_URL}/menu/{item_id}")`.

> **Educational Bonus Feature (Highly Recommended):**  
> Add a small `st.expander("See API Call Details")` after each action showing:
> - **Method & URL** (e.g., `POST http://127.0.0.1:8000/menu`)
> - **Status Code** (e.g., `201`)
> - **JSON Response** (`st.json(response.json())`)  
> This turns the UI into a live teaching tool for both students and the trainer!

---

## 7. Common Pitfalls & How to Avoid Them

| Pitfall | Why It Happens | Simple Fix |
| :--- | :--- | :--- |
| **`TypeError: Object of type int64 is not JSON serializable`** | Pandas/NumPy return `np.int64` / `np.float64` instead of native Python `int`/`float`. | Explicitly cast with `int(...)` and `float(...)`, and use `df.to_dict(orient="records")`. |
| **`/menu/stats` returns `422 Validation Error`** | `/menu/{item_id}` was declared before `/menu/stats`. | Always place static routes (`/menu/stats`) **above** dynamic routes (`/menu/{item_id}`). |
| **`ConnectionError` in Streamlit** | FastAPI server wasn't started before opening Streamlit. | Wrap `requests` calls in `try ... except requests.exceptions.ConnectionError:` and show `st.error("Backend API is not running. Start FastAPI first!")`. |
| **Crash when adding first item to empty DataFrame** | `self.df["id"].max()` returns `NaN` on an empty DataFrame. | Check `if self.df.empty: next_id = 1` before calling `.max()`. |
| **Stale data shown in Streamlit after update/delete** | Streamlit doesn't refresh until the next rerun. | Call `st.rerun()` (or show a refresh button) after successful `POST`/`PUT`/`DELETE`. |

---

## 8. Local Setup & Running the Demo

### Dependencies (`requirements.txt`)
```text
fastapi
uvicorn
pandas
numpy
streamlit
requests
```

### Running Locally (Two Terminals)
1. **Install packages:**
   ```bash
   pip install -r requirements.txt
   ```
2. **Terminal 1 — Start FastAPI Backend:**
   ```bash
   uvicorn main:app --reload
   ```
   - API runs at: `http://127.0.0.1:8000`
   - Interactive Swagger UI runs at: `http://127.0.0.1:8000/docs`
3. **Terminal 2 — Start Streamlit Frontend:**
   ```bash
   streamlit run app.py
   ```
   - Web UI runs at: `http://localhost:8501`

---

## 9. Suggested 5-Minute Demo Flow for Your Trainer

1. **Show the Architecture (30 sec):** Explain that Streamlit never reads `menu.csv` directly — all data flows through FastAPI.
2. **Demo Swagger UI at `/docs` (1.5 min):** Show FastAPI's auto-generated docs. Execute one `GET /menu` and one `POST /menu` right inside Swagger, and show a `404` error by requesting `/menu/999`.
3. **Demo Streamlit UI at `localhost:8501` (2 min):**
   - View the item you just added in Swagger appearing live in Streamlit.
   - Add, Update, and Delete an item from Streamlit.
   - Open the "API Call Details" expander to show the exact HTTP method, status code, and JSON response.
4. **Code Walkthrough (1 min):** Briefly open `menu_manager.py` (OOP + Pandas) and `main.py` (FastAPI routes) to highlight how clean and readable the separation of concerns is.

---

## 10. Suggested Team Task Division (3–4 Members)

If you are working as a team, the architecture splits cleanly into independent pieces:
- **Member 1 (Data & OOP):** Build and test `menu_manager.py` (Pandas DataFrame, CSV load/save, NumPy stats).
- **Member 2 (API & Validation):** Build `models.py` and `main.py` (FastAPI endpoints, error handling, Swagger testing).
- **Member 3 (Frontend UI):** Build `app.py` (Streamlit tabs, `requests` integration, "API Call Details" expander).
- **Member 4 (Integration & Testing):** Test edge cases (empty menu, invalid IDs, negative prices), write `requirements.txt`, and prepare the demo flow.
