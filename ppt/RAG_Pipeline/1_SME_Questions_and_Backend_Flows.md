# RAG Pipeline Functionality — Top 10 Probable SME Questions & Backend Logic Flows

> **Owner Scope:** End-to-End Semantic Menu Discovery & Grounded Retrieval-Augmented Generation (RAG) — Custom Capgemini Embedding Class (`CGGenerativeEngineEmbeddings` calling `/embeddings` with `amazon.titan-embed-text-v2:0`), Document & Metadata Engineering (`build_dish_document`), Persistent ChromaDB Vector Store (`Database/chroma_db`), Smart Delta Vector Syncing (`sync_menu`), Multi-Turn History Query Reframing (`_reframe_query`), Live Stock Metadata Filtering (`filter={"available": True}`), Anti-Hallucination Grounded Prompting, and Interactive Dish Chip Extraction.

---

## Architecture Snapshot (How the RAG Pipeline Flows End-to-End)

```text
INDEXING / SYNC PIPELINE (Startup & Every Admin CRUD Mutation):
  MenuManager (Database/menu.csv -> 20 rich dishes)
        │
        ▼  build_dish_document(item)
  LangChain Document (page_content = rich natural text | metadata = id, price, available...)
        │
        ▼  MenuRAGChatbot.sync_menu() [Delta Check: only embeds new/changed dishes!]
  CGGenerativeEngineEmbeddings (POST {base_url}/embeddings -> amazon.titan-embed-text-v2:0)
        │
        ▼
  ChromaDB Persistent Collection ("cravebite_menu_titan" in Database/chroma_db)

QUERY / RETRIEVAL PIPELINE (Customer Asks a Menu Question):
  Customer ChatWidget.jsx -> POST /chat -> rag_node -> MenuRAGChatbot.ask(message, history)
        │
        ├─ 1. _reframe_query(message, history)  [Rewrites follow-ups if history exists]
        ├─ 2. vectorstore.similarity_search(query, k=10, filter={"available": True})
        ├─ 3. Grounded System Prompt + 10 Retrieved Dish Contexts -> ChatOpenAI (temperature=0.3)
        └─ 4. Match dishes mentioned in LLM reply -> return { answer, matched_dishes[:4] }
```

---

## Question 1: "Walk me through the complete RAG pipeline from the moment a customer asks 'I want something spicy and smoky' to the moment they get an answer and clickable dish chips."

### Simple Explanation
Instead of doing dumb keyword matching (which fails when customers describe cravings like *"something warm and comforting for a rainy day"*), our RAG pipeline converts the customer's question into a numeric meaning vector, searches ChromaDB for the top 10 most semantically similar **in-stock** dishes, injects only those real menu items into the LLM prompt with strict anti-hallucination rules, and extracts clickable `+ Add` dish chips matching the recommended items.

### Step-by-Step Backend Flow
1. **API Entry (`POST /chat` in `Backend/main.py` -> `rag_node` in `agent_graph.py`):**
   Validates `ChatRequest` (`message`, `history`, `cart`, `session_id`) and delegates menu discovery queries to `MenuRAGChatbot.ask(message, history)` in `Backend/rag_chatbot.py`.
2. **Step 1 — History-Aware Query Reframing (`_reframe_query`):**
   - If `history` is empty (first question), skips the LLM call completely (`0` extra latency!) and uses `message` directly as `search_query`.
   - If `history` exists (e.g., User previously asked *"What desserts do you have?"* and now asks *"Which one has coffee in it?"*), asks the LLM using the last 4 turns (`history[-4:]`) to rewrite it into a standalone search query (e.g., *"Coffee flavored dessert on the menu"*).
3. **Step 2 — Vector Embedding & Filtered ChromaDB Search (`similarity_search`):**
   - ChromaDB calls `self.embeddings.embed_query(search_query)` inside `CGGenerativeEngineEmbeddings`, sending an HTTP `POST` to `{base_url}/embeddings` with model `"amazon.titan-embed-text-v2:0"` to turn the query into a float vector.
   - ChromaDB runs vector similarity search across collection `"cravebite_menu_titan"` with two parameters:
     - `k=10`: Retrieves the top 10 closest dishes.
     - `filter={"available": True}`: **Hard pre-filters** out any Sold-Out dishes at the vector database level!
   - If `docs` comes back empty, immediately returns a polite fallback message with `matched_dishes: []` without calling the LLM.
