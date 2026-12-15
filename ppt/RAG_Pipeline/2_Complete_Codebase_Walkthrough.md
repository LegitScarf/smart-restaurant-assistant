# RAG Pipeline Functionality — Complete Step-by-Step Codebase Walkthrough

> **Goal of this document:** Explain **every single line and block** of `Backend/embedding_connection.py` and `Backend/rag_chatbot.py` (plus how they connect to `Backend/models.py`, `Backend/main.py`, and `Frontend/src/components/ChatWidget.jsx`) in simple, crystal-clear language so nothing is missed.

---

## Files Covered in This Guide
1. **`Backend/embedding_connection.py`** (100% complete line-by-line walkthrough)
2. **`Backend/rag_chatbot.py`** (100% complete line-by-line walkthrough)
3. **`Backend/models.py`** (`ChatMessage`, `MatchedDish`, `ChatRequest`, `ChatResponse`)
4. **`Backend/main.py`** (Lazy loading `get_agent()`, live CRUD sync `_sync_rag_if_loaded()`, and `POST /chat`)
5. **`Frontend/src/components/ChatWidget.jsx`** (How RAG answers and `+ Add` dish chips work in the UI)

---

## Part 1: Complete Line-by-Line Walkthrough of `Backend/embedding_connection.py`

Why does this file exist? Before ChromaDB can store or search menu items by *meaning*, text must be converted into a list of floating-point numbers called an **embedding vector** (e.g., `[0.021, -0.145, 0.883, ...]`). Because corporate laptops access AWS Bedrock's `amazon.titan-embed-text-v2:0` model through Capgemini's Generative Engine HTTP endpoint rather than public OpenAI servers, we wrote a clean custom LangChain `Embeddings` class.

### 1. Imports & `.env` Loading (Lines 14–20)
```python
import os
import requests
from dotenv import load_dotenv
from langchain_core.embeddings import Embeddings

load_dotenv()
```
- **`os`:** Reads environment variables (`MY_API_KEY`, `GENAI_API_KEY`, etc.).
- **`requests`:** Makes standard HTTP `POST` calls to the `/embeddings` REST endpoint.
- **`load_dotenv()`:** Loads variables from the root `.env` file into `os.environ` automatically.
- **`Embeddings` (`langchain_core.embeddings`):** The official LangChain abstract base class that ChromaDB expects any embedding engine to inherit from.

---

### 2. Class Definition & `__init__` Setup (Lines 22–40)
```python
class CGGenerativeEngineEmbeddings(Embeddings):

    def __init__(self, api_key=None, model=None, base_url=None, timeout=60):
        self.api_key = api_key or os.getenv("MY_API_KEY") or os.getenv("GENAI_API_KEY")
        self.model = model or os.getenv("MY_EMBED_MODEL", "amazon.titan-embed-text-v2:0")
        raw_base_url = base_url or os.getenv("MY_BASE_URL") or os.getenv("GENAI_BASE_URL", "")
        self.base_url = raw_base_url.rstrip("/")
        self.timeout = timeout

        if not self.api_key or not self.base_url:
            raise ValueError(
                "Please set MY_API_KEY / GENAI_API_KEY and MY_BASE_URL / GENAI_BASE_URL in the .env file"
            )

        self.embeddings_url = self.base_url + "/embeddings"
        self.headers = {
            "Authorization": "Bearer " + self.api_key,
            "Content-Type": "application/json",
        }
```
Let's trace every single line of `__init__`:
- **Flexible Configuration (Lines 25–27):** Accepts explicit arguments (`api_key`, `model`, `base_url` — very useful for unit tests!) or falls back to `.env` variables (`MY_*` or `GENAI_*`). Defaults the embedding model to `"amazon.titan-embed-text-v2:0"`.
- **URL Sanitization (Line 28):** `raw_base_url.rstrip("/")` removes any trailing slash so `self.base_url + "/embeddings"` (line 36) always forms a valid URL like `https://.../v1/embeddings` instead of `https://.../v1//embeddings`.
- **`self.timeout = timeout` (Line 29):** Sets a 60-second HTTP timeout so network hangs never freeze the backend forever.
- **Credential Guard (Lines 31–34):** Immediately raises a clear `ValueError` telling the developer which `.env` keys to set if `api_key` or `base_url` is blank.
- **Pre-built Headers (Lines 37–40):** Stores Bearer token authorization (`"Authorization": "Bearer " + self.api_key`) and `"Content-Type": "application/json"` once on initialization so they can be reused across every embedding call.

