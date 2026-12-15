# CraveBite — Minimum Viable Product (MVP) Document

- **Product Name:** CraveBite (Restaurant Menu Management System)
- **Live URL:** http://cravebite-nine.vercel.app/
- **Version:** v1.1.0 (MVP Live)
- **Tech Stack:** FastAPI + Pydantic + Pandas + NumPy + CSV (Backend) | React + Vite (Frontend)

---

## 1. Problem Statement & Product Vision

Small restaurants and cafes need a simple, fast way to maintain their digital menu—adding new dishes, updating prices, toggling availability, removing discontinued items, and tracking pricing metrics—without dealing with complex enterprise POS software or spreadsheets.

**CraveBite MVP** solves this with a clean, full-stack web application backed by a lightweight **FastAPI + Pandas/CSV** REST API, designed for both practical restaurant menu management and clear end-to-end API demonstration.

---

## 2. Target Users (MVP)

- **Restaurant Manager / Staff:** Adds, edits, toggles availability, filters, and deletes menu items in real time.
- **Evaluators / Reviewers:** Inspects live CRUD operations, REST API contracts (`/docs`), data validation, analytics, and frontend–backend integration.

---

## 3. MVP Feature Scope (In Scope — v1.0)

### A. Backend Core (FastAPI + Pydantic + Pandas/NumPy)
| Feature | Implementation | Endpoint / File |
| :--- | :--- | :--- |
| **Menu Listing & Category Filter** | Fetch all dishes or filter case-insensitively by category (`Starter`, `Main Course`, `Dessert`, `Beverage`) | `GET /menu`, `GET /menu?category=...` |
| **Single Dish Lookup** | Retrieve a specific dish by unique ID with `404` handling | `GET /menu/{item_id}` |
| **Create Dish** | Validate input via Pydantic (`name`, `category`, `price > 0`), reject duplicates (`400`), assign monotonic ID, persist to CSV | `POST /menu` (`201 Created`) |
| **Update Dish** | Edit dish details/price/availability while preventing name collisions with other dishes | `PUT /menu/{item_id}` |
| **Delete Dish** | Remove a dish by ID and persist changes without reusing deleted IDs | `DELETE /menu/{item_id}` |
| **Live Price Analytics** | Real-time `total_items`, `avg_price`, `min_price`, `max_price` computed via NumPy | `GET /menu/stats` |
| **Zero-Setup Persistence** | Auto-seeds 20 dishes into `Database/menu.csv` on first launch; thread-safe writes via `threading.Lock` | `Backend/menu_manager.py` |
| **Static Dish Images & CORS** | Serves local dish photos at `/images/<file>` and allows Vercel + local origins | `Backend/main.py` |
| **Automated Verification** | 12 automated tests (6 unit tests + 6 live Uvicorn E2E HTTP tests) | `Testing/test_backend.py` |

### B. Frontend Core (React + Vite)
- **Visual Menu Catalog:** Responsive grid of dish cards showing photo, name, category, price, and availability status.
- **Discovery Controls:** Instant search bar, category tabs, availability filter (`All` / `Available` / `Unavailable`), and sorting.
- **Live Stats Bar:** Displays total dishes, available count, average price, min price, and max price synced with `GET /menu/stats`.
- **Full CRUD UI:** Add/Edit dish modal with form validation, Delete confirmation modal, and Toast feedback notifications.
- **Resilience UX:** Online/offline API status handling and cold-start wake-up indicator for cloud hosting.

---

## 4. Explicitly Out of Scope for MVP (Post-MVP Roadmap)

To keep the MVP lean, focused, and easy to ship, the following features are intentionally deferred to **v2+**:

| Deferred Feature | Why Deferred from MVP | Target Phase |
| :--- | :--- | :--- |
| **Authentication & Roles (Admin vs. Customer)** | Adds JWT/session complexity not needed to validate core menu CRUD | Phase 2 |
| **Customer Cart, Ordering & Payments** | Separate domain from menu management | Phase 2 |
| **SQL / NoSQL Database (PostgreSQL / MongoDB)** | CSV + Pandas meets single-node MVP needs with zero DB setup; cloud ephemeral disks motivate DB migration at scale | Phase 2 |
| **Cloud Image Uploads (S3 / Cloudinary)** | Pre-bundled static images + URL input are sufficient for MVP | Phase 2 |
| **Multi-Branch / Multi-Restaurant Support** | Single-restaurant scope keeps schema flat and simple | Phase 3 |

---

## 5. MVP System Architecture

```mermaid
flowchart LR
    User["Manager / User"] --> FE["React + Vite Frontend\n(cravebite-nine.vercel.app)"]
    FE -->|"REST JSON + CORS"| API["FastAPI Server\n(Backend/main.py)"]
    API -->|"Validate Request/Response"| Models["Pydantic Schemas\n(Backend/models.py)"]
    API -->|"Thread-Safe CRUD + Stats"| Mgr["MenuManager\n(Pandas + NumPy)"]
    Mgr <-->|"Read / Persist"| DB[("Database/menu.csv")]
    API -->|"/images/*"| Img["Static Images\n(menu_images/)"]
```

---

## 6. End-to-End MVP Demo Flow (2-Minute Walkthrough)

1. **Load & Inspect:** Open `http://cravebite-nine.vercel.app/` → 20 seeded dishes and live price stats load from `GET /menu` and `GET /menu/stats`.
2. **Filter & Search:** Click a category tab (e.g., *Starter*) → triggers `GET /menu?category=Starter` and updates the grid.
3. **Create a Dish:** Click **Add Dish**, enter a new dish (e.g., *Veg Manchurian*, ₹230) → `POST /menu` validates via Pydantic, saves to `menu.csv`, returns `201`, and updates stats immediately. *(Bonus: try submitting negative price → `422`, or duplicate name → `400`.)*
4. **Update a Dish:** Edit the dish's price or mark it unavailable → `PUT /menu/{id}` updates the row and refreshes the card & stats.
5. **Delete a Dish:** Click delete and confirm → `DELETE /menu/{id}` removes the item, persists to CSV, and shows a confirmation toast.

---

## 7. MVP Success Criteria (Definition of Done)

- [x] All 5 CRUD endpoints + `/menu/stats` + `/` health check working and documented at `/docs`.
- [x] Invalid inputs rejected automatically (`422`), duplicates blocked (`400`), missing IDs handled (`404`).
- [x] Data persists across requests in `Database/menu.csv` with thread-safe writes.
- [x] Live React UI deployed on Vercel (`http://cravebite-nine.vercel.app/`) connected to the FastAPI backend.
- [x] All 12 unit and end-to-end tests in `Testing/test_backend.py` passing.
