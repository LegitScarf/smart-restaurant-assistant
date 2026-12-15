import os
import sys
from typing import Optional

from dotenv import load_dotenv
from langchain_core.documents import Document

BACKEND_DIR = os.path.dirname(os.path.abspath(__file__))
if BACKEND_DIR not in sys.path:
    sys.path.insert(0, BACKEND_DIR)

from embedding_connection import CGGenerativeEngineEmbeddings, _clean_env
from menu_manager import MenuManager

load_dotenv()

DEFAULT_CHROMA_DIR = os.path.abspath(
    os.path.join(os.path.dirname(__file__), "..", "Database", "chroma_db")
)
CHROMA_COLLECTION_NAME = "cravebite_menu_titan"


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

    def _initialize(self) -> None:
        """Initialize ChromaDB vector store with Capgemini embeddings and ChatOpenAI LLM."""
        api_key = _clean_env(os.getenv("MY_API_KEY") or os.getenv("GENAI_API_KEY"))
        base_url = _clean_env(os.getenv("MY_BASE_URL") or os.getenv("GENAI_BASE_URL")).rstrip("/")
        model = _clean_env(os.getenv("MY_MODEL") or os.getenv("GENAI_MODEL"))
        embed_model = _clean_env(os.getenv("MY_EMBED_MODEL"), "amazon.titan-embed-text-v2:0")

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
                timeout=25,
                max_retries=1,
            )

            self.vectorstore = Chroma(
                collection_name=CHROMA_COLLECTION_NAME,
                embedding_function=self.embeddings,
                persist_directory=self.persist_directory,
            )
            self.sync_menu()
        except Exception as exc:
            self.init_error = f"RAG initialization error: {exc}"

    @property
    def is_ready(self) -> bool:
        return (
            self.vectorstore is not None
            and self.llm is not None
            and self.init_error is None
        )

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
            k=10,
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
