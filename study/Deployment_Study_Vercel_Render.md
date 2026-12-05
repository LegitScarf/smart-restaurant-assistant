# Deep Deployment Study: Vercel (Frontend) + Render (Backend)

> **Target Architecture:** React + Vite SPA on **Vercel** (`https://<app>.vercel.app`) talking to FastAPI + Pandas + `menu_images/` on **Render** (`https://<api>.onrender.com`).  
> **Current Codebase Audited:** Branch `react` (`Backend/`, `Database/`, `Frontend/`, `menu_images/`, `env/requirements.txt`).  
> **Purpose:** Identify **every single code change**, configuration file, platform setting, and hidden gotcha required to deploy this monorepo cleanly online with zero guesswork.

---

## 1. Target Cloud Architecture

```mermaid
flowchart LR
    User["User Browser"] --> Vercel["Vercel (Global CDN)<br/>React + Vite Static Bundle<br/>https://cravebite.vercel.app"]
    Vercel -- "HTTPS fetch() + CORS<br/>(VITE_API_BASE_URL)" --> Render["Render Web Service<br/>Uvicorn + FastAPI (1 Worker)<br/>https://cravebite-api.onrender.com"]
    Render --> OOP["MenuManager (OOP)<br/>Pandas DataFrame + NumPy"]
    OOP <--> CSV["Database/menu.csv<br/>(Ephemeral on Free Tier)"]
    Render --> Static["StaticFiles (/images)<br/>menu_images/*.jpg"]
```

---

## 2. Complete Audit: What Must Change in the Codebase

Good news first: **none of your CRUD business logic changes.** However, **6 targeted code/config changes** are essential so the app doesn't break in production.

### Change 1 — Replace Hardcoded `localhost` API URL (`Frontend/src/api/menuApi.js`)
**Current Code (breaks online):**
```js
export const API_BASE_URL = "http://127.0.0.1:8000";
```
When deployed on Vercel, a visitor's browser would try to call `127.0.0.1:8000` on *their own laptop* and fail!

**Required Change:**
```js
export const API_BASE_URL = (
  import.meta.env.VITE_API_BASE_URL || "http://127.0.0.1:8000"
).replace(/\/+$/, "");
```
- **Why `.replace(/\/+$/, "")`?** Prevents accidental double slashes (`https://api.onrender.com//menu`) if someone pastes a trailing slash into Vercel's environment variable.
- **Bonus:** Because `HeroSection.jsx`, `Footer.jsx`, and `resolveImageUrl()` all import `API_BASE_URL` from `menuApi.js`, this 1-line change automatically updates API calls, image URLs, and Swagger Docs links everywhere!

---

### Change 2 — Increase Request Timeout for Render Cold Starts (`Frontend/src/api/menuApi.js` & `App.jsx`)
**Current Code (will false-fail on Render Free Tier!):**
```js
const timer = setTimeout(() => controller.abort(), 6000); // 6 seconds!
```
**Why this is a critical gotcha:**
Render's Free Web Service spins down after **15 minutes of inactivity**. The first visitor wakes it up, which takes **30–55 seconds**. A 6-second timeout will **always** abort the request and falsely display `"FastAPI Backend is Offline"`.

**Required Change:**
- Increase the timeout in `menuApi.js` to **`45000` ms (45 seconds)** (or `60000` ms).
- Update the initial loading message in `App.jsx` so if loading takes > 3 seconds, the UI shows a friendly note: *"Waking up cloud backend (first load on Render Free Tier takes ~30–45s)..."*.
- Update the offline error banner in `App.jsx` so it doesn't only tell online visitors to run `uvicorn` locally (only show the local command when `API_BASE_URL` contains `127.0.0.1` or `localhost`).

---

### Change 3 — Environment-Driven CORS (`Backend/main.py`)
**Current Code (blocks Vercel!):**
```python
allow_origins=[
    "http://localhost:5173",
    "http://127.0.0.1:5173",
]
```
When React runs at `https://your-app.vercel.app`, the browser will reject every API call with a CORS error unless Render permits that Vercel origin.

**Required Change:**
```python
raw_origins = os.getenv(
    "ALLOWED_ORIGINS",
    "http://localhost:5173,http://127.0.0.1:5173",
)
allowed_origins = [origin.strip() for origin in raw_origins.split(",") if origin.strip()]

app.add_middleware(
    CORSMiddleware,
    allow_origins=allowed_origins,
    allow_origin_regex=r"https://.*\.vercel\.app",  # Optional: supports Vercel Preview URLs
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)
```
- Then on Render, set environment variable: `ALLOWED_ORIGINS=https://your-app.vercel.app,http://localhost:5173`.

---

### Change 4 — Slim Down Backend Requirements (`Backend/requirements.txt`) & Pin Python Version
**Current Issue:**
`env/requirements.txt` currently includes `streamlit` (which pulls in `pyarrow`, `altair`, `pydeck`, `pillow`, `protobuf` — over **200 MB** of unused packages on Render!).