4. **Step 3 — Grounded Generation (`self.llm.invoke`):**
   - Joins all 10 retrieved `doc.page_content` strings into `context_lines`.
   - Builds a strict prompt instructing `ChatOpenAI` (`temperature=0.3`) to **ONLY recommend from the Retrieved Menu Items**, never invent dishes or prices, always include exact `₹` price and spice level, and obey any price cap (like *"under ₹200"*).
5. **Step 4 — Smart `matched_dishes` Chip Filtering:**
   - Deduplicates retrieved documents by `item_id` using a `seen` set.
   - Cross-checks which retrieved dish names were actually mentioned inside the LLM's final `answer` (`d["name"].lower() in answer.lower()`).
   - Returns up to 4 `MatchedDish` objects (`final_matches[:4]`) alongside `answer`. `ChatWidget.jsx` renders those as one-click **`Paneer Tikka • ₹249 [+ Add]`** buttons right under the chat bubble!

---

## Question 2: "Why did you write a custom `CGGenerativeEngineEmbeddings` class in `embedding_connection.py` instead of just importing `OpenAIEmbeddings` from `langchain_openai`?"

### Simple Explanation
Standard `OpenAIEmbeddings` from `langchain_openai` sends special tokenized arrays or OpenAI-specific parameters that fail or get rejected on Capgemini's internal Generative Engine gateway (which hosts AWS Bedrock models like **`amazon.titan-embed-text-v2:0`** behind an `/embeddings` REST endpoint). By subclassing LangChain's `Embeddings` base class and using Python's `requests.post`, we control the exact JSON payload (`{"input": text, "model": self.model}`) and Bearer header while remaining 100% plug-and-play compatible with ChromaDB!

### Step-by-Step Backend Flow
1. Look at `Backend/embedding_connection.py`:
   `CGGenerativeEngineEmbeddings` inherits from `langchain_core.embeddings.Embeddings`.
2. LangChain vector stores (including `langchain_chroma.Chroma`) only require **two interface methods** from any embedding class:
   - `embed_documents(texts: list[str]) -> list[list[float]]`: Loops over a list of dish documents during indexing and embeds each text.
   - `embed_query(text: str) -> list[float]`: Embeds one customer search question at query time.
3. Both methods call `_create_embedding(text)`:
   - Sends `POST {self.base_url}/embeddings` with `Authorization: Bearer <api_key>`, `json={"input": text, "model": "amazon.titan-embed-text-v2:0"}`, and `timeout=60`.
   - Calls `response.raise_for_status()` to catch HTTP 4xx/5xx errors cleanly.
   - Extracts and returns the exact float vector `response.json()["data"][0]["embedding"]`.

---

## Question 3: "We only have ~20 menu items right now. An SME might ask: 'Why build a ChromaDB Vector RAG pipeline instead of stuffing the entire CSV into every LLM prompt?'"

### Simple Explanation
Great architectural question! There are **4 strong engineering reasons** why RAG with ChromaDB is far superior to prompt-stuffing the whole database:

1. **Scalability & Token Cost (`O(k)` vs `O(N)`):**
   Prompt-stuffing 20 items works today, but a cloud kitchen or multi-outlet chain has 300–2,000+ dishes with full ingredient lists and allergen descriptions. Stuffing 1,000 dishes into every single chat turn wastes tens of thousands of input tokens per message and slows down Time-To-First-Token. With ChromaDB (`k=10`), prompt token size stays constant and tiny whether the menu has 20 dishes or 20,000!
2. **Pre-LLM Hard Metadata Filtering (`filter={"available": True}`):**
   LLMs occasionally make mistakes when told *"Ignore items marked Available=False in a 200-line table."* ChromaDB filters out `available: False` mathematically *before* the LLM ever sees the context—making it impossible for the LLM to accidentally recommend a Sold-Out dish!
3. **Structured UI Grounding (`MatchedDish` Chips):**
   ChromaDB returns the exact `Document.metadata` (`item_id`, `name`, `price`, `category`, `spice_level`) for the retrieved items, allowing our backend to attach verified `matched_dishes` objects that render interactive `+ Add to Cart` chips in React without trusting the LLM to generate item IDs from scratch.
4. **Lost-in-the-Middle Accuracy:**
   LLMs reason much more accurately over 10 high-relevance retrieved candidates than a noisy dump of unrelated categories.

