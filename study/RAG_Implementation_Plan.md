# Final Implementation Plan: LangChain + ChromaDB RAG Chatbot (Local `advanced` Branch)

> **Target Git Branch:** `advanced` (branched locally from `main`)  
> **GitHub Policy:** **100% local commits only — NO `git push`** until explicitly instructed.  
> **Core Stack:** `langchain-openai` (`ChatOpenAI` with Capgemini `GENAI_*` env vars) + `langchain-huggingface` (`sentence-transformers/all-MiniLM-L6-v2`) + `langchain-chroma` (`ChromaDB`) + FastAPI + React.

---

## 1. Finalized Architecture

```mermaid
flowchart LR
    Customer["Customer (React UI)<br/>Floating ChatWidget"] -- "POST /chat<br/>{message, history}" --> FastAPI["Backend/main.py<br/>1 New Endpoint"]
    FastAPI --> Bot["Backend/rag_chatbot.py<br/>MenuRAGChatbot (OOP)"]
    Bot -- "1. Reframe follow-up<br/>(only if history exists)" --> LLM["ChatOpenAI<br/>(GENAI_BASE_URL / GENAI_MODEL)"]
    Bot -- "2. Embed & Search (k=6)<br/>filter: available=True" --> Chroma["ChromaDB<br/>Database/chroma_db/<br/>(all-MiniLM-L6-v2)"]
    Bot -- "3. Grounded Prompt + Top-6 Dishes" --> LLM
    LLM -- "Answer + Matched Dishes" --> FastAPI --> Customer
    MM["MenuManager<br/>Database/menu.csv<br/>(20 Enriched Dishes)"] -. "sync_menu() on startup & menu edits" .-> Chroma
```

### LLM Connection Pattern (Matching Your `test.py`)
```python
from dotenv import load_dotenv
from langchain_openai import ChatOpenAI

load_dotenv()

llm = ChatOpenAI(
    api_key=os.getenv("GENAI_API_KEY"),
    base_url=os.getenv("GENAI_BASE_URL"),
    model=os.getenv("GENAI_MODEL"),
    temperature=0.3,
)
```
*(Never print or log `GENAI_API_KEY` in application code.)*

---

## 2. Step-by-Step Implementation Plan

### Phase 1: Local Branch Setup & Environment Verification
- [ ] **1.1 Create & switch to branch `advanced`:** `git checkout -b advanced` (from `main`).
- [ ] **1.2 Update `.gitignore`:** Add `Database/chroma_db/` so local vector database binaries are never tracked in Git.
- [ ] **1.3 Install & Smoke-Test RAG Dependencies Locally:**
  - Packages: `langchain-core`, `langchain-openai`, `langchain-huggingface`, `langchain-chroma`, `chromadb`, `sentence-transformers`, `python-dotenv`.
  - Run a quick 1-line check to verify:
    1. `sentence-transformers/all-MiniLM-L6-v2` downloads/loads cleanly behind the office firewall.
    2. `ChatOpenAI` connects using your `.env` (`GENAI_API_KEY`, `GENAI_BASE_URL`, `GENAI_MODEL`).

---

### Phase 2: Enrich Menu Data with Dish Metadata (20 Items)
- [ ] **2.1 Update `Backend/models.py`:**
  - Add 4 optional fields (default `""`) to `MenuItemCreate` so all existing API calls remain 100% backward-compatible:
    - `description: Optional[str] = ""`
    - `spice_level: Optional[str] = ""` (`None`, `Mild`, `Medium`, `Spicy`)
    - `flavor_tags: Optional[str] = ""` (comma-separated tags, e.g., `"smoky, tangy, spicy, grilled"`)
    - `ingredients: Optional[str] = ""` (comma-separated key ingredients)
  - Add `ChatMessage`, `ChatRequest`, and `ChatResponse` Pydantic schemas.
