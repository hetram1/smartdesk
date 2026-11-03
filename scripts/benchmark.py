import json
import statistics
import tempfile
import time
from pathlib import Path

from src.classifier import Classifier
from src.config import REPORTS
from src.embeddings import Embedder
from src.pipeline import SupportPipeline
from src.retriever import Retriever


def main():
    start = time.perf_counter()
    classifier, embedder = Classifier(), Embedder(offline=True)
    model_load = time.perf_counter() - start
    with tempfile.TemporaryDirectory(prefix="smartdesk-benchmark-") as directory:
        start = time.perf_counter()
        retriever = Retriever(embedder, cache_dir=Path(directory))
        indexing = time.perf_counter() - start
        start = time.perf_counter()
        reused = Retriever(embedder, cache_dir=Path(directory))
        cache_load = time.perf_counter() - start
        pipeline = SupportPipeline(classifier, reused)
        questions = [
            "How do I reset my password?",
            "I was charged twice",
            "How long does an approved refund take?",
            "My delivery is late",
            "How do I cancel my subscription renewal?",
        ]
        retrieval, responses = [], []
        for question in questions * 2:
            start = time.perf_counter()
            retriever.search(question)
            retrieval.append((time.perf_counter() - start) * 1000)
            responses.append(pipeline.analyze(question).timings["total_ms"])
        payload = {
            "hardware": "Intel Core i5-13450HX; 16 GB RAM; CPU-only; four Torch threads",
            "model_load_seconds": model_load,
            "fresh_policy_index_seconds": indexing,
            "persisted_index_load_seconds": cache_load,
            "passages": len(retriever.passages),
            "retrieval_median_ms": statistics.median(retrieval),
            "retrieval_max_ms": max(retrieval),
            "extractive_response_median_ms": statistics.median(responses),
            "extractive_response_max_ms": max(responses),
            "queries": len(responses),
            "scope": "Single local process; cached weights; no concurrency/load-testing claim",
        }
    (REPORTS / "performance.json").write_text(json.dumps(payload, indent=2), "utf-8")
    print(json.dumps(payload, indent=2))


if __name__ == "__main__":
    main()
