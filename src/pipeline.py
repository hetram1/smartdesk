import os
import re
import time
from pathlib import Path

from src.classifier import Classifier
from src.embeddings import Embedder
from src.evidence import (
    needs_clarification,
    policy_conflicts,
    request_facets,
    requested_details,
    sufficient,
)
from src.guardrails import inspect_message, safe_evidence
from src.llm_service import LLMService
from src.preprocessing import validate_message
from src.response_generator import Response, generate_response
from src.retriever import Retriever


class SupportPipeline:
    def __init__(self, classifier: Classifier, retriever: Retriever, llm: LLMService | None = None):
        self.classifier, self.retriever = classifier, retriever
        self.llm = llm or LLMService()
        self.conflicts = policy_conflicts(retriever.passages)

    @classmethod
    def load(
        cls,
        paths: list[Path] | None = None,
        cache_dir: Path | None = None,
        mode: str = "extractive",
        model: str | None = None,
        rebuild: bool = False,
    ):
        classifier = Classifier()
        embedder = Embedder(offline=os.getenv("SMARTDESK_OFFLINE") == "1")
        kwargs = {"cache_dir": cache_dir} if cache_dir else {}
        return cls(
            classifier,
            Retriever(embedder, paths, rebuild=rebuild, **kwargs),
            LLMService(mode, model),
        )

    def analyze(self, message: str) -> Response:
        start = time.perf_counter()
        message = validate_message(message)
        self.llm.last_raw, self.llm.last_error_code, self.llm.last_claim_checks = None, None, []
        prediction = self.classifier.predict(message)
        classification_done = time.perf_counter()
        reasons = (
            ["Classifier score or margin below the review threshold"]
            if prediction.needs_review
            else []
        )
        facets = request_facets(message)
        categories = list(dict.fromkeys(f.category for f in facets))
        if categories and prediction.category not in categories:
            reasons.append(
                "The classifier route differs from the policy topics; confirm the department"
            )
        mixed = len(categories) > 1
        secondary = [c for c in categories if c != prediction.category] if mixed else []
        if mixed:
            reasons.append("Multiple policy topics require an agent to confirm routing")
        elif len(facets) > 1:
            reasons.append("Multiple policy requests require an agent to confirm completeness")
        raw_hits = self.retriever.search(message, k=3)
        all_hits = {h.passage.id: h for h in raw_hits}
        selected, missing = [], []
        decision = inspect_message(message)
        if not decision.answer or decision.kind == "private_state":
            for facet in facets:
                hits = self.retriever.search_facet(facet)
                all_hits.update({h.passage.id: h for h in hits})
                eligible = [h for h in safe_evidence(hits) if sufficient(h, facet.query)]
                if eligible:
                    if eligible[0].passage.id not in {h.passage.id for h in selected}:
                        selected.append(eligible[0])
                else:
                    missing.append(facet.name)
            if not facets:
                selected = [h for h in safe_evidence(raw_hits) if sufficient(h, message)][:1]
                if selected and selected[0].score < 0.58:
                    selected = []
                reasons.append("The message does not clearly match a trained support topic")
            details = requested_details(message)
            if details:
                detail_hits = self.retriever.search(message, k=6)
                all_hits.update({h.passage.id: h for h in detail_hits})
                matched = []
                for name, pattern in details:
                    candidates = [
                        h
                        for h in safe_evidence(detail_hits)
                        if re.search(pattern, h.passage.text, re.IGNORECASE)
                        and sufficient(h, message)
                    ]
                    if candidates:
                        matched.append(candidates[0])
                    else:
                        missing.append(name)
                # A broad price/security/return paragraph cannot answer a missing specific feature.
                if not re.search(r"\band\b|\balso\b|;", message, re.IGNORECASE):
                    selected = matched
                else:
                    selected = matched + [
                        h
                        for h in selected
                        if not any(
                            f.section == h.passage.section and f.name == "subscription_billing"
                            for f in facets
                        )
                    ]
        selected = list({h.passage.id: h for h in selected}.values())[:6]
        retrieved = [
            {
                **h.passage.to_dict(),
                "similarity": h.score,
                "lexical_similarity": h.lexical_score,
                "primary_rank": next(
                    (i + 1 for i, raw in enumerate(raw_hits) if raw.passage.id == h.passage.id),
                    None,
                ),
            }
            for h in all_hits.values()
        ]
        if len(safe_evidence(list(all_hits.values()))) != len(all_hits):
            reasons.append("Suspicious policy instructions were excluded")
        retrieval_done = time.perf_counter()

        def result(
            answer: str,
            sources=None,
            mode="extractive",
            abstained=False,
            kind="policy",
            partial=False,
        ) -> Response:
            return Response(
                category=prediction.category,
                department=prediction.department,
                classifier_confidence=prediction.confidence,
                needs_human_review=bool(reasons) or abstained,
                answer=answer,
                mode=mode,
                abstained=abstained,
                review_reasons=list(dict.fromkeys(reasons)),
                sources=sources or [],
                retrieved_evidence=retrieved,
                question=message,
                response_kind=kind,
                secondary_categories=secondary,
                partial=partial,
                grounding="Source-linked claims screened by exact-match/NLI checks; agent review required"
                if "claim-validated" in mode
                else "Exact sentence traceability; relevance is heuristic",
                claim_checks=self.llm.last_claim_checks if "claim-validated" in mode else [],
                policy_topics=[f.name for f in facets],
                missing_policy_topics=missing,
                classifier_margin=prediction.margin,
                classifier_alternatives=list(prediction.alternatives),
                timings={
                    "classification_ms": round((classification_done - start) * 1000, 2),
                    "retrieval_ms": round((retrieval_done - classification_done) * 1000, 2),
                    "generation_ms": round((time.perf_counter() - retrieval_done) * 1000, 2),
                    "total_ms": round((time.perf_counter() - start) * 1000, 2),
                },
            )

        if decision.answer and decision.kind != "private_state":
            reasons.append(decision.reason)
            return result(
                decision.answer, mode="safety abstention", abstained=True, kind=decision.kind
            )
        if needs_clarification(message) and not any(f.name == "capabilities" for f in facets):
            reasons.append("There is not enough detail to identify the requested policy")
            return result(
                "Could you clarify what happened and what you need help with—for example, "
                "a failed payment, a refund timeline, or a delivery issue? Please do not "
                "include passwords or full card details.",
                abstained=True,
                kind="clarification",
            )
        selected_ids = {h.passage.id for h in selected}
        conflicts = [c for c in self.conflicts if c[0] in selected_ids or c[1] in selected_ids]
        if conflicts:
            reasons.append(
                "Conflicting policy values: " + "; ".join(sorted({c[2] for c in conflicts}))
            )
            return result(
                "The available policies contain conflicting rules for this question. "
                "I cannot choose a reliable rule. Please ask a support agent to confirm "
                "which policy is current before making a commitment.",
                abstained=True,
                kind="policy_conflict",
            )
        if not selected:
            reasons.append("Insufficient relevant policy evidence")
            return result(
                decision.answer
                or "I could not find enough policy evidence to answer that "
                "question. Please contact Northstar Shop support for a human review.",
                abstained=True,
                kind=decision.kind if decision.answer else "unsupported",
            )
        if missing:
            reasons.append("Some requested policy conditions were not found: " + ", ".join(missing))
        # Private state is never sent to an LLM; provide only clearly labeled policy guidance.
        service = LLMService() if decision.kind == "private_state" else self.llm
        answer, sources, mode, abstained, warning = generate_response(
            message, prediction.category, selected, service
        )
        if warning:
            reasons.append(warning)
        if "claim-validated" in mode:
            reasons.append(
                "Generated paraphrases passed automated checks; semantic review is still required"
            )
        if decision.kind == "private_state":
            reasons.append(decision.reason)
            return result(
                decision.answer + "\n\nPolicy guidance (not your live status):\n\n" + answer,
                sources,
                mode,
                True,
                "private_state",
                partial=True,
            )
        if missing:
            answer += "\n\nI could not verify every part of your request from the available policies; please ask support to review it."
        if abstained:
            reasons.append("The generator found insufficient evidence")
        return result(answer, sources, mode, abstained or bool(missing), partial=bool(missing))