---

## Question 4: "How do you convert a row from `menu.csv` into a vector document? Why did you separate `page_content` and `metadata` in `build_dish_document()`?"

### Simple Explanation
In RAG, **`page_content` is for semantic meaning** (what gets embedded into the vector and read by the LLM), while **`metadata` is for exact database filtering and UI actions** (what ChromaDB filters on and React uses for cart IDs and prices).

### Step-by-Step Backend Flow
Look at `build_dish_document(item)` in `Backend/rag_chatbot.py` (lines 22–42):
1. **`page_content` (Natural-Language Semantic Text):**
   ```python
   page_content = (
       f"Dish Name: {item['name']}. "
       f"Category: {item['category']}. "
       f"Price: ₹{float(item['price']):.0f}. "
       f"Spice Level: {item.get('spice_level') or 'None'}. "
       f"Description: {item.get('description') or 'Freshly prepared restaurant dish.'} "
       f"Flavor Tags: {item.get('flavor_tags') or item['category']}. "
       f"Ingredients: {item.get('ingredients') or 'Chef special ingredients'}."
   )
   ```
   - Notice the fallback defaults (`or 'Freshly prepared restaurant dish.'`): even if the Admin adds a brand-new dish from the UI without typing a description or ingredients, `build_dish_document` still generates clean, complete English sentences so the embedding vector is rich and well-formed!
   - Including `Flavor Tags` (like *"warm, tangy, comforting, creamy"*) and `Ingredients` (like *"paneer, cashew paste, kasuri methi"*) lets Titan Embeddings match queries like *"something creamy with cashews"* or *"gluten-free South Indian"* (matches Masala Dosa!).
2. **`metadata` (Structured Primitive Fields):**
   ```python
   metadata = {
       "item_id": int(item["id"]),
       "name": str(item["name"]),
       "category": str(item["category"]),
       "price": float(item["price"]),
       "spice_level": str(item.get("spice_level") or ""),
       "available": bool(item["available"]),
   }
   ```
   - Powers `filter={"available": True}` during ChromaDB retrieval and builds the `MatchedDish` JSON response directly from trusted types (`int`, `float`, `bool`) without regex-parsing LLM prose!

---

## Question 5: "Does ChromaDB re-embed all 20 dishes every time the server restarts or every time the Admin edits 1 dish? How do you avoid wasting Embedding API calls?"

### Simple Explanation
**No!** That's one of the smartest optimizations in `Backend/rag_chatbot.py`. `sync_menu()` performs a **3-way delta diff** against the persistent ChromaDB SQLite store (`Database/chroma_db`):
- On server restart when nothing changed -> **0 Embedding API calls!**
- When the Admin edits or toggles 1 dish -> **Only 1 Embedding API call!**
- When the Admin deletes 1 dish -> **0 Embedding API calls** (just deletes the stale vector ID!).

### Step-by-Step Backend Flow
Look at `MenuRAGChatbot.sync_menu()` (`Backend/rag_chatbot.py`, lines 111–143):
1. Builds fresh `docs` and deterministic IDs (`current_ids = ["dish_1", "dish_2", ...]`) from `MenuManager.get_all_items()`.
2. Queries ChromaDB for what is currently stored on disk:
   ```python
   existing = self.vectorstore.get(include=["documents", "metadatas"])
   ```
   and builds a lookup dictionary `existing_map` mapping each `doc_id -> (stored_page_content, stored_metadata)`.
3. **Step A — Prune Deleted Dishes (`stale_ids`):**
   `stale_ids = list(set(existing_ids) - set(current_ids))`
   If the Admin deleted Dish `#21`, `"dish_21"` is in `existing_ids` but not `current_ids`, so `self.vectorstore.delete(ids=stale_ids)` removes it cleanly.
4. **Step B — Upsert Only New or Modified Dishes:**
   ```python
   for doc, doc_id in zip(docs, current_ids):
       if existing_map.get(doc_id) != (doc.page_content, doc.metadata):
           docs_to_upsert.append(doc)
           ids_to_upsert.append(doc_id)
   ```
   Compares **both** `doc.page_content` (text changes like price/name/description) **and** `doc.metadata` (metadata-only changes like `available: True -> False`!).