**Required Changes:**
1. Create a lean **`Backend/requirements.txt`** containing *only* backend packages:
   ```text
   fastapi
   uvicorn
   pandas
   numpy
   ```
   - Cuts Render build time from ~3 minutes down to **~20 seconds** and dramatically reduces RAM usage on Render's 512 MB Free Tier.
2. **Pin Python Version for Render (`PYTHON_VERSION=3.12.8`):**
   - Your local machine runs **Python 3.15.2**. Render's build images typically default to Python 3.11/3.12/3.13, and prebuilt binary wheels for `pandas`/`numpy` are guaranteed on **Python 3.12**. Pinning `PYTHON_VERSION=3.12.8` in Render's Environment Variables (or a root `.python-version` file) prevents slow source-compilation crashes (OOM).

---

### Change 5 — Configurable CSV Path for Future Persistence (`Backend/menu_manager.py`)
**Current Code:**
```python
DEFAULT_CSV_PATH = os.path.abspath(
    os.path.join(os.path.dirname(__file__), "..", "Database", "menu.csv")
)
```
**Recommended 1-Line Upgrade:**
```python
DEFAULT_CSV_PATH = os.getenv(
    "CSV_PATH",
    os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "Database", "menu.csv")),
)
```
- Locally and on Render Free Tier, it defaults to `Database/menu.csv`.
- If you ever attach a **Render Persistent Disk** (mounted at `/var/data`), you simply set `CSV_PATH=/var/data/menu.csv` in Render's dashboard with **zero code changes**!

---

### Change 6 — Add `.env.example`, `.gitignore` Rules & `Frontend/vercel.json`
1. **`.gitignore`**: Add `.env` and `.env.local` so secrets/local overrides are never committed.
2. **`Frontend/.env.example`** (committed to Git for team documentation):
   ```env
   VITE_API_BASE_URL=http://127.0.0.1:8000
   ```
3. **`Frontend/vercel.json`** (ensures clean SPA routing if you ever add React Router pages later):
   ```json
   {
     "rewrites": [{ "source": "/(.*)", "destination": "/index.html" }]
   }
   ```
4. **Optional `render.yaml`** (Infrastructure-as-Code Blueprint at repo root so Render auto-configures build & start commands in 1 click).

---

## 3. Exact Platform Configuration Settings

### A. Render (Backend Web Service)
| Setting | Exact Value | Why |
| :--- | :--- | :--- |
| **Repository & Branch** | Your GitHub repo → **`react`** (or `main` after merging `react` into `main`) | `main` currently holds Streamlit; `react` has the React + 20-item backend |
| **Root Directory** | *(leave blank / `.`)* | **Important:** Must be repo root so `Backend/main.py` can access `Database/menu.csv` and `menu_images/` |
| **Runtime** | `Python 3` | Standard Python Web Service |
| **Build Command** | `pip install -r Backend/requirements.txt` | Lean install (no Streamlit bloat) |
| **Start Command** | `uvicorn Backend.main:app --host 0.0.0.0 --port $PORT --workers 1` | `$PORT` is injected by Render; `--workers 1` keeps Pandas DataFrame & `threading.Lock()` consistent |
| **Health Check Path** | `/` | Uses your existing `GET /` endpoint |
| **Env Vars** | `PYTHON_VERSION=3.12.8`<br/>`ALLOWED_ORIGINS=https://<your-app>.vercel.app` | Prevents OOM builds & enables Vercel CORS |

### B. Vercel (Frontend Project)
| Setting | Exact Value | Why |
| :--- | :--- | :--- |
| **Repository & Branch** | Same GitHub repo → **`react`** (or `main` after merging) | Deploys the React app |
| **Root Directory** | `Frontend` | Points Vercel directly to `Frontend/package.json` |
| **Framework Preset** | `Vite` | Auto-detected |
| **Build Command** | `npm run build` | Outputs production bundle |
| **Output Directory** | `dist` | Vite's default build folder |
| **Env Vars** | `VITE_API_BASE_URL=https://<your-render-service>.onrender.com` | **Must be `https://`** with no trailing slash; baked into Vite bundle at build time |

> **Deployment Order Matters!**  
> 1. Deploy **Render (Backend)** first so you get your live `https://<service>.onrender.com` URL.  
> 2. Deploy **Vercel (Frontend)** with `VITE_API_BASE_URL` set to that Render URL, so you get `https://<app>.vercel.app`.  
> 3. Add `https://<app>.vercel.app` to `ALLOWED_ORIGINS` on Render (triggers a quick 15-second restart).

---

## 4. Deep Dive: Two Major Architectural Trade-offs in the Cloud

