import argparse
import json

from src.config import REPORTS, ROOT
from src.evaluation import assess_case, summarize
from src.pipeline import SupportPipeline


def run_evaluation(filename: str, name: str) -> dict:
    cases = json.loads((ROOT / "data" / "evaluation" / filename).read_text("utf-8"))
    pipeline = SupportPipeline.load()
    rows = [assess_case(case, pipeline.analyze(case["question"])) for case in cases]
    summary = summarize(rows)
    payload = {
        "mode": "extractive",
        "summary": summary,
        "cases": rows,
        "method": "Hand-authored development benchmark; not a blind external test. "
        "Hit@3: any expected document among hybrid-ranked top 3 on answerable cases. "
        "Attribution: cited document belongs to annotated expected set. "
        "Traceability: complete extracted sentence spans plus matching retrieved ID/document/section/page; "
        "this is not an automated judgment of semantic correctness. Private-state abstentions may "
        "contain clearly labeled policy guidance. No vacuous support score is awarded to uncited answers. "
        "Required facts: case-insensitive substring checks; heuristic, not semantic judging. "
        "Abstention: compared with annotated answerability. No LLM-as-judge.",
    }
    REPORTS.mkdir(exist_ok=True)
    (REPORTS / f"{name}.json").write_text(
        json.dumps(payload, indent=2, ensure_ascii=False), "utf-8"
    )
    lines = [
        f"# {name.replace('_', ' ').title()}",
        "",
        "Verified engine: **extractive; no LLM used**.",
        "",
        payload["method"],
        "",
        "```json",
        json.dumps(summary, indent=2),
        "```",
        "",
    ]
    for row in rows:
        result = row["result"]
        lines += [
            f"## {row['id']} — {'PASS' if row['passed'] else 'FAIL'}",
            "",
            f"> {row['question']}",
            "",
            f"Category: {result['category']}; department: {result['department']}; "
            f"classifier probability: {result['classifier_confidence']:.3f} (uncalibrated).",
            f"Review: {result['needs_human_review']}; abstained: {result['abstained']}; "
            f"mode: {result['mode']}.",
            "",
            "### Retrieved evidence",
            "",
        ]
        for h in result["retrieved_evidence"]:
            lines += [
                f"- {h['document']} / {h['section']} (page {h['page']}; cosine {h['similarity']:.3f})",
                f"  {h['text']}",
            ]
        lines += [
            "",
            "### Actual response",
            "",
            result["answer"],
            "",
            "### Checks",
            "",
            f"Quoted passages supported: {row['quotes_supported']}; required facts present: "
            f"{row['required_facts_present']}; category correct: {row['category_correct']}; "
            f"abstention correct: {row['abstention_correct']}.",
            f"Correct document citations: {row['correct_citations']}/{row['total_citations']}.",
            "",
        ]
    (REPORTS / f"{name}.md").write_text("\n".join(lines), "utf-8")
    print(json.dumps(summary, indent=2))
    return summary


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--strict", action="store_true", help="Exit nonzero on an annotated case failure"
    )
    args = parser.parse_args()
    result = run_evaluation("rag_questions.json", "rag_evaluation")
    if args.strict and result["failed"]:
        raise SystemExit(1)
