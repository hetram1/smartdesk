import hashlib
import json
import os
from dataclasses import dataclass
from pathlib import Path

import faiss
from sklearn.feature_extraction.text import TfidfVectorizer

from src.config import EMBEDDING_MODEL, EMBEDDING_REVISION, MODELS, POLICIES
from src.document_loader import ALLOWED_EXTENSIONS, Passage, load_passages, validate_collection
from src.embeddings import Embedder


@dataclass(frozen=True)
class SearchHit:
    passage: Passage
    score: float
    lexical_score: float = 0.0


def policy_paths(directory: Path = POLICIES) -> list[Path]:
    if not directory.is_dir():
        return []
    return sorted(
        p for p in directory.iterdir() if p.is_file() and p.suffix.lower() in ALLOWED_EXTENSIONS
    )


def fingerprint(paths: list[Path]) -> str:
    digest = hashlib.sha256(
        f"v3|110|sentence-overlap-1|max-sentence-220|{EMBEDDING_MODEL}|{EMBEDDING_REVISION}".encode()
    )
    for path in sorted(paths):
        digest.update(path.name.encode())
        digest.update(path.read_bytes())
    return digest.hexdigest()


class Retriever:
    def __init__(
        self,
        embedder: Embedder,
        paths: list[Path] | None = None,
        cache_dir: Path = MODELS / "indexes",
        rebuild: bool = False,
    ):
        self.embedder = embedder
        paths = validate_collection(policy_paths() if paths is None else paths)
        if not paths:
            raise ValueError("No policies found. Add a policy document first.")
        self.fingerprint = fingerprint(paths)
        cache_dir.mkdir(parents=True, exist_ok=True)
        index_path = cache_dir / f"{self.fingerprint}.faiss"
        meta_path = cache_dir / f"{self.fingerprint}.json"
        try:
            if rebuild or not index_path.exists() or not meta_path.exists():
                raise FileNotFoundError
            self.passages = [Passage(**p) for p in json.loads(meta_path.read_text("utf-8"))]
            self.index = faiss.read_index(str(index_path))
            if self.index.ntotal != len(self.passages) or self.index.d != 384:
                raise ValueError("Inconsistent index metadata")
        except (FileNotFoundError, ValueError, RuntimeError, KeyError, TypeError):
            self.passages = load_passages(paths)
            vectors = embedder.encode([f"{p.section}. {p.text}" for p in self.passages])
            self.index = faiss.IndexFlatIP(vectors.shape[1])
            self.index.add(vectors)
            # Each process writes a unique temporary file before replacing the cache.
            temporary = index_path.with_suffix(f".{os.getpid()}.tmp")
            faiss.write_index(self.index, str(temporary))
            temporary.replace(index_path)
            temporary = meta_path.with_suffix(f".{os.getpid()}.tmp")
            temporary.write_text(json.dumps([p.to_dict() for p in self.passages]), "utf-8")
            temporary.replace(meta_path)
        self.lexical = TfidfVectorizer(stop_words="english", ngram_range=(1, 2))
        self.lexical_matrix = self.lexical.fit_transform(
            [f"{p.section}. {p.text}" for p in self.passages]
        )

    def search(self, query: str, k: int = 3) -> list[SearchHit]:
        from src.evidence import normalize_query

        query = normalize_query(query)
        query_vectors = self.embedder.encode([query])
        scores, indices = self.index.search(query_vectors, min(k * 3, self.index.ntotal))
        lexical = (self.lexical.transform([query]) @ self.lexical_matrix.T).toarray()[0]
        dense = {int(i): float(score) for score, i in zip(scores[0], indices[0]) if i >= 0}
        candidates = set(dense) | set(lexical.argsort()[-min(k * 3, len(lexical)) :])
        hits = []
        for i in sorted(candidates):
            if i not in dense:
                dense[i] = float(self.index.reconstruct(int(i)) @ query_vectors[0])
            hits.append(SearchHit(self.passages[i], dense[i], float(lexical[i])))
        # Lexical overlap rescues specific policy conditions that dense search can miss.
        return sorted(
            hits, key=lambda h: (0.4 * h.score + 0.6 * h.lexical_score, h.passage.id), reverse=True
        )[:k]

    def search_facet(self, facet, k: int = 6) -> list[SearchHit]:
        """Prefer an identified policy section; arbitrary uploaded headings still use retrieval."""
        hits = self.search(facet.query, k=k)
        exact = [
            h for h in hits if h.passage.section.casefold() == (facet.section or "").casefold()
        ]
        return exact or hits
