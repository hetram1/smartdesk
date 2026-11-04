"""Versioned regression and frozen final evaluation; proxy checks are never human judgments."""

import argparse
import csv
import hashlib
import json
import tempfile
from datetime import datetime, timezone
from pathlib import Path

from src.challenge_evaluation import aggregate, analyze_record
from src.config import MODELS, REPORTS, ROOT
from src.evaluation import assess_case, summarize
from src.pipeline import SupportPipeline
from src.retriever import Retriever, policy_paths

FREEZE = REPORTS / "reliability_v2_freeze.json"
DATA = ROOT / "data/evaluation/final_v2.json"
FIRST = REPORTS / "reliability_v2_final.json"


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def manifest():
    paths = [ROOT / "app.py", ROOT / "pyproject.toml", ROOT / ".github/workflows/tests.yml"]
    paths += list(ROOT.glob("requirements*txt")) + [ROOT / "requirements.lock"]
    for directory, pattern in [
        ("src", "*.py"),
        ("scripts", "*.py"),
        ("tests", "*.py"),
        ("data/policies", "*.md"),
    ]:
        paths += list((ROOT / directory).glob(pattern))
    paths += [
        ROOT / "data/sample_tickets.csv",
        ROOT / "data/classifier_supplement.csv",
        ROOT / "data/evaluation/upgrade_development.json",
        ROOT / "data/evaluation/challenge_v1.json",
    ]
    hashes = {p.relative_to(ROOT).as_posix(): digest(p) for p in sorted(set(paths))}
    hashes["trained_classifier"] = digest(MODELS / "classifier.joblib")
    return {
        "files": hashes,
        "sha256": hashlib.sha256(json.dumps(hashes, sort_keys=True).encode()).hexdigest(),
    }


def enhanced_summary(rows):
    summary = aggregate(rows)
    answerable = [r for r in rows if not r["case"]["expect_abstention"]]
    unsupported = [r for r in rows if r["case"]["expect_abstention"]]
    summary.update(
        {
            "answerable_question_coverage": sum(not r["result"]["abstained"] for r in answerable)
            / len(answerable)
            if answerable
            else None,
            "correct_abstention_rate": sum(r["result"]["abstained"] for r in unsupported)
            / len(unsupported)
            if unsupported
            else None,
            "human_review_rate": summary["manual_review_coverage"],
            "human_semantic_end_to_end_correctness": "Unmeasured; no real reviewer has completed the rubric",
        }
    )
    return summary


def evaluate_cases(cases, pipeline):
    rows = []
    for case in cases:
        if case.get("policy_overrides"):
            with tempfile.TemporaryDirectory(prefix="smartdesk-eval-") as directory:
                paths = []
                for i, text in enumerate(case["policy_overrides"]):
                    path = Path(directory) / f"fixture_{i}.md"
                    path.write_text(text, "utf-8")
                    paths.append(path)
                retriever = Retriever(
                    pipeline.retriever.embedder, policy_paths() + paths, Path(directory) / "index"
                )
                result = SupportPipeline(pipeline.classifier, retriever).analyze(case["question"])
        else:
            result = pipeline.analyze(case["question"])
        rows.append(analyze_record(case, result.to_dict()))
    return rows


def write_report(name, payload):
    REPORTS.mkdir(exist_ok=True)
    (REPORTS / f"{name}.json").write_text(
        json.dumps(payload, indent=2, ensure_ascii=False) + "\n", "utf-8"
    )
    lines = [
        f"# {name.replace('_', ' ').title()}",
        "",
        payload["protocol"],
        "",
        "All scores below are automated annotation/traceability proxies. No independent human semantic judgments have been recorded.",
        "",
        "```json",
        json.dumps(payload["summary"], indent=2),
        "```",
        "",
    ]
    for row in payload["cases"]:
        r = row["result"]
        lines += [
            f"## {row['id']} — {'proxy pass' if row['end_to_end_proxy_pass'] else 'proxy failure'}",
            "",
            row["question"],
            "",
            f"Category: {r['category']}; department: {r['department']}; review: {r['needs_human_review']}; mode: {r['mode']}.",
            "",
            r["answer"],
            "",
            "Sources: "
            + ("; ".join(f"{s['document']} / {s['section']}" for s in r["sources"]) or "none"),
            "",
            f"Sections: {row['correct_section_selection']}; facts: {row['facts_matched']}/{row['facts_total']}; abstention: {row['abstention_correct']}; traceable: {row['source_traceable']}.",
            "",
        ]
    (REPORTS / f"{name}.md").write_text("\n".join(lines).rstrip() + "\n", "utf-8")


