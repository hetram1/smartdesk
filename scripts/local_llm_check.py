import argparse
import json
import os
import statistics
import time

from src.challenge_evaluation import traceable
from src.config import REPORTS
from src.pipeline import SupportPipeline

QUESTIONS = [
    "I cancelled my order five days ago. When will I receive my refund?",
    "How can I reset my account password?",
    "Which payment cards do you accept?",
    "How do I stop my subscription renewal?",
    "I was charged twice for the same purchase.",
    "Can I cancel my shipped order and get a full refund?",
    "What is the CEO's home address?",
    "Where is my refund right now?",
]


def main():
    parser = argparse.ArgumentParser(
        description="Actual local-provider smoke test, never a mocked-provider result."
    )
    parser.add_argument("--mode", choices=["local", "ollama"], default="local")
    parser.add_argument("--model", default=None)
    parser.add_argument("--report-name", default="reliability_v2_local_llm")
    args = parser.parse_args()
    model = (
        args.model or os.getenv("LOCAL_LLM_MODEL", "smartdesk-qwen-1.5b")
        if args.mode == "local"
        else args.model or os.getenv("OLLAMA_MODEL", "")
    )
    pipeline = SupportPipeline.load(mode=args.mode, model=model)
    rows = []
    for question in QUESTIONS:
        start = time.perf_counter()
        result = pipeline.analyze(question)
        row = {
            "question": question,
            "seconds": time.perf_counter() - start,
            "result": result.to_dict(),
            "raw_generated_json": pipeline.llm.last_raw,
            "fallback_exception_type": pipeline.llm.last_error_code,
            "source_traceable": traceable(result.to_dict()),
            "semantic_review": "Requires independent human review; NLI/exact checks are automated screens",
        }
        rows.append(row)
        print(question, "=>", result.mode, f"{row['seconds']:.2f}s", flush=True)
    actual = [r for r in rows if r["raw_generated_json"] is not None]
    accepted = [r for r in rows if "claim-validated" in r["result"]["mode"]]
    summary = {
        "real_inference_responses": len(actual),
        "accepted_generated_responses": len(accepted),
        "fallbacks_after_real_inference": sum(r["result"]["mode"] == "extractive" for r in actual),
        "guarded_requests_not_sent_to_model": sum(r["raw_generated_json"] is None for r in rows),
        "accepted_paraphrased_claims": sum(
            c["method"] == "NLI entailment screen"
            for r in accepted
            for c in r["result"]["claim_checks"]
        ),
        "accepted_exact_sentence_claims": sum(
            c["method"] == "exact sentence" for r in accepted for c in r["result"]["claim_checks"]
        ),
        "real_inference_median_seconds": statistics.median(r["seconds"] for r in actual)
        if actual
        else None,
        "all_returned_citations_traceable": all(r["source_traceable"] for r in rows),
        "human_reviews_completed": 0,
        "mode": args.mode,
        "model": model,
    }
    payload = {
        "summary": summary,
        "protocol": "Real CPU inference on development examples; not held-out quality evaluation.",
        "hardware": "Intel Core i5-13450HX; 16 GB RAM; CPU-only, four inference threads",
        "cases": rows,
    }
    (REPORTS / f"{args.report_name}.json").write_text(
        json.dumps(payload, indent=2, ensure_ascii=False), "utf-8"
    )
    lines = [
        "# Real local LLM verification",
        "",
        payload["protocol"],
        "",
        payload["hardware"],
        "",
        chr(96) * 3 + "json",
        json.dumps(summary, indent=2),
        chr(96) * 3,
        "",
    ]
    for row in rows:
        lines += [
            "## " + row["question"],
            "",
            f"Mode: {row['result']['mode']}; {row['seconds']:.2f} seconds.",
            "",
            row["result"]["answer"],
            "",
            "Sources: "
            + "; ".join(f"{s['document']} / {s['section']}" for s in row["result"]["sources"]),
            "",
            "Semantic review remains required.",
            "",
        ]
    (REPORTS / f"{args.report_name}.md").write_text(
        "\n".join(line.rstrip() for line in lines), "utf-8"
    )
    print(json.dumps(summary, indent=2))
    if not actual:
        raise SystemExit(
            "No real provider response was observed; do not claim inference succeeded."
        )


if __name__ == "__main__":
    main()