---

### 3. The Two Required LangChain Methods: `embed_documents` & `embed_query` (Lines 42–51)
```python
    def embed_documents(self, texts: list[str]) -> list[list[float]]:
        """Embed many texts (one request per text - easy to follow)."""
        vectors = []
        for text in texts:
            vectors.append(self._create_embedding(text))
        return vectors

    def embed_query(self, text: str) -> list[float]:
        """Embed one question typed by the user."""
        return self._create_embedding(text)
```
- **When is `embed_documents` called?** Automatically by ChromaDB whenever `vectorstore.add_documents(...)` runs during `sync_menu()`. It takes a list of dish descriptions (`list[str]`) and returns a list of float vectors (`list[list[float]]`), one per dish. Sending one request per text also avoids batch-size limits on corporate Titan gateways!
- **When is `embed_query` called?** Automatically by ChromaDB whenever `vectorstore.similarity_search(query=...)` runs when a customer asks a question. It takes a single string and returns a single float vector (`list[float]`).

---

### 4. Core HTTP Helper: `_create_embedding` (Lines 53–65)
```python
    def _create_embedding(self, text: str) -> list[float]:
        payload = {"input": text, "model": self.model}
        try:
            response = requests.post(
                self.embeddings_url,
                headers=self.headers,
                json=payload,
                timeout=self.timeout,
            )
            response.raise_for_status()
            return response.json()["data"][0]["embedding"]
        except requests.exceptions.RequestException as error:
            raise Exception("Error creating embedding: " + str(error))
```
- Builds the OpenAI-compatible JSON payload: `{"input": text, "model": "amazon.titan-embed-text-v2:0"}`.
- Sends `requests.post(...)`.
- `response.raise_for_status()` raises an `HTTPError` (a subclass of `RequestException`) if the server returns 401 Unauthorized, 429 Rate Limit, 500 Server Error, etc.
- Parses the JSON response (`{"data": [{"embedding": [0.12, -0.34, ...]}]}`) and returns `["data"][0]["embedding"]`.
- Catches any `requests.exceptions.RequestException` (DNS failure, timeout, bad status) and raises a clean `Exception` with context.

---

### 5. Safe Module-Level Singleton (Lines 68–73)
```python
# The ready object that RAG files can import (safely initialized to None if .env is unset)
embeddings = None
try:
    embeddings = CGGenerativeEngineEmbeddings()
except Exception as error:
    print("Embedding setup problem:", error)
```
- Provides a ready-to-import `embeddings` instance for standalone scripts/notebooks (matching the training pattern), while safely catching missing `.env` errors so importing the module in tests or offline environments never crashes!

---

## Part 2: Complete Line-by-Line Walkthrough of `Backend/rag_chatbot.py`

This file transforms our `MenuManager` CSV catalog into a smart, persistent, self-syncing ChromaDB RAG assistant.

