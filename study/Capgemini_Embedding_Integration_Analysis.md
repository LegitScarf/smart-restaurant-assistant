# Analysis: Integrating Capgemini's Custom Embedding Model (`embedding_connection.py`) into CraveBite RAG

> **Objective:** Replace our current fallback embedding logic in the CraveBite RAG pipeline with the coordinator's `CGGenerativeEngineEmbeddings` class (`amazon.titan-embed-text-v2:0`) so the chatbot uses Capgemini's official portfolio embedding model cleanly, reliably, and with minimal code changes.

---

## 1. Why Our Current RAG Pipeline Needs This Change

In [Backend/rag_chatbot.py](../Backend/rag_chatbot.py), `_build_embeddings()` currently attempts a 3-step fallback:

1. **`HuggingFaceEmbeddings` (`all-MiniLM-L6-v2`, local cache only):** Skipped on Capgemini laptops unless the model was previously downloaded, because `huggingface.co` model downloads are blocked by the corporate firewall/proxy.
2. **`OpenAIEmbeddings` (`langchain-openai`):** Even if configured, **`OpenAIEmbeddings` fails on Capgemini laptops** (as noted in your coordinator's file). Under the hood, `OpenAIEmbeddings` uses `tiktoken` (which tries to download tokenizer files from external URLs) and sends token-ID arrays instead of raw text strings—which non-OpenAI models on Capgemini's gateway (such as AWS Bedrock's `amazon.titan-embed-text-v2:0`) reject.
3. **`LocalTfidfEmbeddings` (`scikit-learn` TF-IDF):** Because steps 1 and 2 fail or are unset, the app currently falls back to offline keyword-based TF-IDF vectors (verified in `Database/chroma_db/chroma.sqlite3`, which currently holds collection `cravebite_menu_tfidf` with `1026`-dim TF-IDF vectors). While TF-IDF keeps the app running offline, it only matches **exact words** rather than true semantic meaning (e.g., *"fiery starter"* may miss *"Spicy Paneer Tikka"*).

### Why the Coordinator's `embedding_connection.py` Solves This Cleanly
- It calls Capgemini's `{BASE_URL}/embeddings` REST endpoint directly via `requests.post()` with raw JSON (`{"input": text, "model": "amazon.titan-embed-text-v2:0"}`).
- It exposes the exact two methods LangChain and `Chroma` require:
  - `embed_documents(texts) -> list[list[float]]`
  - `embed_query(text) -> list[float]`
- It eliminates heavy dependencies (`sentence-transformers`, `torch`, `langchain-huggingface`, and `scikit-learn`).

---

## 2. Impact Scope: What Changes vs. What Stays Untouched

The change is **strictly isolated to the RAG embedding layer**. No API contracts, data schemas, or UI components change:

| Component / File | Action Required | Why |
| :--- | :---: | :--- |
| **`Backend/embedding_connection.py`** | **Add File** *(+2 tiny safety tweaks)* | Adds the coordinator's `CGGenerativeEngineEmbeddings` class inside `Backend/`. |
| **`Backend/rag_chatbot.py`** | **Simplify (~35 lines removed)** | Swap the 3-tier fallback & TF-IDF class for `CGGenerativeEngineEmbeddings` and use a fresh Chroma collection name. |
| **`.env`** | **Add 1–3 variables** | Align `.env` variable names (`MY_EMBED_MODEL`, and either `MY_*` or `GENAI_*` credentials). |
| **`Backend/requirements.txt`** | **Update list** | Ensure `requests`, `python-dotenv`, `chromadb`, `langchain-core`, `langchain-chroma`, `langchain-openai` are listed. |
| **`Backend/main.py`, `models.py`, `menu_manager.py`, `order_manager.py`** | **No Changes** | `POST /chat` and `sync_menu()` already call `MenuRAGChatbot` through clean OOP methods. |
| **`Database/menu.csv`** | **No Changes** | All 20 dishes already have enriched `description`, `spice_level`, `flavor_tags`, and `ingredients`. |
| **`Frontend/` (`ChatWidget.jsx`, `menuApi.js`)** | **No Changes** | Frontend only calls `POST /chat` and already has a 45-second request timeout. |

---

## 3. Exact Technical Changes Required (Step-by-Step)

### Change 1: Align `.env` Variable Names (Crucial Mismatch Catch!)
Right now, our project's `.env` and `rag_chatbot.py` use `GENAI_*` names, whereas the coordinator's `embedding_connection.py` looks for `MY_*` names:

| Purpose | Current `.env` (`rag_chatbot.py`) | Coordinator's `embedding_connection.py` |
| :--- | :--- | :--- |
| **API Key** | `GENAI_API_KEY` | `MY_API_KEY` |
| **Base URL** | `GENAI_BASE_URL` | `MY_BASE_URL` |
| **LLM Model** | `GENAI_MODEL` | *(used in `llm_connection.py`)* |
| **Embedding Model** | *(not set in `.env`)* | `MY_EMBED_MODEL` *(defaults to `amazon.titan-embed-text-v2:0`)* |

**Simplest Fix (Do Both for Zero Friction):**
1. Add `MY_EMBED_MODEL=amazon.titan-embed-text-v2:0` to `.env` (and optionally `MY_API_KEY` / `MY_BASE_URL` if you want `embedding_connection.py` to stay 100% verbatim).
2. Or, in `embedding_connection.py`, allow fallback to your existing `GENAI_*` variables so you don't have to duplicate keys in `.env`:
   ```python
   self.api_key = api_key or os.getenv("MY_API_KEY") or os.getenv("GENAI_API_KEY")
   self.base_url = (base_url or os.getenv("MY_BASE_URL") or os.getenv("GENAI_BASE_URL", "")).rstrip("/")
   self.model = model or os.getenv("MY_EMBED_MODEL", "amazon.titan-embed-text-v2:0")
   ```

---

### Change 2: Add `Backend/embedding_connection.py` with Safe Import Guard
Place the coordinator's file at `Backend/embedding_connection.py` with **two small safety improvements**:

1. **Inherit from LangChain's `Embeddings` base class (optional 1-word addition):**
   - `class CGGenerativeEngineEmbeddings(Embeddings):` ensures strict type compatibility with every version of `langchain_chroma.Chroma(embedding_function=...)` without changing any method logic.
2. **Initialize `embeddings = None` before the bottom `try` block:**
   - In the coordinator's original file:
     ```python
     try:
         embeddings = CGGenerativeEngineEmbeddings()
     except Exception as error:
         print("Embedding setup problem:", error)
     ```
     If `.env` is temporarily missing (e.g., when running `Testing/test_backend.py` for `/menu` and `/orders`), `embeddings` is never defined, which causes `ImportError: cannot import name 'embeddings'` if imported directly.
   - Setting `embeddings = None` right above `try:` (or instantiating `CGGenerativeEngineEmbeddings()` lazily inside `MenuRAGChatbot._initialize()`) ensures **FastAPI's `/menu` and `/orders` endpoints and unit tests never crash on startup** even if API keys aren't set.

---

### Change 3: Simplify `Backend/rag_chatbot.py` (3 Focused Edits)

#### A. Import `CGGenerativeEngineEmbeddings` Safely (Works from Root or `Backend/`)
Match the dual-import style already used in `Backend/main.py` and `Backend/rag_chatbot.py`:
```python
try:
    from Backend.embedding_connection import CGGenerativeEngineEmbeddings
except ImportError:
    from embedding_connection import CGGenerativeEngineEmbeddings
```

#### B. Replace `_build_embeddings()` and Remove Unused TF-IDF / HuggingFace Code
- Delete `LocalTfidfEmbeddings`, `TfidfVectorizer`, `EMBEDDING_MODEL_NAME`, `HuggingFaceEmbeddings`, and `OpenAIEmbeddings` from `Backend/rag_chatbot.py`.
- Instantiate Capgemini embeddings directly inside `_initialize()`:
  ```python
  self.embeddings = CGGenerativeEngineEmbeddings(
      api_key=api_key,
      base_url=base_url,
  )
  ```
- Also remove the TF-IDF special-case block (`if isinstance(self.embeddings, LocalTfidfEmbeddings): ...`) inside `sync_menu()`, keeping only the standard Chroma upsert logic.

#### C. Use a Fresh ChromaDB Collection Name to Avoid Vector Dimension Clash
- **Why this matters:** `Database/chroma_db/` already exists on disk from previous runs. Different embedding models output different vector lengths (`LocalTfidfEmbeddings` ~180 dims, `all-MiniLM-L6-v2` = 384 dims, `amazon.titan-embed-text-v2:0` = **1024 dims**). If Chroma tries to insert 1024-dim Titan vectors into an existing collection built with a different dimension, Chroma throws an **`InvalidDimensionException`**.
- **Simple Fix:** Set a dedicated collection name in `Backend/rag_chatbot.py`:
  ```python
  self.vectorstore = Chroma(
      collection_name="cravebite_menu_titan",
      embedding_function=self.embeddings,
      persist_directory=self.persist_directory,
  )
  ```
  *(You can also delete the local `Database/chroma_db/` folder once so old TF-IDF data isn't sitting on disk; it gets recreated automatically on startup.)*

---

### Change 4: Latency & Re-Sync Behavior Check (Keeping `sync_menu()` Smart & Simple)

Notice one practical detail in the coordinator's `embed_documents()` method:
```python
def embed_documents(self, texts):
    """Embed many texts (one request per text - easy to follow)."""
    vectors = []
    for text in texts:
        vectors.append(self._create_embedding(text))
    return vectors
```
Because it sends **1 HTTP request per dish**:
- **First startup (20 dishes):** Sends 20 sequential `POST /embeddings` requests (~3–6 seconds total). Since `Backend/main.py` already lazy-initializes the bot on the first `/chat` request and `Frontend/src/api/menuApi.js` has a **45-second timeout**, this works fine without timing out.
- **Every user chat message:** Calls `embed_query(text)` -> **only 1 HTTP request** (~0.2–0.4 seconds). Very fast!
- **One simple improvement in `sync_menu()` (5 lines):**
  Currently, `sync_menu()` re-embeds **all 20 dishes** every time the server restarts or whenever the Admin edits **1 dish** (`POST / PUT / DELETE /menu`). With TF-IDF that was instant in memory, but over HTTP that means 20 network calls every time an Admin toggles 1 item's availability!
  - **Simple check before calling `add_documents`:** Compare each dish's new `page_content` (and metadata) against what is already stored in `self.vectorstore.get(include=["documents", "metadatas"])`, and **only call `add_documents()` for new or changed dishes**.
  - **Result:**
    - First startup: embeds 20 dishes (~4s).
    - Next server restart (no menu edits): **0 embedding API calls** (0.05s startup!).
    - Admin marks 1 dish *Sold Out* or edits 1 price: **only 1 embedding API call** (~0.3s instead of ~5s!).

---

### Change 5: Update `Backend/requirements.txt`
Right now `Backend/requirements.txt` only lists `fastapi`, `uvicorn`, `pandas`, and `numpy`. Update it so all required RAG + HTTP packages are explicitly documented (with zero heavy ML libraries):

```text
fastapi
uvicorn
pandas
numpy
requests
python-dotenv
chromadb
langchain-core
langchain-chroma
langchain-openai
```

---

## 4. End-to-End Flow After These Changes

```mermaid
flowchart LR
    UI["React ChatWidget<br/>(POST /chat)"] --> API["Backend/main.py"]
    API --> Bot["Backend/rag_chatbot.py<br/>MenuRAGChatbot"]
    Bot -- "embed_query(question)<br/>1 HTTP POST /embeddings" --> Emb["Backend/embedding_connection.py<br/>CGGenerativeEngineEmbeddings<br/>(amazon.titan-embed-text-v2:0)"]
    Emb -- "1024-dim vector" --> Chroma["ChromaDB<br/>cravebite_menu_titan<br/>(filter: available=True, k=6)"]
    Bot -- "Top 6 Dishes + Prompt" --> LLM["Capgemini ChatOpenAI<br/>(GENAI_MODEL)"]
    LLM -- "Grounded Reply + Matched Dishes" --> UI
```

---

## 5. Quick Checklist Summary

1. **Create `Backend/embedding_connection.py`** using the coordinator's class (with `embeddings = None` guard + fallback to `GENAI_API_KEY` / `GENAI_BASE_URL` or `MY_*` in `.env`).
2. **Update `.env`** to include `MY_EMBED_MODEL=amazon.titan-embed-text-v2:0` (and confirm your Capgemini API key & base URL are active).
3. **Clean up `Backend/rag_chatbot.py`**:
   - Replace `_build_embeddings()` and `LocalTfidfEmbeddings` with `CGGenerativeEngineEmbeddings`.
   - Switch Chroma collection name to `"cravebite_menu_titan"` (and optionally wipe old `Database/chroma_db/`).
   - Only upsert changed/new dishes in `sync_menu()` so restarts and single-item Admin edits stay instant.
4. **Update `Backend/requirements.txt`** with the lightweight RAG + `requests` packages.
5. **Verify:** Run `Testing/test_backend.py` (ensuring existing CRUD/Order tests still pass) and send one live test query (*"I want something spicy"*) to confirm `POST /embeddings` returns a 1024-dim vector from Capgemini's Generative Engine.
