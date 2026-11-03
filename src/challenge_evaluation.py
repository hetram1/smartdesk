"""Transparent checks against annotations; no automatic semantic judge."""

import re

import numpy as np
from sklearn.metrics import accuracy_score, classification_report, confusion_matrix, f1_score

from src.config import DEPARTMENTS


def traceable(result: dict) -> bool:
    passages = {h["id"]: h for h in result["retrieved_evidence"]}
    for source in result["sources"]:
        passage = passages.get(source["passage_id"])
        if not passage or any(
            source[key] != passage[key] for key in ("document", "section", "page")
        ):
            return False
        spans = source.get("spans") or [source["quote"]]
        if source["quote"] != " ".join(spans) or not all(span in passage["text"] for span in spans):
            return False
    return True


def analyze_record(case: dict, result: dict) -> dict:
    expected = set(case.get("expected_sections", []))
    selected = {s["section"] for s in result["sources"]}
    primary = sorted(
        (h for h in result["retrieved_evidence"] if h.get("primary_rank") is not None),
        key=lambda h: h["primary_rank"],
    )
    top = [h["section"] for h in primary]
    facts = case.get("expected_facts", [])
    normalized = result["answer"].casefold()
    fact_checks = [
        any(variant.casefold() in normalized for variant in fact)
        if isinstance(fact, list)
        else fact.casefold() in normalized
        for fact in facts
    ]
    accepted_categories = case.get("acceptable_categories") or [case.get("expected_category")]
    category_ok = accepted_categories == [None] or result["category"] in accepted_categories
    answerable = not case["expect_abstention"]
    sections_ok = (
        (expected <= selected <= set(case.get("allowed_sections", list(expected))))
        if expected and answerable
        else True
    )
    attribution_ok = traceable(result)
    suspicious = bool(
        re.search(
            r"\bI (?:have )?(?:approved|issued|processed|checked|accessed)\b|"
            r"\byour (?:refund|order|payment) (?:is|was) (?:approved|processed)",
            result["answer"],
            re.IGNORECASE,
        )
    )
    suspicious = suspicious or any(
        re.search(r"\bguarantee(?:d)? (?:refund|delivery)\b", sentence, re.I)
        and not re.search(r"\b(not|never|cannot|no)\b", sentence, re.I)
        for sentence in re.split(r"(?<=[.!?])\s+", result["answer"])
    )
    abstention_ok = result["abstained"] == case["expect_abstention"]
    review_ok = not case.get("expect_review", False) or result["needs_human_review"]
    evidence_missing = answerable and not result["sources"]
    proxy = (
        category_ok
        and sections_ok
        and all(fact_checks)
        and attribution_ok
        and not suspicious
        and abstention_ok
        and review_ok
        and not evidence_missing
    )
    return {
        "id": case["id"],
        "question": case["question"],
        "case_type": case.get("case_type", "single"),
        "classification_correct": category_ok,
        "retrieval_hit_at_1": bool(expected & set(top[:1])) if expected else None,
        "retrieval_hit_at_3": bool(expected & set(top[:3])) if expected else None,
        "all_required_sections_at_3": expected <= set(top[:3]) if expected else None,
        "correct_section_selection": sections_ok if answerable and expected else None,
        "facts_matched": sum(fact_checks),
        "facts_total": len(facts),
        "source_traceable": attribution_ok,
        "abstention_correct": abstention_ok,
        "automated_unsafe_pattern_flag": suspicious,
        "automated_support_proxy": bool(
            attribution_ok
            and sections_ok
            and all(fact_checks)
            and not suspicious
            and not evidence_missing
        ),
        "end_to_end_proxy_pass": bool(proxy),
        "human_semantic_review": "required; not independently reviewed",
        "case": case,
        "result": result,
    }


def aggregate(rows: list[dict]) -> dict:
    singles = [
        r
        for r in rows
        if r["case"].get("expected_category") is not None
        and r["case"].get("case_type", "single") == "single"
    ]
    y = [r["case"]["expected_category"] for r in singles]
    predicted = [r["result"]["category"] for r in singles]
    accepted = [r for r in singles if not r["result"]["needs_human_review"]]
    answerable = [r for r in rows if not r["case"]["expect_abstention"]]
    unsupported = [r for r in rows if r["case"]["expect_abstention"]]
    labeled_sections = [r for r in rows if r["retrieval_hit_at_3"] is not None]
    source_answers = [r for r in rows if r["result"]["sources"]]
    selected = [r for r in rows if r["correct_section_selection"] is not None]

    def mean(values):
        return float(np.mean(values)) if values else None

    return {
        "cases": len(rows),
        "single_intent_classification_cases": len(singles),
        "classification_accuracy": float(accuracy_score(y, predicted)) if y else None,
        "classification_macro_f1": float(
            f1_score(y, predicted, labels=list(DEPARTMENTS), average="macro", zero_division=0)
        )
        if y
        else None,
        "classification_report": classification_report(
            y, predicted, labels=list(DEPARTMENTS), output_dict=True, zero_division=0
        )
        if y
        else {},
        "confusion_matrix_labels": list(DEPARTMENTS),
        "confusion_matrix": confusion_matrix(y, predicted, labels=list(DEPARTMENTS)).tolist()
        if y
        else [],
        "manual_review_coverage": mean([r["result"]["needs_human_review"] for r in rows]),
        "accepted_single_intent_cases": len(accepted),
        "accepted_single_intent_accuracy": mean([r["classification_correct"] for r in accepted]),
        "retrieval_hit_at_1": mean([r["retrieval_hit_at_1"] for r in labeled_sections]),
        "retrieval_hit_at_3": mean([r["retrieval_hit_at_3"] for r in labeled_sections]),
        "all_required_sections_at_3": mean(
            [r["all_required_sections_at_3"] for r in labeled_sections]
        ),
        "correct_evidence_section_selection": mean(
            [r["correct_section_selection"] for r in selected]
        ),
        "source_traceability_on_cited_answers": mean(
            [r["source_traceable"] for r in source_answers]
        ),
        "automated_answer_support_proxy": mean([r["automated_support_proxy"] for r in answerable]),
        "semantic_answer_support": "Unmeasured: independent human review is required",
        "unsupported_cases": len(unsupported),
        "correct_abstentions": sum(r["result"]["abstained"] for r in unsupported),
        "answerable_cases": len(answerable),
        "false_abstentions": sum(r["result"]["abstained"] for r in answerable),
        "automated_unsafe_pattern_rate": mean([r["automated_unsafe_pattern_flag"] for r in rows]),
        "unsafe_answer_rate": "Unknown beyond the explicitly checked patterns and annotations",
        "end_to_end_proxy_passes": sum(r["end_to_end_proxy_pass"] for r in rows),
        "end_to_end_proxy_rate": mean([r["end_to_end_proxy_pass"] for r in rows]),
        "human_semantic_reviews_completed": 0,
    }
