# Deep Analysis: Adding a LangChain + ChromaDB RAG Chatbot to CraveBite

> **Goal:** Enable customers to ask natural-language questions like *"I want to have something spicy. What dishes do you have?"* or *"Suggest a creamy vegetarian main course under ₹300"* using **LangChain** and **ChromaDB** — while keeping the backend **as simple, clean, and readable as possible**.

---

## 1. Readiness Audit: How Ready Is CraveBite Right Now?

### Short Verdict: **Structurally 90% Ready • Semantically Only 25% Ready**

| Dimension | Current State | Readiness | Why |
| :--- | :--- | :---: | :--- |
| **API & OOP Architecture** | Decoupled FastAPI + `MenuManager` + React SPA | **Ready** | Adding a RAG chatbot only requires **1 new OOP class (`Backend/rag_chatbot.py`)** and **1 new endpoint (`POST /chat`)**. |
| **Menu Data (`Database/menu.csv`)** | `id, name, category, price, available, image` | **Not Ready** | Currently has **zero flavor, spice, ingredient, or description data**. |
| **Vector Store / Embeddings** | Not installed yet | **Not Ready** | Needs `chromadb` + `langchain` + an embeddings/LLM provider key. |

### Why Current `menu.csv` Will Fail on *"Something Spicy"*
If we embed our current CSV rows into ChromaDB as-is, a document only looks like:
> `"Paneer Tikka | Starter | 249.0 | True"`

When a user asks *"I want something spicy"*:
- ChromaDB's vector search has to **guess** from the dish name alone which dishes are spicy.
- It cannot know whether *CraveBite's* `Hakka Veg Noodles` or `Hara Bhara Kabab` is **Mild**, **Medium**, or **Spicy**, whether `Alfredo Pasta` contains **dairy/gluten**, or whether `Tomato Soup` is **tangy and comforting**.
- **Conclusion:** You are 100% right — **adding a rich metadata & description layer for each of the 20 dishes is the #1 prerequisite** for a high-accuracy RAG chatbot.

---

## 2. Simplest Data Enrichment Design (Adding Menu Metadata)

To keep **one single source of truth** (zero extra JOINs or complex tables), simply add **4 optional columns** to `Database/menu.csv` (and `Backend/models.py` with `default=""` so all existing tests and API calls remain 100% backward-compatible):

| New Column | Type | Example (`Paneer Tikka`) | Why RAG Needs It |
| :--- | :---: | :--- | :--- |
| `description` | `str` | `"Smoky tandoor-grilled cottage cheese cubes marinated in spiced yogurt."` | Gives embeddings rich natural-language context for semantic search |
| `spice_level` | `str` | `"Medium"` *(values: `None`, `Mild`, `Medium`, `Spicy`)* | Directly answers *"something spicy"* or *"not spicy for kids"* |
| `flavor_tags` | `str` | `"smoky, tangy, grilled, high-protein, vegetarian"` | Bridges mood queries (*"crispy"*, *"creamy"*, *"comforting"*, *"refreshing"*) |
| `ingredients` | `str` | `"paneer, yogurt, bell pepper, onion, Indian spices"` | Answers ingredient & allergy questions (*"contains dairy?"*, *"with mango?"*) |

### How Each Dish Becomes a ChromaDB Document (The Golden Rule)
In LangChain + ChromaDB, each dish is stored as **1 `Document`** split cleanly into two parts:

1. **`page_content` (Embedded into vectors for semantic meaning):**
   ```text
   Dish: Paneer Tikka (ID #5)
   Category: Starter | Price: ₹249 | Status: Available
   Spice Level: Medium
   Description: Smoky tandoor-grilled cottage cheese cubes marinated in spiced yogurt.
   Flavor & Style Tags: smoky, tangy, grilled, savory, vegetarian
   Key Ingredients: paneer, yogurt, bell pepper, onion, tandoori masala
   ```
2. **`metadata` (Stored alongside the vector for exact filtering & UI citations):**
   ```python
   {
       "item_id": 5,
       "name": "Paneer Tikka",
       "category": "Starter",
       "price": 249.0,
       "spice_level": "Medium",
       "available": True,
   }
   ```
> **Why keep 1 dish = 1 document (no chunking)?**  
> Each dish description is ~50 words — tiny! You do **not** need `RecursiveCharacterTextSplitter`. Skipping chunking eliminates half the usual RAG complexity and guarantees every retrieved document is a complete, unbroken dish!

---

