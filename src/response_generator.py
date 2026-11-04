from dataclasses import asdict, dataclass, field

from src.evidence import evidence_units, relevant_sentences
from src.llm_service import GroundedReply, LLMService
from src.retriever import SearchHit


@dataclass
class EvidenceQuote:
    passage_id: str
    document: str
    section: str
    page: int | None
    quote: str
    retrieval_similarity: float
    spans: list[str] = field(default_factory=list)


@dataclass
class Response:
    category: str
    department: str
    classifier_confidence: float
    needs_human_review: bool
    answer: str
    mode: str
    abstained: bool = False
    review_reasons: list[str] = field(default_factory=list)
    sources: list[EvidenceQuote] = field(default_factory=list)
    retrieved_evidence: list[dict] = field(default_factory=list)
    question: str = ""
    response_kind: str = "policy"
    secondary_categories: list[str] = field(default_factory=list)
    grounding: str = "extractive traceability"
    timings: dict[str, float] = field(default_factory=dict)
    partial: bool = False
    claim_checks: list[dict] = field(default_factory=list)
    policy_topics: list[str] = field(default_factory=list)
    missing_policy_topics: list[str] = field(default_factory=list)
    classifier_margin: float = 0.0
    classifier_alternatives: list[tuple[str, float]] = field(default_factory=list)

    def to_dict(self) -> dict:
        return asdict(self)


def generate_response(
    message: str, category: str, hits: list[SearchHit], llm: LLMService
) -> tuple[str, list[EvidenceQuote], str, bool, str | None]:
    mode, warning, opening = "extractive", None, ""
    chosen = hits
    if llm.mode != "extractive":
        try:
            reply = llm.generate(message, category, hits)
            if reply.abstain:
                return (
                    "I could not find enough information in these policies. Please contact "
                    "Northstar Shop support for a human review.",
                    [],
                    llm.mode,
                    True,
                    None,
                )
            if isinstance(reply, GroundedReply):
                units = {u.id: u for u in evidence_units(hits, message)}
                used = []
                for claim in reply.claims:
                    for key in claim.evidence_ids:
                        if units[key].hit not in used:
                            used.append(units[key].hit)
                source_numbers = {h.passage.id: i + 1 for i, h in enumerate(used)}
                sources = []
                for h in used:
                    spans = list(
                        dict.fromkeys(
                            units[key].text
                            for claim in reply.claims
                            for key in claim.evidence_ids
                            if units[key].hit.passage.id == h.passage.id
                        )
                    )
                    sources.append(
                        EvidenceQuote(
                            h.passage.id,
                            h.passage.document,
                            h.passage.section,
                            h.passage.page,
                            " ".join(spans),
                            h.score,
                            spans,
                        )
                    )
                lines = [reply.opening]
                for claim in reply.claims:
                    numbers = sorted(
                        {source_numbers[units[key].hit.passage.id] for key in claim.evidence_ids}
                    )
                    lines.append(claim.text + " " + " ".join(f"[{n}]" for n in numbers))
                return "\n\n".join(lines), sources, f"{llm.mode} (claim-validated)", False, None
            ids = [item.passage_id for item in reply.evidence]
            chosen = [next(h for h in hits if h.passage.id == source_id) for source_id in ids]
            opening, mode = reply.opening, f"{llm.mode} (validated quotations)"
        except Exception as exc:
            # Never include provider errors in the reply: they may contain sensitive details.
            warning = "LLM unavailable or output rejected; used the extractive fallback"
            llm.last_error_code = type(exc).__name__
    sources = []
    for h in chosen:
        spans = relevant_sentences(h, message)
        if spans:
            sources.append(
                EvidenceQuote(
                    h.passage.id,
                    h.passage.document,
                    h.passage.section,
                    h.passage.page,
                    " ".join(spans),
                    h.score,
                    spans,
                )
            )
    paragraphs = [opening] if opening else []
    for i, source in enumerate(sources, 1):
        paragraphs.append(f"{source.quote} [{i}]")
    return "\n\n".join(paragraphs), sources, mode, False, warning
