# CraveBite — Restaurant Menu Management System

A decoupled, full-stack Restaurant Menu CRUD application built with **FastAPI**, **Pandas**, **NumPy**, **Object-Oriented Programming (OOP)**, and **React (Vite)**.

- **Live Frontend (Vercel):** [https://cravebite-nine.vercel.app/](https://cravebite-nine.vercel.app/)
- **Interactive System Design Page:** Open `index.html` in the root directory (or run `start index.html`) for an interactive architecture map with file-level tooltips and direct links.
- **Repository:** [https://github.com/LegitScarf/restaurant](https://github.com/LegitScarf/restaurant)

---

## Why This Project Was Built

During Python programming training (covering **NumPy**, **Pandas**, **OOP**, and **FastAPI**), two concepts frequently cause confusion for learners:

1. **Why do we need a backend API if Python can read and modify data directly?**
2. **How do different HTTP methods (`GET`, `POST`, `PUT`, `DELETE`), path/query parameters, and status codes work together in a real application?**

CraveBite was designed specifically to answer those questions with simple, readable code—avoiding heavy database servers or unnecessary complexity:

- **Separation of Concerns:** The frontend never touches the data file directly. Every user action sends a standard HTTP JSON request to FastAPI. In fact, the frontend was originally built in Streamlit (`study/legacy_streamlit/`) and later upgraded to React with **zero changes** to the backend CRUD business logic.
- **Hands-On REST Semantics:** Every menu operation maps directly to a REST endpoint (`GET` to read/filter, `POST` to create, `PUT` to update or toggle availability, `DELETE` to remove) with clear HTTP status codes (`200`, `201`, `400`, `404`, `422`).
- **Practical OOP & Pandas:** Instead of mixing DataFrame operations into API routes, all data logic is encapsulated inside a single `MenuManager` class backed by a lightweight `menu.csv` file, making the codebase easy to read and straightforward to migrate to a relational database later.

---

## System Architecture

```text
React + Vite SPA (Vercel)
        │
        │  HTTP / JSON (GET, POST, PUT, DELETE)
        ▼
FastAPI Backend (Render)
  ├── Backend/main.py          (REST routes, CORS, /images static serving)
  ├── Backend/models.py        (Pydantic validation & response schemas)
  └── Backend/menu_manager.py  (OOP MenuManager, Pandas DataFrame, NumPy stats)
        │
        │  read_csv() / to_csv()
        ▼
Database/menu.csv + menu_images/ (20 curated dishes & local food photos)
```

---

## Project Structure

```text
Restaurant/
├── index.html                  # Interactive system design showcase with hover tooltips
├── Backend/
│   ├── main.py                 # FastAPI application, CORS, static image mount, 7 endpoints
│   ├── menu_manager.py         # OOP MenuManager wrapping Pandas DataFrame + NumPy stats
│   ├── models.py               # Pydantic schemas (MenuItemCreate, MenuItem, MenuStats)
│   └── requirements.txt        # Lean backend dependencies for Render deployment
├── Database/
│   └── menu.csv                # 20 seeded menu items across 4 categories
├── menu_images/                # 20 locally stored dish photos served at /images/<file>
├── Frontend/
│   ├── package.json            # React + Vite + lucide-react
│   ├── vercel.json             # SPA rewrite configuration for Vercel
│   └── src/
│       ├── App.jsx             # Main UI state, search, sorting, modals, theme switcher
│       ├── themes.js           # 6 live brand color palettes (persisted in localStorage)
│       ├── api/menuApi.js      # Browser fetch() client pointing to VITE_API_BASE_URL
│       └── components/         # HeroSection, FilterBar, DishCard, DishModal, DeleteModal, Toast, Footer
├── Testing/
│   └── test_backend.py         # 12 unit and end-to-end HTTP tests (unittest)
├── env/
│   └── requirements.txt        # Full local Python requirements
└── study/                      # Technical analyses, action plans, and legacy Streamlit UI
```

---

## REST API Endpoints

| Method | Endpoint | Purpose | Success Status |
| :--- | :--- | :--- | :---: |
| `GET` | `/` | Health check and welcome message | `200 OK` |
| `GET` | `/menu` | Retrieve all menu items (supports `?category=Starter`) | `200 OK` |
| `GET` | `/menu/stats` | Menu count, average, min, and max price (NumPy) | `200 OK` |
| `GET` | `/menu/{item_id}` | Retrieve a single dish by ID (`404` if not found) | `200 OK` |
| `POST` | `/menu` | Add a new dish (validates input, rejects duplicates) | `201 Created` |
| `PUT` | `/menu/{item_id}` | Update dish details or toggle availability | `200 OK` |
| `DELETE` | `/menu/{item_id}` | Remove a dish from the menu | `200 OK` |

Interactive API documentation is available automatically at `/docs` (Swagger UI).

---

## Running Locally

### Prerequisites
- Python 3.11+
- Node.js 20+ (with `npm`)

### 1. Start the FastAPI Backend
```powershell
pip install -r Backend/requirements.txt
python -m uvicorn Backend.main:app --reload
```
- API Server: `http://127.0.0.1:8000`
- Swagger UI: `http://127.0.0.1:8000/docs`

### 2. Start the React Frontend (in a second terminal)
```powershell
cd Frontend
npm install
npm run dev
```
- Web UI: `http://localhost:5173`

### 3. Run the Backend Test Suite
```powershell
python -u Testing/test_backend.py
```

---

## Deployment Overview

- **Backend (Render):** Deployed from repository root using `pip install -r Backend/requirements.txt` and `uvicorn Backend.main:app --host 0.0.0.0 --port $PORT --workers 1` (`PYTHON_VERSION=3.12.8`).
- **Frontend (Vercel):** Deployed with Root Directory set to `Frontend`, build command `npm run build`, output directory `dist`, and environment variable `VITE_API_BASE_URL` pointing to the Render service URL.

For full architecture notes and migration studies, see the documents in the `study/` directory.