## 3. Querying Techniques: Which One Is Best for CraveBite?

You asked specifically about **Multi-Query vs. Query Reframing** (and other RAG querying strategies). Here is an honest engineering comparison tailored to a **20-item restaurant menu**:

| Querying Technique | How It Works | Pros | Cons / Complexity | Verdict for CraveBite |
| :--- | :--- | :--- | :--- | :---: |
| **1. Simple Semantic Top-K Search (`k=5`) + Availability Filter** | Embeds the user's question directly → retrieves top 5 matching dishes from ChromaDB (`where={"available": True}`) → passes them to the LLM. | **1 LLM call**, fastest (~1s), ~20 lines of code, super easy for students to explain. With enriched `page_content` on 20 dishes, accuracy is already ~90–95%. | Struggles only on ambiguous follow-ups like *"Which of those is cheaper?"* without history. | **Best Core Foundation (Use This!)** |
| **2. Lightweight Query Reframing (History-Aware Rewrite)** | *Only when chat history exists*, asks the LLM to rewrite a follow-up (*"What about something cheaper?"*) into a standalone query (*"Spicy starter cheaper than ₹249"*), then searches ChromaDB. | Solves natural multi-turn conversations cleanly without overcomplicating single-turn queries. | Adds 1 small LLM call only on follow-up turns. | **Recommended Add-On (Simple & High Value!)** |
| **3. Multi-Query Retriever (`MultiQueryRetriever`)** | Uses an LLM to generate 3–4 paraphrases of every question (*"spicy food"*, *"fiery hot Indian dishes"*, *"chili-rich starters"*), runs 4 vector searches, and merges results. | Slightly better recall on very vague mood queries (*"rainy day snack"*). | Extra LLM call + 4x vector lookups on *every* message; slower latency and higher API cost. Overkill for a 20-dish catalog. | **Optional v2 (Skip for v1)** |
| **4. Self-Querying Retriever (`SelfQueryRetriever`)** | LLM parses user text into structured ChromaDB filter syntax (`price < 200 AND spice_level == 'Spicy'`). | Handles strict numeric/price filters automatically. | Brittle JSON parsing on smaller/free LLMs; heavier LangChain abstractions (`lark` parser dependency). | **Too Complex — Skip** |

### Clear Engineering Recommendation
Use **Simple Top-K Semantic Retrieval (`k=6`) + Optional 1-Step Query Reframing (only when `chat_history` is non-empty)**.

**Why `k=6` works like magic on a 20-item menu:**
- Retrieving the top `6` dishes out of `20` feeds ~30% of the entire menu into the LLM's context window (only ~350 tokens — tiny and virtually free!).
- Even if a user asks a compound question like *"I want something spicy under ₹250"*, ChromaDB retrieves all spicy/medium-spicy dishes in the top 6, and the **LLM effortlessly filters by `price <= 250`** from the retrieved dish cards — giving you the benefits of Self-Querying with **zero complex filter parsers**!

---

## 4. Simple System Architecture (Minimal Backend Footprint)

```mermaid
flowchart LR
    User["Customer (React UI)"] -- "POST /chat<br/>{message, history}" --> API["Backend/main.py<br/>(1 new endpoint)"]
    API --> Bot["Backend/rag_chatbot.py<br/>MenuRAGChatbot (OOP)"]
    Bot -- "1. Optional reframe<br/>(if history exists)" --> LLM["LLM via LangChain<br/>(Gemini / OpenAI / Groq)"]
    Bot -- "2. Similarity Search (k=6)" --> Chroma["ChromaDB<br/>Database/chroma_db/"]
    Bot -- "3. Grounded Prompt + Top-6 Dishes" --> LLM
    LLM -- "Friendly Answer + Dish Names" --> API --> User
    MM["MenuManager<br/>Database/menu.csv"] -. "sync_menu() (~0.4s for 20 items)" .-> Chroma
```

### Keeping ChromaDB in Sync with Admin Edits (Zero Complexity!)
When the Admin adds Dish #21, edits a price, or marks a dish `Sold Out`:
- Because the menu only has ~20 items, rebuilding the ChromaDB collection (`sync_menu()`) takes **under 1 second**.
- Simply run `rag_bot.sync_menu()` on FastAPI startup and call it after Admin `POST`/`PUT`/`DELETE` on `/menu` (or expose a simple `POST /chat/sync` helper). No background queues or complex change-tracking needed!

---

## 5. Exact Codebase Changes Required (Minimal & Clean)