### 1. Imports, Constants & Chroma Paths (Lines 1–20)
```python
import os
from typing import Optional

from dotenv import load_dotenv
from langchain_core.documents import Document

try:
    from Backend.embedding_connection import CGGenerativeEngineEmbeddings
    from Backend.menu_manager import MenuManager
except ImportError:
    from embedding_connection import CGGenerativeEngineEmbeddings
    from menu_manager import MenuManager

load_dotenv()

DEFAULT_CHROMA_DIR = os.path.abspath(
    os.path.join(os.path.dirname(__file__), "..", "Database", "chroma_db")
)
CHROMA_COLLECTION_NAME = "cravebite_menu_titan"
```
- **`Document` (`langchain_core.documents`):** Standard LangChain container holding two things: `page_content: str` and `metadata: dict`.
- **`DEFAULT_CHROMA_DIR`:** Points to `Database/chroma_db` where ChromaDB persists its SQLite metadata + HNSW vector index binary files (`chroma.sqlite3`, `data_level0.bin`, etc.) across server restarts.
- **`CHROMA_COLLECTION_NAME = "cravebite_menu_titan"`:** Namespaces the vector collection specifically for Titan embeddings (important so vectors from different embedding dimensions never mix in the same table!).

---

### 2. Document Builder Function: `build_dish_document` (Lines 22–42)
```python
def build_dish_document(item: dict) -> Document:
    """Convert a menu item dictionary into a LangChain Document with structured metadata."""
    page_content = (
        f"Dish Name: {item['name']}. "
        f"Category: {item['category']}. "
        f"Price: ₹{float(item['price']):.0f}. "
        f"Spice Level: {item.get('spice_level') or 'None'}. "
        f"Description: {item.get('description') or 'Freshly prepared restaurant dish.'} "
        f"Flavor Tags: {item.get('flavor_tags') or item['category']}. "
        f"Ingredients: {item.get('ingredients') or 'Chef special ingredients'}."
    )

    metadata = {
        "item_id": int(item["id"]),
        "name": str(item["name"]),
        "category": str(item["category"]),
        "price": float(item["price"]),
        "spice_level": str(item.get("spice_level") or ""),
        "available": bool(item["available"]),
    }
    return Document(page_content=page_content, metadata=metadata)
```
- **Why this helper is a standalone function:** Easy to unit test independently (tested in `test_08_dish_document_builder_and_enriched_metadata`).
- **`page_content`:** Weaves all 7 culinary attributes (`name`, `category`, `₹ price`, `spice_level`, `description`, `flavor_tags`, `ingredients`) into natural labeled sentences. That way, whether a user searches by ingredient (*"cottage cheese"*, *"saffron"*), mood/texture (*"crispy Indo-Chinese snack"*, *"chilled refreshing drink"*), spice (*"fiery spicy"*), or category (*"starter"*), the Titan embedding captures it!
- **`metadata`:** Stores strongly-typed primitive values (`int`, `str`, `float`, `bool`) required by ChromaDB (`Chroma` only allows primitive metadata types) for database filtering (`available == True`) and constructing `MatchedDish` UI chips.

---

### 3. `MenuRAGChatbot.__init__`, `_initialize`, and `is_ready` (Lines 45–109)
```python
class MenuRAGChatbot:

    def __init__(
        self,
        menu_manager: MenuManager,
        persist_directory: str = DEFAULT_CHROMA_DIR,
    ):
        self.menu_manager = menu_manager
        self.persist_directory = persist_directory
        self.embeddings: Optional[CGGenerativeEngineEmbeddings] = None
        self.embedding_backend: str = ""
        self.vectorstore = None
        self.llm = None
        self.init_error: Optional[str] = None
        self._initialize()
```
- Receives the shared `menu_manager` instance and `persist_directory`, initializes attributes cleanly to `None`, and calls `self._initialize()`.