### 1. Ephemeral Filesystem on Render Free Tier (`Database/menu.csv`)
Render Free Web Services **do not persist local disk writes** across redeploys, restarts, or sleep/wake cycles.
- **What happens:** If you add Dish #21 on the live URL, it works immediately and persists while the container is awake. After 15 minutes of inactivity (or a redeploy), Render resets the container filesystem back to the 20 dishes committed in Git.
- **Options:**
  1. **Keep CSV as-is (Best for Free Portfolio / Capgemini Demo):** Zero cost, zero external DB setup, and every demo cleanly resets to your 20 curated dishes.
  2. **Render Persistent Disk (~$7/month):** Mount `/var/data` and set `CSV_PATH=/var/data/menu.csv`.
  3. **Free Cloud Database (Future Phase):** Swap Pandas inside `Backend/menu_manager.py` for **Supabase / Neon PostgreSQL** (free tier, permanent persistence) without touching `main.py` or React.

### 2. Where Should the 20 Dish Images (`menu_images/`) Be Served From?
| Strategy | How It Works | Pros | Cons |
| :--- | :--- | :--- | :--- |
| **Option A: Keep on Render (`StaticFiles` at `/images`)** *(Current setup)* | FastAPI serves `menu_images/*.jpg` from Render | Single source of truth in root `menu_images/`; zero file duplication | Images wait for Render cold start (~30s) on first visit |
| **Option B: Serve from Vercel CDN (`Frontend/public/images/`)** | Copy `menu_images/` into `Frontend/public/images/` and resolve relative `/images/...` from Vercel | Instant `< 30ms` global CDN image loading even while Render wakes up | Duplicate folder unless backend references stay synced |

*Recommendation:* Start with **Option A** (zero duplication, already works automatically via `resolveImageUrl()`), and only move to Option B if you want instant CDN caching later.

---

## 5. Downside Risks & Mitigations

| # | Risk | Severity | What Could Go Wrong | Mitigation Strategy |
| :--- | :--- | :---: | :--- | :--- |
| **1** | **Render Free Tier Cold-Start Timeout** | High | Render sleeps after 15 min; first request takes 30–55s, causing our current 6s `AbortController` to falsely show "Backend Offline". | Increase frontend timeout to `45000ms` and display a friendly *"Waking up server..."* state during slow initial loads. |
| **2** | **CORS Blocked on Production / Preview URLs** | High | Hardcoded `localhost:5173` blocks `https://<app>.vercel.app` and Vercel PR preview URLs. | Read `ALLOWED_ORIGINS` from env vars + add `allow_origin_regex=r"https://.*\.vercel\.app"`. |
| **3** | **Ephemeral CSV Resets on Render Free Tier** | Medium | Added/edited dishes reset to the 20 seeded dishes after Render sleeps or redeploys. | Accept for free demos (clean reset!) or support `CSV_PATH` env var for a Render Persistent Disk / future Postgres swap. |
| **4** | **Multi-Worker Split-Brain DataFrame** | Medium | Running Uvicorn with `--workers 2+` gives each worker its own separate Pandas DataFrame in RAM, causing inconsistent reads/writes. | Explicitly set `--workers 1` in Render's Start Command. |
| **5** | **Render OOM Crash During `pip install`** | Medium | Installing `env/requirements.txt` (with Streamlit/PyArrow) or compiling `pandas` on unsupported Python 3.15 exceeds Render's 512 MB build RAM. | Create lean `Backend/requirements.txt` (4 packages only) and pin `PYTHON_VERSION=3.12.8`. |
| **6** | **Wrong Git Branch Deployed (`main` vs `react`)** | Medium | Deploying `main` by accident deploys the old Streamlit app instead of React. | Either merge `react` → `main` first, or explicitly select branch `react` in both Vercel and Render. |
| **7** | **Mixed Content Errors (`HTTPS` → `HTTP`)** | Low–Med | Vercel serves over `https://`; setting `VITE_API_BASE_URL` to `http://` causes browsers to block requests. | Always use Render's `https://` URL in `VITE_API_BASE_URL`. |
| **8** | **Vite Env Vars Baked at Build Time** | Low | Changing `VITE_API_BASE_URL` in Vercel does not take effect until you trigger a **Redeploy**. | Always click **Redeploy** in Vercel after modifying any `VITE_*` environment variable. |

---

## 6. Quick Pre-Deployment Implementation Checklist

When you're ready to make the codebase deployment-ready, here is the exact set of small changes to apply:
1. Create `Backend/requirements.txt` (backend-only: `fastapi`, `uvicorn`, `pandas`, `numpy`).
2. Update `Backend/main.py` to read `ALLOWED_ORIGINS` from environment variables (plus `*.vercel.app` regex).
3. Update `Backend/menu_manager.py` to support optional `CSV_PATH` environment variable.
4. Update `Frontend/src/api/menuApi.js` to read `import.meta.env.VITE_API_BASE_URL` and increase timeout to `45000ms`.
5. Update `Frontend/src/App.jsx` with a friendly Render cold-start waking message & environment-aware offline banner.
6. Add `Frontend/.env.example`, `Frontend/vercel.json`, and update `.gitignore` (`.env`, `.env.local`).
7. Push your repo to GitHub (and merge `react` → `main` if desired), then connect **Render** (first) and **Vercel** (second).
