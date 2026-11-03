import numpy as np

from src.config import EMBEDDING_MODEL, EMBEDDING_REVISION


class Embedder:
    def __init__(self, offline: bool = False):
        try:
            import torch
            from sentence_transformers import SentenceTransformer

            torch.set_num_threads(4)
            self.model = SentenceTransformer(
                EMBEDDING_MODEL, revision=EMBEDDING_REVISION, device="cpu", local_files_only=offline
            )
        except Exception as exc:
            raise RuntimeError(
                "Cannot load the embedding model. Connect once to download all-MiniLM-L6-v2, "
                "or check the project cache before enabling offline mode."
            ) from exc

    def encode(self, texts: list[str]) -> np.ndarray:
        vectors = self.model.encode(
            texts, normalize_embeddings=True, show_progress_bar=False, convert_to_numpy=True
        )
        return np.ascontiguousarray(vectors, dtype=np.float32)
