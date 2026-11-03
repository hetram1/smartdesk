from dataclasses import asdict, dataclass, field

from src.llm_service import LLMService
from src.retriever import SearchHit


@dataclass
class EvidenceQuote:
    passage_id: str
    document: str
    section: str
    page: int | None
    quote: str
    retrieval_similarity: float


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

    def to_dict(self) -> dict:
        return asdict(self)


def generate_response(message: str, category: str, hits: list[SearchHit], llm: LLMService
                      ) -> tuple[str, list[EvidenceQuote], str, bool, str | None]:
    mode, warning, opening = "extractive", None, "Here is the relevant Northstar Shop policy."
    chosen = hits[:1]
    if llm.mode != "extractive":
        try:
            reply = llm.generate(message, category, hits)
            if reply.abstain:
                return ("I could not find enough information in these policies. Please contact "
                        "Northstar Shop support for a human review.", [], llm.mode, True, None)
            ids = [item.passage_id for item in reply.evidence]
            chosen = [next(h for h in hits if h.passage.id == source_id) for source_id in ids]
            opening, mode = reply.opening, f"{llm.mode} (validated quotations)"
        except Exception:
            # Never include provider errors in the reply: they may contain sensitive details.
            warning = "LLM unavailable or output rejected; used the extractive fallback"
    sources = [EvidenceQuote(h.passage.id, h.passage.document, h.passage.section,
                             h.passage.page, h.passage.text, h.score) for h in chosen]
    paragraphs = [opening]
    for i, source in enumerate(sources, 1):
        paragraphs.append(f"{source.quote} [{i}]")
    paragraphs.append("I cannot check your personal account or confirm a transaction status.")
    return "\n\n".join(paragraphs), sources, mode, False, warning