5. Only `docs_to_upsert` are sent to `self.vectorstore.add_documents(...)` (which overwrites matching IDs in ChromaDB). We verify this exact behavior in `Testing/test_backend.py` (`test_cg_embeddings_payload_and_sync_delta`: 20 calls on first seed -> 0 calls on unchanged re-sync -> 1 call when 1 dish toggles stock!).

---

## Question 6: "Why did you set `k=10` in `similarity_search` instead of the typical `k=3` or `k=4`?"

### Simple Explanation
Setting `k=10` solves a classic RAG problem: **semantic similarity vs. numeric constraints** (like *"Show me starters or drinks under ₹150"* or *"What spicy dishes do you have?"* when there are 5+ spicy dishes on the menu).

### Step-by-Step Backend Flow
1. Vector embeddings capture *semantic meaning* (e.g., *"refreshing drink"* or *"spicy food"*), not arithmetic inequalities like `< 150`.
2. If `k` were only `3`, and a customer asked *"Show me dishes under ₹150"*, the top 3 vector matches might happen to cost ₹180, ₹210, and ₹249—leaving the LLM with zero valid items under ₹150 even though Tomato Soup (₹120), Cold Coffee (₹110), Gulab Jamun (₹90), and Fresh Lime Soda (₹85) exist!
3. By retrieving `k=10` available candidates (half of a 20-item menu, and still a tiny ~600-token context block!) and pairing it with Rule #4 in our system prompt:
   `"4. If the customer asks for a price limit (e.g., under ₹200), only recommend items that satisfy it."`
   ChromaDB casts a wide enough semantic net while the LLM accurately filters the exact price ceiling across those 10 retrieved items.
4. Finally, even though 10 items were retrieved for the LLM to inspect, lines 219–223 filter `matched_dishes` down to **only the dishes actually mentioned in the LLM's answer** (capped at `[:4]`), so the UI never gets cluttered with 10 chips!

---

## Question 7: "How does multi-turn conversation memory work in RAG? What happens if a customer asks 'Do you have Italian dishes?' and then follows up with 'Which one is non-spicy?'"

### Simple Explanation
Vector search by itself is stateless—searching ChromaDB for raw text *"Which one is non-spicy?"* without context wouldn't know the user is still talking about *Italian dishes*! We solve this with **History-Aware Query Reframing** (`_reframe_query`).

### Step-by-Step Backend Flow
1. `ChatWidget.jsx` sends up to the last 6 messages (`messages.filter((_, idx) => idx > 0).slice(-6)`) in `payload.history`.
2. Inside `MenuRAGChatbot._reframe_query(message, history)` (`Backend/rag_chatbot.py`, lines 145–166):
   - **Fast-path:** `if not history: return message` — saves a full LLM round-trip on the customer's first message!
   - **Reframing:** Takes the last 4 turns (`recent = history[-4:]`), formats them as `User: ... / Assistant: ...`, and prompts the LLM:
     *"Rewrite the customer's latest restaurant menu question into a short, standalone search query using the conversation history. Return ONLY the rewritten search query, nothing else."*
   - So *"Which one is non-spicy?"* is rewritten into *"Non-spicy mild Italian pasta or pizza dishes"*.
   - **Fault Tolerance:** Wrapped in `try ... except Exception: return message`—if the rewrite call ever hiccups, it gracefully falls back to the user's raw message rather than crashing `/chat`.
3. ChromaDB searches using the **rewritten standalone query** (`search_query`), while the final answer prompt still receives the customer's **actual phrasing** (`Customer Question: {message}`) so the tone feels natural!

---

## Question 8: "How do you prevent the LLM from hallucinating fake dishes (like 'Chicken Tikka' on our 100% vegetarian menu) or inventing wrong prices?"

### Simple Explanation
We combine **4 layers of grounding controls**: low sampling temperature (`0.3`), strict retrieval-only prompt rules, server-verified metadata chips, and automatic Sold-Out filtering.

### Step-by-Step Backend Flow
1. **Low Temperature (`temperature=0.3` in `ChatOpenAI`, line 91):**
   Keeps language natural and appetizing while heavily suppressing creative fabrication compared to default `0.7–1.0`.
2. **Strict Anti-Hallucination Prompt Contract (Lines 188–196):**
   - Rule 1: *"Recommend ONLY from the Retrieved Menu Items below—never invent dishes or prices."*
   - Rule 2: *"Always include the exact dish name, ₹ price, and spice level when relevant."*
   - Rule 4: *"If the customer asks for a price limit (e.g., under ₹200), only recommend items that satisfy it."*
