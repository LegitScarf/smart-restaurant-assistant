# Frontend & UI Implementation Action Plan (Swiggy-Inspired Streamlit UI)

> **Scope:** Interactive Streamlit frontend in `Frontend/` connected strictly via HTTP to the existing FastAPI backend (`http://127.0.0.1:8000`).  
> **Visual Benchmark:** Live inspection of [swiggy.com](https://www.swiggy.com) desktop homepage (`1440×900`).  
> **Design Goal:** Deliver Swiggy-grade visual polish (bold brand orange hero, crisp white cards, clean typography, smooth CRUD modals) while keeping the Python code modular and easy for Capgemini trainees to understand.

---

## 1. Swiggy Homepage Design System (Reference Context)

Based on inspecting `https://www.swiggy.com`, the key visual elements that give Swiggy its recognizable, high-trust look are:

| Design Dimension | Swiggy's Implementation | How We Translate It to Our Restaurant UI |
| :--- | :--- | :--- |
| **Primary Brand Color** | Vibrant orange `#ff5200` hero backdrop, circular arrow CTAs, pin icon, and offer highlights | Full-bleed `#ff5200` hero header, primary action buttons, active category indicators, and `.streamlit/config.toml` `primaryColor` |
| **Surfaces & Contrast** | Pure white `#ffffff` body & cards, cool gray `#f4f4f5`/`#eef0f5` footer & tiles, near-black `#02060c` headings, muted slate `#686b78` metadata | White elevated dish cards with `#e6e6e6` hairline borders, `#02060c` bold titles, `#686b78` subtitles, and `#eef0f5` footer |
| **Status & Offer Accents** | Green `#1ba672` star/offer badges, soft mint `#c8f9e5` strips, warm peach gradient pills (`UPTO 60% OFF`) | Green `#1ba672` `Available` badges, red `#e23744` `Out of Stock` badges, mint API/price highlight strips, peach category/endpoint pills |
| **Top Navigation Bar** | Transparent nav on orange hero: white logo left, crisp links + outlined CTA + solid black pill button right | Transparent nav inside hero: white restaurant mark + brand name left, live `API Online ●` pill + `Swagger Docs ↗` + solid black `+ Add Dish` CTA right |
| **Hero Section** | Centered bold white display headline, dual rounded white search/location inputs (`16px` radius), and 3 equal white service cards | Centered bold white headline, rounded white search + category filter bar, and 3 equal white **KPI / Quick-Action Trio Cards** (Catalog, Price Stats, CRUD Studio) |
| **Dish / Restaurant Cards** | Rounded white cards (`16–18px`), top visual header with dark bottom scrim + overlaid white title & green badge, 2-column metadata grid below | 3-column grid of unified cards: category-themed visual header with dark scrim + dish name & availability badge, 2-column price/category metadata, and native Edit/Delete controls |
| **Typography** | Geometric sans (`Gilroy`) with strong ExtraBold vs Regular weight contrast | `Plus Jakarta Sans` (free geometric twin to Gilroy) with clean system fallbacks (`Segoe UI`, `Arial`, `sans-serif`) |
| **Dark Feature Strip & Footer** | Full-width dark charcoal app banner + light cool-gray multi-column footer | Dark charcoal **Live API Inspector** strip (shows the last `GET`/`POST`/`PUT`/`DELETE` call & JSON response for trainer demos) + light gray footer |

---

## 2. Clean Frontend Folder Architecture

To maintain separation of concerns and prevent `app.py` from turning into a messy wall of CSS, split `Frontend/` into **3 focused files** plus a Streamlit theme config:

```text
Restaurant/
├── .streamlit/
│   └── config.toml          # Locks Light Mode + Swiggy Orange (#ff5200) theme
├── Frontend/
│   ├── app.py               # Main Streamlit UI layout, modals, and user interactions
│   ├── api_client.py        # All HTTP calls (`requests`) to FastAPI + last-call tracker
│   └── styles.py            # Swiggy-inspired CSS + HTML-escaped visual card/hero templates
└── env/
    └── requirements.txt     # Add `streamlit` and `requests`
```

> **Why this structure matters for students:**  
> - Want to see how Streamlit talks to FastAPI? Open **`api_client.py`** (under 80 lines).  
> - Want to see how Swiggy's styling is achieved? Open **`styles.py`**.  
> - Want to see how UI components wire together? Open **`app.py`**.

---

## 3. Step-by-Step Implementation Action Plan

### Phase 1: Dependencies & Theme Lock
- [ ] **1.1 Update `env/requirements.txt`** to include `streamlit` and `requests`, and install them locally.
- [ ] **1.2 Create `.streamlit/config.toml`**:
  - Force Light Mode (`base = "light"`), `primaryColor = "#ff5200"`, `backgroundColor = "#ffffff"`, `secondaryBackgroundColor = "#f4f4f5"`, `textColor = "#02060c"`.
  - Prevents browser dark-mode settings from clashing with white Swiggy cards.

### Phase 2: API Client Layer (`Frontend/api_client.py`)
- [ ] **2.1 Build `MenuAPIClient`** pointing to `http://127.0.0.1:8000`:
  - `check_health()` → `GET /`
  - `get_menu(category=None)` → `GET /menu` or `GET /menu?category=...`
  - `get_stats()` → `GET /menu/stats`
  - `create_item(payload)` → `POST /menu`
  - `update_item(item_id, payload)` → `PUT /menu/{item_id}`
  - `delete_item(item_id)` → `DELETE /menu/{item_id}`
- [ ] **2.2 Standardize Error Handling & Timeouts**:
  - Use `timeout=5` on every `requests` call.
  - Catch `requests.exceptions.ConnectionError` and `Timeout` cleanly so the UI never shows raw Python tracebacks.
- [ ] **2.3 Track Last API Call in `st.session_state`**:
  - Record `method`, `url`, `status_code`, `request_payload`, and `response_json` after every request to power the **Live API Inspector** strip.

### Phase 3: Swiggy Design System & Templates (`Frontend/styles.py`)
- [ ] **3.1 Global CSS Injection (`inject_custom_css()`)**:
  - Import `Plus Jakarta Sans` with system fallbacks.
  - Remove default Streamlit top padding / hamburger clutter so the `#ff5200` hero sits edge-to-edge cleanly.
  - Style Streamlit's native `st.container(border=True)`, buttons (solid `#ff5200` primary, solid `#02060c` dark CTA, crisp `#e6e6e6` outline buttons), inputs (`border-radius: 14px`), and hover transitions.
- [ ] **3.2 Safe HTML Component Helpers** (all dynamic values escaped via `html.escape()`):
  - `render_hero_banner(api_online)` — Top nav bar + centered white display headline.
  - `render_trio_cards(stats)` — 3 Swiggy-style white hero cards showing live menu count, price insights (`₹avg`, `₹min–₹max`), and quick studio summary.
  - `render_dish_card_visual(item)` — Category-themed visual banner (using self-contained CSS gradients + crisp inline SVG food icons — zero broken external image links!) with dark bottom scrim, overlaid white dish name, green/red availability badge, and 2-column price/category metadata.
  - `render_footer()` — Light cool-gray (`#eef0f5`) footer with brand mark and local server links.

### Phase 4: Interactive UI & CRUD Modals (`Frontend/app.py`)
- [ ] **4.1 Full-Width Layout & Live Health Check**:
  - `st.set_page_config(page_title="Swiggy-Style Restaurant Menu", layout="wide")`.
  - If FastAPI is offline, render a clean Swiggy-styled warning card displaying the exact command (`python -m uvicorn Backend.main:app --reload`) and a **Retry Connection** button.
- [ ] **4.2 Hero Search & Category Filter Row**:
  - Rounded search input (filters displayed dishes by name live) + category pill buttons (`All`, `Starter`, `Main Course`, `Dessert`, `Beverage`) calling `GET /menu?category=...`.
  - Top-right **+ Add New Dish** button (solid black `#02060c` CTA matching Swiggy's Sign-in button contrast).
- [ ] **4.3 3-Column Swiggy Dish Card Grid**:
  - Render dishes in rows of 3 columns using `st.container(border=True)` for each card.
  - Inside each card: visual header + metadata via `styles.py`, followed by a clean 2-button action row: **Edit** (opens pre-filled Update modal) and **Delete** (opens Delete confirmation modal).
  - Empty-state card if no dishes match the filter/search, with a quick **Add Dish** CTA.
- [ ] **4.4 Modern `@st.dialog` Modals for CRUD**:
  - **Add Dish Modal (`POST /menu`)**: `st.form` with Name, Category selector (plus custom category option), Price (`₹`), Available toggle. Validates input, shows backend `400`/`422` errors cleanly inline, and triggers `st.toast()` + `st.rerun()` on `201`.
  - **Edit Dish Modal (`PUT /menu/{id}`)**: Pre-populated with the selected dish's current data; submits `PUT` and refreshes immediately.
  - **Delete Dish Modal (`DELETE /menu/{id}`)**: Shows dish name & ID for confirmation before deleting.
- [ ] **4.5 Dark-Charcoal "Live API Inspector" Strip**:
  - Collapsible developer strip at the bottom (styled like Swiggy's dark App Download banner) displaying the last HTTP Method, URL, Status Code badge (`200`/`201`/`400`/`404`), and formatted JSON response (`st.json`).

### Phase 5: End-to-End Verification & Visual Polish Check
- [ ] **5.1 Launch Both Local Servers**:
  - Backend: `python -m uvicorn Backend.main:app --reload` (`localhost:8000`)
  - Frontend: `python -m streamlit run Frontend/app.py` (`localhost:8501`)
- [ ] **5.2 Visual & Functional Checklist**:
  - Verify desktop layout (`1440×900`) — no overlapping text, no clipped cards, crisp color contrast.
  - Test full CRUD loop from UI: View → Filter by Category → Search → Add Dish → Edit Dish → Delete Dish → Verify `Database/menu.csv` and Swagger `/docs` stay in sync.
  - Test negative cases: duplicate dish name (`400`), backend stopped (`ConnectionError` banner), empty menu state.

---

## 4. Downside Risks & Mitigations

Building a consumer-grade, Swiggy-inspired UI on top of Streamlit introduces specific technical risks. Each risk and its concrete mitigation is mapped below:

| # | Risk | Severity | What Could Go Wrong | Mitigation Strategy |
| :--- | :--- | :---: | :--- | :--- |
| **1** | **Streamlit CSS Selector Fragility** | Medium | Streamlit's auto-generated class names (`st-emotion-cache-*`) change across versions, which can suddenly break custom layouts. | Never target hashed `st-emotion-cache-*` classes. Style only stable `[data-testid="..."]` attributes, our own custom HTML classes (`.swiggy-hero`, `.dish-card`), and `.streamlit/config.toml`. |
| **2** | **HTML/XSS Injection via `unsafe_allow_html=True`** | High | A user entering `<script>` or stray `<`/`>` characters in a dish name could break the card HTML or execute unintended markup. | Wrap **every** dynamic field (`name`, `category`, error messages) with Python's built-in `html.escape()` inside `styles.py` before rendering. |
| **3** | **External Image & Font Blocking (Corporate Network / Offline Demo)** | Medium | Hotlinking Swiggy/Unsplash images or relying solely on Google Fonts fails behind corporate firewalls or offline classrooms, causing broken image icons. | Use **100% self-contained CSS gradients + inline SVG food icons** for dish cards and branding (zero external image URLs), and pair `Plus Jakarta Sans` with crisp local system fallbacks. |
| **4** | **Native Buttons Cannot Live Inside Raw HTML Strings** | Medium | Placing `<button>` tags inside `st.markdown(..., unsafe_allow_html=True)` cannot trigger Python/FastAPI calls directly. | Use `st.container(border=True)` styled as a seamless card: render the top visual header & metadata with `st.markdown`, and place native `st.button("Edit")` / `st.button("Delete")` inside the same container right below. |
| **5** | **Full-Page Rerun Flicker & Duplicate `POST` Requests** | Low–Med | Streamlit reruns the entire script on every interaction; clicking fast without `st.form` can fire duplicate `POST` calls or feel sluggish. | Wrap Add/Edit inputs inside `st.form` within `@st.dialog`, rely on the backend's duplicate-name guard, and use `st.toast()` + clean `st.rerun()` after mutations. |
| **6** | **Backend Not Running (`ConnectionError`)** | Medium | If a student opens Streamlit before starting Uvicorn, unhandled `requests` exceptions will crash the entire page with an ugly traceback. | Centralize all HTTP calls in `api_client.py` with `timeout=5` and `try/except`, rendering a friendly Swiggy-styled "Backend Offline" card with the exact startup command. |
| **7** | **Dark Mode / Theme Clash** | Low–Med | If Streamlit defaults to the user's OS Dark Mode, dark text (`#02060c`) or white cards lose contrast and look broken. | Explicitly enforce `base = "light"` and all Swiggy color tokens in `.streamlit/config.toml`. |
| **8** | **Overly Complex `app.py` Hurting Educational Value** | Medium | Mixing 300 lines of CSS/HTML with API logic makes it hard for trainees to explain the code to their trainer. | Keep strict 3-file separation: `api_client.py` (pure HTTP CRUD), `styles.py` (visual theme), `app.py` (clean UI flow). |

---

## 5. Ready-to-Execute Checklist Summary

1. Update `env/requirements.txt` (`streamlit`, `requests`) and create `.streamlit/config.toml`.
2. Build `Frontend/api_client.py` (clean `requests` client + error handling + Live API Inspector state).
3. Build `Frontend/styles.py` (Swiggy design tokens, safe `html.escape()` templates, self-contained SVG dish headers).
4. Build `Frontend/app.py` (hero banner, KPI trio cards, search & category filters, 3-column dish card grid, `@st.dialog` CRUD modals, Live API Inspector strip, and footer).
5. Run both servers locally and verify the UI visually and functionally end-to-end.