```python
    def _initialize(self) -> None:
        """Initialize ChromaDB vector store with Capgemini embeddings and ChatOpenAI LLM."""
        api_key = os.getenv("MY_API_KEY") or os.getenv("GENAI_API_KEY")
        base_url = os.getenv("MY_BASE_URL") or os.getenv("GENAI_BASE_URL")
        model = os.getenv("MY_MODEL") or os.getenv("GENAI_MODEL")
        embed_model = os.getenv("MY_EMBED_MODEL", "amazon.titan-embed-text-v2:0")

        if not (api_key and base_url and model):
            self.init_error = (
                "Credentials missing. Please set GENAI_API_KEY (or MY_API_KEY), "
                "GENAI_BASE_URL (or MY_BASE_URL), and GENAI_MODEL in your .env file."
            )
            return

        try:
            from langchain_chroma import Chroma
            from langchain_openai import ChatOpenAI

            self.embeddings = CGGenerativeEngineEmbeddings(
                api_key=api_key,
                model=embed_model,
                base_url=base_url,
            )
            self.embedding_backend = f"CGGenerativeEngineEmbeddings ({self.embeddings.model})"

            os.makedirs(self.persist_directory, exist_ok=True)
            self.llm = ChatOpenAI(
                api_key=api_key,
                base_url=base_url,
                model=model,
                temperature=0.3,
            )

            self.vectorstore = Chroma(
                collection_name=CHROMA_COLLECTION_NAME,
                embedding_function=self.embeddings,
                persist_directory=self.persist_directory,
            )
            self.sync_menu()
        except Exception as exc:
            self.init_error = f"RAG initialization error: {exc}"
```
- **Step 1:** Reads API key, base URL, chat LLM model, and embedding model from environment variables. If any of the 3 required credentials are missing, sets `self.init_error` and returns gracefully without throwing an unhandled exception.
- **Step 2:** Lazily imports `Chroma` and `ChatOpenAI` inside `_initialize()` so running non-AI CRUD tests doesn't even incur heavy library import overhead until needed!
- **Step 3:** Instantiates `CGGenerativeEngineEmbeddings`, ensures `Database/chroma_db` exists (`os.makedirs`), and configures `ChatOpenAI` pointing at Capgemini's OpenAI-compatible `base_url` with `temperature=0.3` (low temperature = factual, consistent menu answers).
- **Step 4:** Opens (or creates) the persistent `Chroma` vector store and immediately runs `self.sync_menu()` so ChromaDB matches `Database/menu.csv`.
- **`is_ready` property (Lines 103–109):** Returns `True` only if `self.vectorstore` exists, `self.llm` exists, and `self.init_error is None`.

---

### 4. Smart Delta Vector Synchronization: `sync_menu` (Lines 111–143)
```python
    def sync_menu(self) -> int:
        """Sync menu dishes into ChromaDB, embedding only new or modified dishes."""
        if self.vectorstore is None:
            return 0

        items = self.menu_manager.get_all_items()
        docs = [build_dish_document(item) for item in items]
        current_ids = [f"dish_{item['id']}" for item in items]

        existing = self.vectorstore.get(include=["documents", "metadatas"])
        existing_ids = existing.get("ids", [])
        existing_map = dict(
            zip(
                existing_ids,
                zip(existing.get("documents") or [], existing.get("metadatas") or []),
            )
        )

        stale_ids = list(set(existing_ids) - set(current_ids))
        if stale_ids:
            self.vectorstore.delete(ids=stale_ids)

        docs_to_upsert = []
        ids_to_upsert = []
        for doc, doc_id in zip(docs, current_ids):
            if existing_map.get(doc_id) != (doc.page_content, doc.metadata):
                docs_to_upsert.append(doc)
                ids_to_upsert.append(doc_id)

        if docs_to_upsert:
            self.vectorstore.add_documents(documents=docs_to_upsert, ids=ids_to_upsert)

        return len(items)
```
Let's break down every step of this delta sync algorithm in simple words:
1. **Build Target State:** Reads all current dishes from `MenuManager`, turns each into a `Document`, and creates deterministic vector IDs like `"dish_1"`, `"dish_2"`, ..., `"dish_20"`.
2. **Read Stored State:** Calls `self.vectorstore.get(include=["documents", "metadatas"])` to fetch every ID, text string, and metadata dict already saved inside ChromaDB on disk, pairing them in `existing_map` as `{"dish_1": (stored_text, stored_meta), ...}`.
3. **Delete Removed Dishes (`stale_ids`):** Uses Python set subtraction `set(existing_ids) - set(current_ids)`. Any vector ID still in ChromaDB that no longer exists in `menu.csv` is deleted via `self.vectorstore.delete(ids=stale_ids)`.
4. **Find New or Edited Dishes (`docs_to_upsert`):** Loops through every current dish and checks:
   `if existing_map.get(doc_id) != (doc.page_content, doc.metadata):`
   - If `"dish_21"` is brand new -> `existing_map.get("dish_21")` is `None` != tuple -> added to `docs_to_upsert`!
   - If `"dish_5"` had its price changed OR `available` flipped to `False` -> tuple differs -> added to `docs_to_upsert`!
   - If `"dish_1"` is completely unchanged -> tuples match -> **skipped (0 API calls)!**
