"""TF-IDF RAG store for indexing and querying past chat sessions.

Uses scikit-learn TF-IDF vectorisation with cosine similarity.
No native extensions or model downloads required.
"""

import pickle
from pathlib import Path

import numpy as np
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity

from config import (
    CHROMA_DIR, RAG_CHUNK_SIZE, RAG_CHUNK_OVERLAP,
    RAG_TOP_K, RAG_SIMILARITY_THRESHOLD, SESSIONS_DIR,
)

STORE_FILE = CHROMA_DIR / "tfidf_store.pkl"


# ---------------------------------------------------------------------------
# Text utilities
# ---------------------------------------------------------------------------

def _chunk_text(text: str, chunk_size: int = RAG_CHUNK_SIZE, overlap: int = RAG_CHUNK_OVERLAP) -> list[str]:
    """Split text into overlapping word-count chunks."""
    words = text.split()
    chunks: list[str] = []
    i = 0
    while i < len(words):
        chunk = " ".join(words[i: i + chunk_size])
        if chunk.strip():
            chunks.append(chunk)
        i += chunk_size - overlap
    return chunks


def _parse_html_session(html_path: Path) -> list[dict]:
    """Extract {role, text} messages from a saved HTML session file."""
    from bs4 import BeautifulSoup
    try:
        text = html_path.read_text(encoding="utf-8")
    except OSError:
        return []

    soup = BeautifulSoup(text, "lxml")
    messages: list[dict] = []
    for bubble in soup.find_all("div", class_="msg-bubble"):
        parent = bubble.find_parent("div", class_="msg")
        if parent:
            classes = parent.get("class", [])
            role = "user" if "user" in classes else "assistant"
            content = bubble.get_text(separator=" ", strip=True)
            if content:
                messages.append({"role": role, "text": content})
    return messages


# ---------------------------------------------------------------------------
# RAG Store
# ---------------------------------------------------------------------------

class RAGStore:
    """
    TF-IDF vector store over saved HTML sessions.
    Persists to a single pickle file — no native extensions required.
    """

    def __init__(self):
        self._docs: list[str] = []
        self._metas: list[dict] = []
        self._indexed: set[str] = set()
        self._vectorizer = TfidfVectorizer(
            max_features=15000,
            ngram_range=(1, 2),
            sublinear_tf=True,
            min_df=1,
        )
        self._matrix = None   # sparse TF-IDF matrix
        self._fitted = False
        self._load()

    # ------------------------------------------------------------------
    # Persistence
    # ------------------------------------------------------------------

    def _load(self) -> None:
        if STORE_FILE.exists():
            try:
                with open(STORE_FILE, "rb") as f:
                    data = pickle.load(f)
                self._docs = data.get("docs", [])
                self._metas = data.get("metas", [])
                self._indexed = data.get("indexed", set())
                if self._docs:
                    self._matrix = self._vectorizer.fit_transform(self._docs)
                    self._fitted = True
            except Exception:
                # Corrupted store — start fresh
                pass

    def _save(self) -> None:
        STORE_FILE.parent.mkdir(parents=True, exist_ok=True)
        with open(STORE_FILE, "wb") as f:
            pickle.dump(
                {"docs": self._docs, "metas": self._metas, "indexed": self._indexed},
                f,
                protocol=pickle.HIGHEST_PROTOCOL,
            )

    def _refit(self) -> None:
        if self._docs:
            self._matrix = self._vectorizer.fit_transform(self._docs)
            self._fitted = True
        else:
            self._fitted = False

    # ------------------------------------------------------------------
    # Indexing
    # ------------------------------------------------------------------

    def index_session(self, html_path: Path) -> int:
        """
        Index a single HTML session into the TF-IDF store.
        Returns the number of new chunks added (0 if already indexed).
        """
        path_str = str(html_path.resolve())
        if path_str in self._indexed:
            return 0

        messages = _parse_html_session(html_path)
        if not messages:
            return 0

        full_text = " ".join(
            f"{m['role'].upper()}: {m['text']}" for m in messages
        )
        chunks = _chunk_text(full_text)
        if not chunks:
            return 0

        for chunk in chunks:
            self._docs.append(chunk)
            self._metas.append({"source": path_str, "filename": html_path.name})

        self._indexed.add(path_str)
        self._refit()
        self._save()
        return len(chunks)

    def index_all_sessions(self) -> int:
        """Index all un-indexed HTML sessions. Returns total new chunks added."""
        total = 0
        for html_file in sorted(SESSIONS_DIR.glob("*.html")):
            total += self.index_session(html_file)
        return total

    # ------------------------------------------------------------------
    # Querying
    # ------------------------------------------------------------------

    def query(self, text: str, n_results: int = RAG_TOP_K) -> list[str]:
        """
        Return the top-K most relevant past-session chunks for the given text.
        Filters by RAG_SIMILARITY_THRESHOLD (cosine similarity 0–1).
        """
        if not self._fitted or not self._docs:
            return []

        query_vec = self._vectorizer.transform([text])
        sims = cosine_similarity(query_vec, self._matrix)[0]

        top_indices = np.argsort(sims)[::-1][:n_results]
        return [
            self._docs[i]
            for i in top_indices
            if sims[i] >= RAG_SIMILARITY_THRESHOLD
        ]

    def total_chunks(self) -> int:
        return len(self._docs)