3. **Database-Backed UI Chips (Lines 201–223):**
   Even when the LLM writes the text answer, the clickable `+ Add` dish cards (`matched_dishes`) take their `id`, `name`, `price`, and `available` status **directly from ChromaDB `doc.metadata`** (which came from `MenuManager`), never from LLM-generated numbers!
4. **Zero-Context Short-Circuit (Lines 180–184):**
   If ChromaDB returns 0 available documents (`if not docs:`), `ask()` doesn't call the LLM at all—it returns a hardcoded grounded fallback message immediately.

---

## Question 9: "What happens if `.env` API keys are missing or the Capgemini GenAI endpoint is unreachable when FastAPI starts up? Does the whole restaurant website crash?"

### Simple Explanation
**Never!** We specifically engineered **Lazy Initialization + Graceful Degradation** so Menu Browsing, Admin CRUD, Cart Checkout, and Order Tracking keep working 100% normally even if the `.env` file has no AI keys!

### Step-by-Step Backend Flow
1. **Safe Module Import (`embedding_connection.py` lines 69–73):**
   Wraps module-level `embeddings = CGGenerativeEngineEmbeddings()` in `try ... except`, printing a warning and leaving `embeddings = None` instead of crashing Python on import.
2. **Lazy Agent Loading (`Backend/main.py` lines 68–76):**
   `_agent` starts as `None` when Uvicorn boots. `CraveBiteAgent` / `MenuRAGChatbot` is only instantiated when a user actually calls `POST /chat` (`get_agent()`). Furthermore, `if _agent is None or not _agent.is_ready:` automatically **retries initialization** on the next `/chat` request if `.env` or network connectivity is restored!
3. **Graceful `init_error` Capture (`rag_chatbot.py` lines 68–73 & 100–101):**
   If `GENAI_API_KEY` / `MY_API_KEY`, `GENAI_BASE_URL` / `MY_BASE_URL`, or `GENAI_MODEL` / `MY_MODEL` is missing—or if ChromaDB/API init throws an exception—`MenuRAGChatbot._initialize()` does not crash; it stores a clear diagnostic message in `self.init_error` and sets `self.is_ready` to `False`.
4. **Clean HTTP `503 Service Unavailable` (`Backend/main.py` lines 249–253):**
   `POST /chat` checks `if not agent.is_ready:` and returns HTTP **`503 Service Unavailable`** with `detail=agent.init_error`, which `ChatWidget.jsx` displays neatly inside an error chat bubble while the rest of the storefront remains fully online.

---

## Question 10: "Why did you support BOTH `MY_API_KEY` and `GENAI_API_KEY` (and `MY_BASE_URL` / `GENAI_BASE_URL`) in `.env`?"

### Simple Explanation
During training and team collaboration, different team members and trainer templates used two naming conventions in `.env`: the trainer's `MY_API_KEY` / `MY_BASE_URL` / `MY_MODEL` / `MY_EMBED_MODEL` convention, and our project's `GENAI_API_KEY` / `GENAI_BASE_URL` / `GENAI_MODEL` convention. Supporting both via `or` fallback chains ensures zero configuration friction on any teammate's or evaluator's laptop!

### Step-by-Step Backend Flow
In both `Backend/embedding_connection.py` (lines 25–27) and `Backend/rag_chatbot.py` (lines 63–66):
```python
api_key = os.getenv("MY_API_KEY") or os.getenv("GENAI_API_KEY")
base_url = os.getenv("MY_BASE_URL") or os.getenv("GENAI_BASE_URL")
model = os.getenv("MY_MODEL") or os.getenv("GENAI_MODEL")
embed_model = os.getenv("MY_EMBED_MODEL", "amazon.titan-embed-text-v2:0")
```
- It checks `MY_*` first, seamlessly falls back to `GENAI_*` if unset, and defaults the embedding model to `"amazon.titan-embed-text-v2:0"`.
- Notice also `raw_base_url.rstrip("/")` in `embedding_connection.py` (line 28): whether someone writes `https://.../v1` or `https://.../v1/` with a trailing slash in `.env`, stripping `"/"` before adding `"/embeddings"` prevents broken double-slash URLs (`//embeddings`)!