5. **Upsert Delta:** Calls `self.vectorstore.add_documents(documents=docs_to_upsert, ids=ids_to_upsert)` only if `docs_to_upsert` is non-empty, and returns the total item count.

---

### 5. Multi-Turn Conversational Memory: `_reframe_query` (Lines 145–166)
```python
    def _reframe_query(self, message: str, history: list[dict]) -> str:
        """Rewrite follow-up questions into standalone search queries only when history exists."""
        if not history:
            return message

        recent = history[-4:]
        history_text = "\n".join(
            f"{turn['role'].capitalize()}: {turn['content']}" for turn in recent
        )
        prompt = (
            "Rewrite the customer's latest restaurant menu question into a short, "
            "standalone search query using the conversation history. "
            "Return ONLY the rewritten search query, nothing else.\n\n"
            f"Conversation History:\n{history_text}\n\n"
            f"Latest Question: {message}\n"
            "Standalone Query:"
        )
        try:
            rewritten = self.llm.invoke(prompt).content.strip()
            return rewritten or message
        except Exception:
            return message
```
- **Why `if not history: return message`?** If there's no prior conversation, the user's question is already standalone—skipping the LLM call cuts latency in half!
- **Why `history[-4:]`?** Keeps only the 4 most recent turns (2 user + 2 assistant messages) so older unrelated topics from 10 minutes ago don't pollute the search query or waste tokens.
- **Fallback safety:** `return rewritten or message` (and `except Exception: return message`) guarantees `_reframe_query` always returns a valid non-empty search string.

---

### 6. Retrieval, Grounded Answering & Dish Chip Matching: `ask` (Lines 168–223)
```python
    def ask(self, message: str, history: Optional[list[dict]] = None) -> dict:
        """Retrieve top matching available dishes from ChromaDB and generate a grounded reply."""
        if not self.is_ready:
            raise RuntimeError(self.init_error or "RAG chatbot is not initialized.")

        search_query = self._reframe_query(message, history or [])
        docs = self.vectorstore.similarity_search(
            query=search_query,
            k=10,
            filter={"available": True},
        )

        if not docs:
            return {
                "answer": "Sorry, I couldn't find any currently available dishes matching that request. Try asking about Starters, Main Courses, Desserts, or Beverages!",
                "matched_dishes": [],
            }
```
- **Guard:** Raises `RuntimeError` if `not self.is_ready`.
- **Reframe & Retrieve:** Runs `_reframe_query`, then queries ChromaDB for top `k=10` vectors matching `filter={"available": True}` (ensuring Sold-Out items are never retrieved).
- **Empty Result Guard:** If all dishes are sold out or nothing matches, returns a friendly suggestion immediately.