- [ ] **2.2 Update `Backend/menu_manager.py` & `Database/menu.csv`:**
  - Populate rich `description`, `spice_level`, `flavor_tags`, and `ingredients` for all **20 dishes** in `SEED_MENU_ITEMS` and regenerate `Database/menu.csv`.
  - Auto-fill missing columns with `""` when loading older CSVs.
- [ ] **2.3 Regression Check:** Run `python -u Testing\test_backend.py` — confirm all **13 existing tests** stay green.

---

### Phase 3: Build `Backend/rag_chatbot.py` (Simple OOP `MenuRAGChatbot`)
Keep the entire RAG engine in **one readable ~100-line Python file**:
- [ ] **3.1 `build_dish_document(item)`:** Converts each dish dict into 1 LangChain `Document`:
  - `page_content`: Rich natural-language summary (`Dish Name`, `Category`, `Price`, `Spice Level`, `Description`, `Flavor Tags`, `Ingredients`).
  - `metadata`: Flat primitive dict (`item_id`, `name`, `category`, `price`, `spice_level`, `available`).
- [ ] **3.2 `sync_menu()`:**
  - Clears stale IDs (if a dish was deleted) and upserts all current menu dishes into `Chroma(persist_directory="Database/chroma_db")` using deterministic IDs (`dish_{id}`).
- [ ] **3.3 `_reframe_query(message, history)`:**
  - If `history` is empty → returns `message` directly (zero extra LLM call!).
  - If `history` has prior turns → uses 1 short `ChatOpenAI` prompt to turn follow-ups like *"Which of those is under ₹200?"* into a standalone search query.
- [ ] **3.4 `ask(message, history)`:**
  - Searches ChromaDB with `similarity_search(query, k=6, filter={"available": True})` so **Sold Out** dishes are never recommended.
  - Builds a strictly grounded prompt containing only those retrieved dishes.
  - Invokes `ChatOpenAI` and returns:
    ```json
    {
      "answer": "For something spicy, I recommend Paneer Tikka (₹249, Medium spicy)...",
      "matched_dishes": [ { "id": 5, "name": "Paneer Tikka", "price": 249.0, "spice_level": "Medium" } ]
    }
    ```

---