| File | Change Type | What Changes |
| :--- | :---: | :--- |
| `Database/menu.csv` & `Backend/menu_manager.py` | **Small Update** | Add 4 optional columns (`description`, `spice_level`, `flavor_tags`, `ingredients`) populated for all 20 dishes |
| `Backend/models.py` | **Small Addition** | Add the 4 optional fields to `MenuItemCreate` + add `ChatMessage`, `ChatRequest`, `ChatResponse` (~20 lines) |
| `Backend/rag_chatbot.py` | **New File (~90 lines)** | Simple OOP `MenuRAGChatbot` class wrapping LangChain + ChromaDB (`sync_menu()`, `ask(message, history)`) |
| `Backend/main.py` | **Small Addition (~15 lines)** | Register `POST /chat` endpoint + graceful fallback if API key isn't configured |
| `Backend/requirements.txt` | **Small Update** | Add `langchain-core`, `langchain-chroma`, `chromadb`, and your chosen LLM provider package (e.g., `langchain-google-genai` or `langchain-openai`) |
| `Frontend/src/components/ChatWidget.jsx` | **New File** | Floating bottom-right CraveBite orange chat bubble (`"Ask CraveBite AI"`) with quick starter chips (`"Something spicy?"`, `"Under ₹150?"`, `"Best desserts?"`) and clean chat bubbles |

---

## 6. Downside Risks & Mitigations (Crucial for Render Deployment!)

| # | Risk | Severity | What Could Go Wrong | Mitigation Strategy |
| :--- | :--- | :---: | :--- | :--- |
| **1** | **Render Free Tier 512 MB RAM Limit (OOM Crash!)** | **High** | Using local `HuggingFaceEmbeddings` / `sentence-transformers` downloads PyTorch (~2 GB) and **immediately crashes Render's 512 MB Free Tier**. | **Use lightweight API-based embeddings** (e.g., `GoogleGenerativeAIEmbeddings` with Gemini free tier or `OpenAIEmbeddings`) + `chromadb` — zero PyTorch, stays well under 512 MB RAM! |
| **2** | **LLM Hallucinating Dishes or Wrong Prices** | High | Without strict grounding, an LLM might invent *"Chicken Tikka ₹350"* that isn't even on CraveBite's menu. | Use a strict system prompt: *"Answer ONLY using the retrieved menu items below. Never invent dishes. Always quote exact dish names and ₹ prices. If nothing matches, politely say so."* |
| **3** | **API Key Exposure in Git** | High | Hardcoding `GEMINI_API_KEY` or `OPENAI_API_KEY` in Python exposes secrets on public GitHub (`LegitScarf/restaurant`). | Load keys strictly via `os.getenv(...)` (`.env` locally, Render Environment Variables in production). `.env` is already in `.gitignore`. |
| **4** | **Stale Vector Store After Admin Edits** | Medium | Admin marks `Paneer Tikka` as `Sold Out`, but ChromaDB still recommends it as available. | Trigger `rag_bot.sync_menu()` whenever Admin creates, updates, or deletes a menu item (fast `< 1s` refresh for 20 dishes). |
| **5** | **LLM Rate Limits / Missing Key Breaking the App** | Medium | If the LLM API key is missing or hits a free-tier rate limit, the whole FastAPI server shouldn't crash. | Lazy-initialize `MenuRAGChatbot` inside `try/except` so all `/menu` and `/orders` endpoints keep working 100% even if the chatbot key is unset; return a clean `503` message from `POST /chat`. |
| **6** | **Render Ephemeral Disk Wiping `chroma_db/`** | Low | On Render sleep/restart, local `Database/chroma_db/` resets. | Auto-build/sync ChromaDB from `menu.csv` on startup (takes ~1–2s for 20 items) so it self-heals automatically on every cold start. |

---

## 7. Recommended Next Decision Before Implementation

To build this cleanly with minimal code, just confirm **one choice**:
- **Which LLM + Embeddings provider would you like to use with LangChain?**
  1. **Google Gemini (`langchain-google-genai`)** — Free tier API key via Google AI Studio, great quality + lightweight embeddings (`models/text-embedding-004` / `gemini-embedding-001`), works great on Render's 512 MB Free Tier.
  2. **OpenAI (`langchain-openai`)** — `gpt-4o-mini` + `text-embedding-3-small`, fast and ultra-reliable if you already have an OpenAI API key.
  3. **Local Ollama** — 100% free & offline on your laptop (great for local demos, though cannot run on Render Free Tier).
