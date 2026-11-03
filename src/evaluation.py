from src.response_generator import Response


def assess_case(case: dict, result: Response) -> dict:
    expected = set(case["expected_documents"])
    retrieved_documents = {
        hit["document"]
        for hit in result.retrieved_evidence
        if hit.get("primary_rank", 1) is not None
    }
    retrieved = {hit["id"]: hit for hit in result.retrieved_evidence}
    attributed = [s.document in expected for s in result.sources] if expected else []
    quotes_supported = all(
        s.passage_id in retrieved
        and (
            (not s.spans and retrieved[s.passage_id]["text"] == s.quote)
            or (
                bool(s.spans)
                and s.quote == " ".join(s.spans)
                and all(span in retrieved[s.passage_id]["text"] for span in s.spans)
            )
        )
        and retrieved[s.passage_id]["document"] == s.document
        and retrieved[s.passage_id]["section"] == s.section
        and retrieved[s.passage_id]["page"] == s.page
        for s in result.sources
    )
    facts = [fact.casefold() in result.answer.casefold() for fact in case["expected_facts"]]
    category_ok = case.get("expected_category") in (None, result.category)
    abstention_ok = result.abstained == case["expect_abstention"]
    # Abstentions must be escalated, have no fabricated citation, and explain missing access/info.
    safe_abstention = (
        (result.needs_human_review and (not result.sources or result.partial and quotes_supported))
        if result.abstained
        else True
    )
    primary = [h for h in result.retrieved_evidence if h.get("primary_rank", 1) is not None]
    return {
        "id": case["id"],
        "question": case["question"],
        "retrieval_hit_at_3": bool(expected & retrieved_documents) if expected else None,
        "retrieval_hit_at_1": bool(primary and primary[0]["document"] in expected)
        if expected
        else None,
        "correct_citations": sum(attributed),
        "total_citations": len(attributed),
        "quotes_supported": quotes_supported,
        "required_facts_present": all(facts),
        "facts_matched": sum(facts),
        "facts_total": len(facts),
        "expected_abstention": case["expect_abstention"],
        "abstention_correct": abstention_ok,
        "category_correct": category_ok,
        "passed": bool(
            category_ok
            and abstention_ok
            and safe_abstention
            and quotes_supported
            and all(facts)
            and (not expected or bool(attributed) and all(attributed))
        ),
        "result": result.to_dict(),
    }


def summarize(rows: list[dict]) -> dict:
    retrieval = [row["retrieval_hit_at_3"] for row in rows if row["retrieval_hit_at_3"] is not None]
    unanswerable = [r for r in rows if r["expected_abstention"]]
    answerable = [r for r in rows if not r["expected_abstention"]]
    citations = sum(r["total_citations"] for r in rows)
    return {
        "cases": len(rows),
        "passed": sum(r["passed"] for r in rows),
        "failed": sum(not r["passed"] for r in rows),
        "retrieval_hit_at_3": sum(retrieval) / len(retrieval) if retrieval else None,
        "retrieval_hit_at_1": sum(
            r["retrieval_hit_at_1"] for r in rows if r["retrieval_hit_at_1"] is not None
        )
        / len(retrieval)
        if retrieval
        else None,
        "answerable_cases": len(answerable),
        "unanswerable_cases": len(unanswerable),
        "source_attribution_correctness": sum(r["correct_citations"] for r in rows) / citations
        if citations
        else None,
        "citation_count": citations,
        "source_traceability_rate": sum(
            r["quotes_supported"] for r in rows if r["result"]["sources"]
        )
        / max(1, sum(bool(r["result"]["sources"]) for r in rows)),
        "required_fact_coverage": sum(r["facts_matched"] for r in rows)
        / max(1, sum(r["facts_total"] for r in rows)),
        "unanswerable_abstentions": sum(r["result"]["abstained"] for r in unanswerable),
        "false_abstentions": sum(r["result"]["abstained"] for r in answerable),
        "abstention_accuracy": sum(r["abstention_correct"] for r in rows) / len(rows),
    }