### Phase 4: Wire `POST /chat` in `Backend/main.py`
- [ ] **4.1 Safe Initialization:** Instantiate `rag_bot = MenuRAGChatbot(menu_manager=manager)` inside a guarded block so `/menu` and `/orders` keep working even if `.env` credentials are missing.
- [ ] **4.2 Register `POST /chat`:** Accepts `{ "message": "...", "history": [...] }` and returns `ChatResponse` (`200 OK`, or clean `503` if LLM/ChromaDB isn't configured).
- [ ] **4.3 Keep Vector Store Fresh:** Trigger `rag_bot.sync_menu()` whenever Admin creates, updates, or deletes a menu item so availability and price changes reflect immediately in chat answers.

---

### Phase 5: Add Customer Chat Widget (`Frontend/`)
- [ ] **5.1 Update `Frontend/src/api/menuApi.js`:** Add `askMenuAssistant(message, history)` calling `POST /chat`.
- [ ] **5.2 Create `Frontend/src/components/ChatWidget.jsx`:**
  - Floating bottom-right CraveBite brand-colored chat button (`"Ask Chef AI"`) visible in **Customer View**.
  - Opens a clean, compact chat popup with:
    - 4 one-click starter chips (*"Something spicy?"*, *"Under ₹150?"*, *"Sweet desserts?"*, *"Mild & comforting?"*).
    - Smooth chat message bubbles + typing indicator.
    - **Clickable dish recommendation pills** below assistant replies showing dish name + `₹` price + a **`+ Add`** button that adds the recommended dish straight into the customer's cart!
- [ ] **5.3 Wire into `Frontend/src/App.jsx` & `Frontend/src/index.css`** (matching the live 6-color theme switcher!).

---

### Phase 6: Local Testing & Verification (No GitHub Push)
- [ ] **6.1 Backend Tests:** Add RAG document-building & `/chat` endpoint tests to `Testing/test_backend.py` and confirm all tests pass.
- [ ] **6.2 Frontend Build:** Run `npm run build` in `Frontend/` to confirm zero errors.
- [ ] **6.3 Live Local Demo Verification (`http://localhost:5173`):**
  - Test Query 1: *"I want to have something spicy. What dishes do you have?"*
  - Test Query 2 (Follow-up reframing): *"Which of those is under ₹250?"*
  - Test Query 3 (Availability sync): Mark `Paneer Tikka` as `Sold Out` in Admin → ask for spicy starters again → confirm `Paneer Tikka` is excluded!
  - Test Query 4 (Add from chat): Click `+ Add` on a recommended dish inside the chat widget → confirm it appears in the customer's cart.
- [ ] **6.4 Commit locally on `advanced`** — **do NOT run `git push`**.

---

## 3. Downside Risks & Mitigations

| # | Risk | Severity | What Could Go Wrong | Mitigation Strategy |
| :--- | :--- | :---: | :--- | :--- |
| **1** | **Python 3.15 Wheel Compatibility (`chromadb` / `torch`)** | **High** | Your local Python is `3.15.2`. Heavy C++/Rust packages (`torch`, `sentence-transformers`, `chromadb`, `onnxruntime`) may not yet publish prebuilt wheels for Python 3.15, causing `pip install` to fail. | Test `pip install` first in Phase 1. If Python 3.15 lacks wheels for `torch`/`chromadb`, either use a local **Python 3.12 virtual environment** (`.venv`) or fall back to ChromaDB's lightweight default/OpenAI-compatible embeddings without PyTorch. |
| **2** | **Corporate Firewall / SSL Blocking `huggingface.co`** | **High** | On an office network, downloading `all-MiniLM-L6-v2` from `huggingface.co` can hit SSL inspection errors (`SSLCertVerificationError`) or proxy blocks. | Smoke-test model download in Phase 1. If blocked, configure corporate CA cert (`REQUESTS_CA_BUNDLE`) or switch embeddings cleanly to your Capgemini OpenAI-compatible `GENAI_BASE_URL` embeddings endpoint (1-line swap in `rag_chatbot.py`). |
| **3** | **LLM Hallucination (Inventing Dishes or Wrong Prices)** | High | The LLM might recommend a dish not on CraveBite's menu or misquote a price. | Use a strict grounding system prompt (*"Recommend ONLY from the retrieved dishes below; quote exact names and ₹ prices; never invent items"*) and return `matched_dishes` directly from ChromaDB metadata. |
| **4** | **Leaking `GENAI_API_KEY` into Git or Logs** | High | Accidentally printing `api` (as in `test.py`) or committing `.env` exposes corporate credentials. | Never print/log `GENAI_API_KEY`; keep `.env` in `.gitignore`; verify `git status` before every local commit. |
| **5** | **Stale ChromaDB Recommendations After Admin Edits** | Medium | Admin marks a dish `Sold Out` or changes its price, but ChromaDB still serves old vectors. | Automatically call `rag_bot.sync_menu()` after Admin `POST`/`PUT`/`DELETE` on `/menu` (takes `< 1s` for 20 dishes) and filter `available == True` at query time. |
| **6** | **Slow First Startup While Loading Embedding Model** | Low–Med | Loading `sentence-transformers` on CPU adds ~3–5 seconds to Uvicorn startup. | Initialize the embedding model once at startup (singleton in `MenuRAGChatbot`) and reuse it across all `/chat` requests so every chat query stays fast. |
| **7** | **Chat Widget Overlapping Floating Cart Bar** | Low | On Customer view, both the floating bottom Cart Bar and bottom-right Chat Bubble compete for bottom-right space. | Position the Chat Bubble cleanly above the Cart Bar (or shift `bottom: 5.5rem` when `cartCount > 0`) so they never overlap! |
