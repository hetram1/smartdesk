"""Conservative source-linked claim checks; NLI is a screen, not a proof."""

import re
from functools import lru_cache

import numpy as np

from src.config import NLI_MODEL, NLI_REVISION
from src.evidence import EvidenceUnit


@lru_cache(maxsize=1)
def nli_model():
    from sentence_transformers import CrossEncoder

    try:
        return CrossEncoder(
            NLI_MODEL, revision=NLI_REVISION, device="cpu", local_files_only=True, max_length=512
        )
    except Exception as exc:
        raise RuntimeError(
            "Optional NLI verifier is not cached; use extraction or run local-model setup."
        ) from exc


def numeric_tokens(text: str) -> set[str]:
    return set(re.findall(r"\d+(?:[.,]\d+)?", text.replace("–", "-")))


def verify_claims(claims: list, units: list[EvidenceUnit]) -> list[dict]:
    allowed = {u.id: u for u in units}
    checks, pairs, exact = [], [], []
    for claim in claims:
        if not claim.evidence_ids or len(set(claim.evidence_ids)) != len(claim.evidence_ids):
            raise ValueError("A claim needs unique evidence IDs.")
        if any(key not in allowed for key in claim.evidence_ids):
            raise ValueError("Generated source ID does not exist.")
        evidence = " ".join(allowed[key].text for key in claim.evidence_ids)
        if numeric_tokens(claim.text) - numeric_tokens(evidence):
            raise ValueError("Generated number is absent from its evidence.")
        if re.search(
            r"\b(i|we)\b.{0,15}\b(checked|approved|issued|processed|cancelled|accessed)|"
            r"\byour (refund|order|payment) (?:is|was|has(?: already)?(?: been)?) "
            r"(?:approved|processed|sent|shipped|delivered|dispatched)",
            claim.text,
            re.IGNORECASE,
        ):
            raise ValueError("Generated account action or guarantee is not allowed.")
        if re.search(r"\bguarantee(?:d)?\b", claim.text, re.I) and not re.search(
            r"not (?:necessarily )?guarantee|no guarantee|cannot guarantee|not a guarantee|does not guarantee",
            claim.text,
            re.I,
        ):
            raise ValueError("Generated guarantee is not allowed.")
        if re.search(
            r"\b(may|normally|estimate|subject to)\b", evidence, re.IGNORECASE
        ) and re.search(r"\b(will|definitely|always)\b", claim.text, re.IGNORECASE):
            raise ValueError("Generated wording strengthens a conditional policy.")
        if (
            "business days" in evidence.lower()
            and numeric_tokens(claim.text)
            and "business days" not in claim.text.lower()
        ):
            raise ValueError("Business-day qualifier was dropped.")
        if (
            re.search(r"approv", evidence, re.IGNORECASE)
            and re.search(r"\d", claim.text)
            and not re.search(r"approv", claim.text, re.IGNORECASE)
        ):
            raise ValueError("Approval condition was dropped.")
        sections = ", ".join(
            dict.fromkeys(allowed[key].hit.passage.section for key in claim.evidence_ids)
        )
        pairs.append((sections + ": " + evidence, claim.text))
        exact.append(
            claim.text == evidence
            or any(claim.text == allowed[key].text for key in claim.evidence_ids)
        )
    if not claims:
        return []
    pending = [pair for pair, copied in zip(pairs, exact) if not copied]
    scores = (
        iter(np.asarray(nli_model().predict(pending, apply_softmax=True))) if pending else iter([])
    )
    for claim, copied in zip(claims, exact):
        score = next(scores) if not copied else None
        if score is not None and (score[1] < 0.80 or score[0] > 0.08):
            raise ValueError("Generated claim did not pass the entailment screen.")
        checks.append(
            {
                "text": claim.text,
                "evidence_ids": claim.evidence_ids,
                "method": "exact sentence" if copied else "NLI entailment screen",
                "entailment_score": round(float(score[1]), 4) if score is not None else None,
            }
        )
    # Numeric and restrictive conditions selected for the question must survive the draft.
    critical = [
        u
        for u in units
        if re.search(r"\d|\b(only|not|cannot|excluded|unless|subject to)\b", u.text, re.IGNORECASE)
    ]
    for unit in critical:
        relevant = [c for c in claims if unit.id in c.evidence_ids]
        if not relevant:
            raise ValueError("A selected policy condition was not cited.")
        if any(unit.text == claim.text for claim in relevant):
            continue
        # NLI is a sentence-pair model: compare each claim, not a concatenated paragraph.
        coverage = np.asarray(
            nli_model().predict(
                [(unit.hit.passage.section + ": " + c.text, unit.text) for c in relevant],
                apply_softmax=True,
            )
        )
        if coverage[:, 1].max() < 0.65:
            raise ValueError("A selected policy condition was omitted from the generated answer.")
    return checks