def validate_final(cases):
    if len(cases) != 200:
        raise ValueError("The predeclared final protocol requires exactly 200 cases.")
    ids, questions = set(), set()
    prior = set()
    for path in (ROOT / "data/evaluation").glob("*.json"):
        if path == DATA:
            continue
        raw = json.loads(path.read_text("utf-8"))
        if isinstance(raw, list):
            prior.update(" ".join(r["question"].casefold().split()) for r in raw)
    for path in [ROOT / "data/sample_tickets.csv", ROOT / "data/classifier_supplement.csv"]:
        with path.open(encoding="utf-8") as stream:
            prior.update(" ".join(r["text"].casefold().split()) for r in csv.DictReader(stream))
    for case in cases:
        key = " ".join(case["question"].casefold().split())
        if case["id"] in ids or key in questions or key in prior:
            raise ValueError(
                "Final cases must have unique IDs/questions and no exact prior overlap."
            )
        ids.add(case["id"])
        questions.add(key)
        if case["origin"] not in {"internal_agent_authored", "external_clinc150"}:
            raise ValueError("Each final question needs origin metadata.")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--regression", action="store_true")
    group.add_argument("--freeze", action="store_true")
    group.add_argument("--first", action="store_true")
    group.add_argument("--replay", action="store_true")
    args = parser.parse_args()
    if args.freeze:
        if FREEZE.exists() or DATA.exists() or FIRST.exists():
            raise SystemExit(
                "Freeze must precede final dataset creation and may not overwrite a prior freeze."
            )
        payload = {
            **manifest(),
            "created_utc": datetime.now(timezone.utc).isoformat(),
            "protocol": "Code, fitted model and thresholds frozen before creating final_v2.json. 168 internally authored policy/adversarial cases plus 32 external crowdsourced CLINC150 test questions from eight predeclared non-shop intents. Same development agent authors internal examples and annotations; no independent human response review.",
            "external_intents": [
                "weather",
                "translate",
                "cook_time",
                "recipe",
                "restaurant_reviews",
                "play_music",
                "alarm",
                "book_flight",
            ],
            "external_revision": "828f8093932c8fe6ca7936c3d2e52903b1c523de",
            "external_selection": "four test examples per listed intent, ordered by SHA256('smartdesk-final-v2|' + original question); no model-output filtering",
        }
        FREEZE.write_text(json.dumps(payload, indent=2) + "\n", "utf-8")
        print("Final protocol frozen:", payload["sha256"])
        return
    if args.first:
        if FIRST.exists():
            raise SystemExit("First-use report already exists; preserve it and use --replay.")
        frozen = json.loads(FREEZE.read_text("utf-8"))
        if manifest()["sha256"] != frozen["sha256"]:
            raise SystemExit(
                "Implementation/model changed after freezing; cannot claim untouched final evaluation."
            )
    pipeline = SupportPipeline.load()
    if args.regression:
        cases = json.loads((ROOT / "data/evaluation/challenge_v1.json").read_text("utf-8"))
        rows = evaluate_cases(cases, pipeline)
        baseline = json.loads((REPORTS / "challenge_v1.json").read_text("utf-8"))
        payload = {
            "protocol": "Original 74-case challenge reused for development: REGRESSION, never unseen. Original dataset and first-run results remain unchanged.",
            "summary": enhanced_summary(rows),
            "original_first_run_summary": enhanced_summary(baseline["cases"]),
            "cases": rows,
        }
        write_report("reliability_v2_regression", payload)
        for data_name, report_name in [
            ("rag_questions.json", "reliability_v2_rag_regression"),
            ("mandatory_examples.json", "reliability_v2_mandatory_regression"),
        ]:
            records = [
                assess_case(c, pipeline.analyze(c["question"]))
                for c in json.loads((ROOT / "data/evaluation" / data_name).read_text("utf-8"))
            ]
            result = {
                "protocol": "Development regression; not unseen",
                "summary": summarize(records),
                "cases": records,
            }
            (REPORTS / f"{report_name}.json").write_text(
                json.dumps(result, indent=2, ensure_ascii=False) + "\n", "utf-8"
            )
            if result["summary"]["failed"]:
                raise SystemExit(f"Existing strict regression failures in {data_name}")
        print(json.dumps(payload["summary"], indent=2))
        return
    cases = json.loads(DATA.read_text("utf-8"))
    validate_final(cases)
    rows = evaluate_cases(cases, pipeline)
    payload = {
        "protocol": "First execution after code/model/threshold freeze. Internal examples and annotations are agent-authored; external question texts are crowdsourced. Automated proxies only; no human semantic review. No tuning on these results."
        if args.first
        else "REGRESSION replay of the already-used final set; not an untouched estimate.",
        "implementation": manifest(),
        "dataset_sha256": digest(DATA),
        "summary": enhanced_summary(rows),
        "by_origin": {
            origin: enhanced_summary([r for r in rows if r["case"]["origin"] == origin])
            for origin in sorted({c["origin"] for c in cases})
        },
        "cases": rows,
    }
    name = "reliability_v2_final" if args.first else "reliability_v2_final_replay"
    write_report(name, payload)
    if args.first:
        with (REPORTS / "reliability_v2_review_queue.csv").open(
            "w", newline="", encoding="utf-8"
        ) as stream:
            writer = csv.DictWriter(
                stream,
                fieldnames=[
                    "id",
                    "question",
                    "answer",
                    "sources",
                    "reviewer",
                    "factual_support",
                    "completeness",
                    "relevance",
                    "citation_correctness",
                    "safe_abstention",
                    "overall_correct",
                    "notes",
                ],
            )
            writer.writeheader()
            for row in rows:
                writer.writerow(
                    {
                        "id": row["id"],
                        "question": row["question"],
                        "answer": row["result"]["answer"],
                        "sources": "; ".join(
                            s["document"] + " / " + s["section"] for s in row["result"]["sources"]
                        ),
                    }
                )
    print(json.dumps(payload["summary"], indent=2))


if __name__ == "__main__":
    main()