```python
        context_lines = "\n".join(f"- {doc.page_content}" for doc in docs)
        prompt = (
            "You are CraveBite's friendly restaurant menu assistant.\n"
            "Rules:\n"
            "1. Recommend ONLY from the Retrieved Menu Items below—never invent dishes or prices.\n"
            "2. Always include the exact dish name, ₹ price, and spice level when relevant.\n"
            "3. Keep your answer concise, helpful, and appetizing (3–5 sentences or short bullet points).\n"
            "4. If the customer asks for a price limit (e.g., under ₹200), only recommend items that satisfy it.\n\n"
            f"Retrieved Menu Items:\n{context_lines}\n\n"
            f"Customer Question: {message}\n"
            "Assistant Reply:"
        )

        answer = self.llm.invoke(prompt).content.strip()
```
- Formats the 10 retrieved dishes as bullet lines (`context_lines`), injects them into the 4-rule grounded system prompt alongside the customer's original `message`, and generates `answer`.

```python
        matched_dishes = []
        seen = set()
        for doc in docs:
            item_id = int(doc.metadata["item_id"])
            if item_id in seen:
                continue
            seen.add(item_id)
            matched_dishes.append(
                {
                    "id": item_id,
                    "name": str(doc.metadata["name"]),
                    "category": str(doc.metadata["category"]),
                    "price": float(doc.metadata["price"]),
                    "spice_level": str(doc.metadata.get("spice_level", "")),
                    "available": bool(doc.metadata.get("available", True)),
                }
            )

        answer_lower = answer.lower()
        mentioned = [d for d in matched_dishes if d["name"].lower() in answer_lower]
        final_matches = mentioned if mentioned else matched_dishes[:3]

        return {"answer": answer, "matched_dishes": final_matches[:4]}
```
- **Post-Processing for Clickable UI Chips:**
  1. Builds `matched_dishes` from the retrieved ChromaDB metadata (deduplicated via `seen`).
  2. Checks which of those retrieved dishes the LLM **actually recommended by name** inside `answer` (`d["name"].lower() in answer_lower`). For example, out of 10 retrieved dishes, if the user asked for *"under ₹150"* and the LLM named *Tomato Soup (₹120)* and *Fresh Lime Soda (₹85)*, `mentioned` contains **only those 2 exact dishes**!
  3. Fallback: If the LLM answered generally without typing exact full names, falls back to the top 3 vector matches (`matched_dishes[:3]`).
  4. Caps the output at 4 chips (`final_matches[:4]`) so the chat bubble stays compact and clean.

---

## Part 3: How RAG Connects to `models.py`, `main.py`, and `ChatWidget.jsx`

1. **`Backend/models.py` (Lines 82–125):**
   - `ChatMessage`: `{ role: Literal["user", "assistant"], content: str }` validates conversation history turns.
   - `MatchedDish`: `{ id, name, category, price, spice_level, available }` validates every dish chip returned to the UI.
   - `ChatRequest` & `ChatResponse`: Validates the `POST /chat` input and output contracts.
2. **`Backend/main.py` (Lines 68–81, 129, 166, 183, 245–265):**
   - `get_agent()` lazily initializes `CraveBiteAgent` (which owns `self.rag_bot = MenuRAGChatbot(menu_manager=manager)`).
   - `_sync_rag_if_loaded()` keeps ChromaDB synchronized automatically whenever `POST /menu`, `PUT /menu/{id}`, or `DELETE /menu/{id}` modifies the menu.
   - `POST /chat` returns HTTP `503` if `.env` credentials aren't ready, or runs the request and returns `ChatResponse`.
3. **`Frontend/src/components/ChatWidget.jsx`:**
   - Displays starter prompt chips (like *"I want something spicy. What dishes do you have?"* and *"Show me delicious options under ₹150"*).
   - Formats bold Markdown (`**Dish Name**`) cleanly via `renderFormattedText()`.
   - Loops through `msg.matched_dishes` and renders interactive **`{dish.name} • ₹{price} [+ Add]`** chips—clicking one looks up the item in `allItems` and adds it straight into the customer's live React cart (`onQuickAddToCart`) with a confirmation toast!
