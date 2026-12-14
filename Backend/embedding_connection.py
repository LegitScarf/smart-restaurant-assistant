"""
embedding_connection.py
-----------------------
Our own EMBEDDING class (the trainer's custom class) + the ready object  ->  embeddings

Why a custom class? The OpenAI embedding class cannot be used on our laptops,
so we call the platform's "/embeddings" web address ourselves with the requests library.
LangChain only needs two methods from an embedding object:
    embed_documents(list of texts) -> list of vectors
    embed_query(text)              -> one vector

.env values used:  MY_API_KEY / GENAI_API_KEY, MY_BASE_URL / GENAI_BASE_URL, and MY_EMBED_MODEL
"""
import os
import requests
from dotenv import load_dotenv
from langchain_core.embeddings import Embeddings

load_dotenv()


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

    def embed_documents(self, texts: list[str]) -> list[list[float]]:
        """Embed many texts (one request per text - easy to follow)."""
        vectors = []
        for text in texts:
            vectors.append(self._create_embedding(text))
        return vectors

    def embed_query(self, text: str) -> list[float]:
        """Embed one question typed by the user."""
        return self._create_embedding(text)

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


# The ready object that RAG files can import (safely initialized to None if .env is unset)
embeddings = None
try:
    embeddings = CGGenerativeEngineEmbeddings()
except Exception as error:
    print("Embedding setup problem:", error)
