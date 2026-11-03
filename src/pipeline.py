import os
from pathlib import Path

from src.classifier import Classifier
from src.config import RETRIEVAL_MIN_SCORE
from src.embeddings import Embedder
from src.guardrails import inspect_message, safe_evidence
from src.llm_service import LLMService
from src.preprocessing import validate_message
from src.response_generator import Response, generate_response
from src.retriever import Retriever


class SupportPipeline:
    def __init__(self, classifier: Classifier, retriever: Retriever,
                 llm: LLMService | None = None):
        self.classifier, self.retriever = classifier, retriever
        self.llm = llm or LLMService()

    @classmethod
    def load(cls, paths: list[Path] | None = None, cache_dir: Path | None = None,
             mode: str = "extractive", model: str | None = None, rebuild: bool = False):
        classifier = Classifier()
        embedder = Embedder(offline=os.getenv("SMARTDESK_OFFLINE") == "1")
        kwargs = {"cache_dir": cache_dir} if cache_dir else {}
        return cls(classifier, Retriever(embedder, paths, rebuild=rebuild, **kwargs),
                   LLMService(mode, model))

    def analyze(self, message: str) -> Response:
        message = validate_message(message)
        prediction = self.classifier.predict(message)
        reasons = ["Classifier score below validation-selected threshold"] if prediction.needs_review else []
        hits = self.retriever.search(message, k=3)
        retrieved = [{**h.passage.to_dict(), "similarity": h.score,
                      "lexical_similarity": h.lexical_score} for h in hits]
        decision = inspect_message(message)
        if decision.answer:
            return Response(prediction.category, prediction.department, prediction.confidence,
                            True, decision.answer, "safety abstention", True,
                            reasons + [decision.reason], retrieved_evidence=retrieved)
        clean = safe_evidence(hits)
        eligible = [h for h in clean if h.score >= RETRIEVAL_MIN_SCORE or h.lexical_score >= 0.18]
        if len(clean) != len(hits):
            reasons.append("Suspicious policy text excluded from evidence")
        if not eligible:
            return Response(prediction.category, prediction.department, prediction.confidence,
                            True, "I could not find relevant information in the available policies. "
                            "Please contact Northstar Shop support for a human review.",
                            "extractive", True, reasons + ["Insufficient policy evidence"],
                            retrieved_evidence=retrieved)
        # Do not dilute the response with unrelated low-ranked passages.
        selected = eligible[:2]
        answer, sources, mode, abstained, warning = generate_response(
            message, prediction.category, selected, self.llm)
        if warning:
            reasons.append(warning)
        if abstained:
            reasons.append("Generator found insufficient evidence")
        return Response(prediction.category, prediction.department, prediction.confidence,
                        bool(reasons), answer, mode, abstained, reasons, sources, retrieved)
