import os
from typing import Optional

from dotenv import load_dotenv
from langchain_core.documents import Document
from langchain_core.embeddings import Embeddings
from sklearn.feature_extraction.text import TfidfVectorizer

try:
    from Backend.menu_manager import MenuManager
except ImportError:
    from menu_manager import MenuManager

load_dotenv()

DEFAULT_CHROMA_DIR = os.path.abspath(
    os.path.join(os.path.dirname(__file__), "..", "Database", "chroma_db")
)
EMBEDDING_MODEL_NAME = "sentence-transformers/all-MiniLM-L6-v2"


class LocalTfidfEmbeddings(Embeddings):
    """100% offline scikit-learn TF-IDF embeddings for ChromaDB (zero HuggingFace downloads)."""

    def __init__(self):
        self.vectorizer = TfidfVectorizer(
            lowercase=True,
            stop_words="english",
            ngram_range=(1, 2),
            sublinear_tf=True,
        )
        self._fitted = False

    def fit(self, texts: list[str]) -> None:
        if texts:
            self.vectorizer.fit(texts)
            self._fitted = True

    def embed_documents(self, texts: list[str]) -> list[list[float]]:
        if not self._fitted:
            self.fit(texts)
        matrix = self.vectorizer.transform(texts)
        return matrix.toarray().tolist()

    def embed_query(self, text: str) -> list[float]:
        if not self._fitted:
            return [0.0]
        matrix = self.vectorizer.transform([text])
        return matrix.toarray()[0].tolist()


def build_dish_document(item: dict) -> Document:
    """Convert a menu item dictionary into a LangChain Document with structured metadata."""
    page_content = (
        f"Dish Name: {item['name']}. "
        f"Category: {item['category']}. "
        f"Price: ₹{float(item['price']):.0f}. "
        f"Spice Level: {item.get('spice_level') or 'Unspecified'}. "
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


class MenuRAGChatbot:
    """Simple LangChain + ChromaDB RAG chatbot for CraveBite (corporate-firewall friendly)."""

    def __init__(
        self,
        menu_manager: MenuManager,
        persist_directory: str = DEFAULT_CHROMA_DIR,
    ):
        self.menu_manager = menu_manager
        self.persist_directory = persist_directory
        self.embeddings = None
        self.embedding_backend: str = ""
        self.vectorstore = None
        self.llm = None
        self.init_error: Optional[str] = None
        self._initialize()

    def _build_embeddings(self) -> Embeddings:
        """
        Choose the best available local/sanctioned embeddings without hanging on blocked networks:
        1) Cached local sentence-transformers (all-MiniLM-L6-v2) if already present locally
        2) Capgemini OpenAI-compatible embeddings if GENAI_EMBEDDING_MODEL is set in .env
        3) 100% offline scikit-learn TF-IDF embeddings (works immediately behind any firewall)
        """
        # 1) Try locally cached sentence-transformers (no network call)
        try:
            from langchain_huggingface import HuggingFaceEmbeddings

            emb = HuggingFaceEmbeddings(
                model_name=EMBEDDING_MODEL_NAME,
                model_kwargs={"local_files_only": True},
            )
            self.embedding_backend = "sentence-transformers (local cache)"
            return emb
        except Exception:
            pass

        # 2) Optional Capgemini OpenAI-compatible embeddings if configured
        emb_model = os.getenv("GENAI_EMBEDDING_MODEL")
        if emb_model:
            from langchain_openai import OpenAIEmbeddings

            self.embedding_backend = f"OpenAIEmbeddings ({emb_model})"
            return OpenAIEmbeddings(
                api_key=os.getenv("GENAI_API_KEY"),
                base_url=os.getenv("GENAI_BASE_URL"),
                model=emb_model,
            )

        # 3) Reliable 100% offline local TF-IDF embeddings for ChromaDB
        self.embedding_backend = "LocalTfidfEmbeddings (100% offline)"
        return LocalTfidfEmbeddings()

    def _initialize(self) -> None:
        """Initialize ChromaDB vector store and Capgemini ChatOpenAI connection."""
        api_key = os.getenv("GENAI_API_KEY")
        base_url = os.getenv("GENAI_BASE_URL")
        model = os.getenv("GENAI_MODEL")

        if not (api_key and base_url and model):
            self.init_error = (
                "LLM credentials missing. Please set GENAI_API_KEY, GENAI_BASE_URL, "
                "and GENAI_MODEL in your local .env file."
            )
            return

        try:
            from langchain_chroma import Chroma
            from langchain_openai import ChatOpenAI

            self.embeddings = self._build_embeddings()
            os.makedirs(self.persist_directory, exist_ok=True)
            self.llm = ChatOpenAI(
                api_key=api_key,
                base_url=base_url,
                model=model,
                temperature=0.3,
            )

            # Use a collection name scoped to the active embedding backend so dimensions never clash
            col_suffix = "tfidf" if isinstance(self.embeddings, LocalTfidfEmbeddings) else "dense"
            self.vectorstore = Chroma(
                collection_name=f"cravebite_menu_{col_suffix}",
                embedding_function=self.embeddings,
                persist_directory=self.persist_directory,
            )
            self.sync_menu()
        except Exception as exc:
            self.init_error = f"RAG initialization error: {exc}"

    @property
    def is_ready(self) -> bool:
        return self.vectorstore is not None and self.llm is not None

    def sync_menu(self) -> int:
        """Rebuild/upsert all current menu dishes into ChromaDB with deterministic IDs."""
        if self.vectorstore is None:
            return 0

        items = self.menu_manager.get_all_items()
        docs = [build_dish_document(item) for item in items]
        current_ids = [f"dish_{item['id']}" for item in items]

        # If using TF-IDF, refit vocabulary on the current menu and refresh all vectors cleanly
        if isinstance(self.embeddings, LocalTfidfEmbeddings):
            self.embeddings.fit([d.page_content for d in docs])
            existing = self.vectorstore.get()
            old_ids = existing.get("ids", [])
            if old_ids:
                self.vectorstore.delete(ids=old_ids)
            if docs:
                self.vectorstore.add_documents(documents=docs, ids=current_ids)
            return len(items)

        existing = self.vectorstore.get()
        existing_ids = set(existing.get("ids", []))
        stale_ids = list(existing_ids - set(current_ids))
        if stale_ids:
            self.vectorstore.delete(ids=stale_ids)

        if docs:
            self.vectorstore.add_documents(documents=docs, ids=current_ids)

        return len(items)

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

    def ask(self, message: str, history: Optional[list[dict]] = None) -> dict:
        """Retrieve top matching available dishes from ChromaDB and generate a grounded reply."""
        if not self.is_ready:
            raise RuntimeError(self.init_error or "RAG chatbot is not initialized.")

        search_query = self._reframe_query(message, history or [])
        docs = self.vectorstore.similarity_search(
            query=search_query,
            k=6,
            filter={"available": True},
        )

        if not docs:
            return {
                "answer": "Sorry, I couldn't find any currently available dishes matching that request. Try asking about Starters, Main Courses, Desserts, or Beverages!",
                "matched_dishes": [],
            }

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
