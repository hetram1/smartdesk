import argparse
import hashlib
import json

from src.challenge_evaluation import aggregate, analyze_record
from src.config import MODELS, REPORTS, ROOT
from src.pipeline import SupportPipeline


def implementation_manifest():
    paths = [
        ROOT / "app.py",
        ROOT / "requirements.txt",
        ROOT / "requirements.lock",
        ROOT / "scripts/train.py",
        ROOT / "scripts/challenge.py",
        ROOT / "data/sample_tickets.csv",
        ROOT / "data/classifier_supplement.csv",
        ROOT / "data/evaluation/upgrade_development.json",
    ]
    paths += sorted((ROOT / "src").glob("*.py")) + sorted((ROOT / "data/policies").glob("*"))
    records = {
        str(p.relative_to(ROOT)).replace("\\", "/"): hashlib.sha256(p.read_bytes()).hexdigest()
        for p in paths
    }
    records["trained_classifier"] = hashlib.sha256(
        (MODELS / "classifier.joblib").read_bytes()
    ).hexdigest()
    return {
        "files": records,
        "sha256": hashlib.sha256(json.dumps(records, sort_keys=True).encode()).hexdigest(),
    }


def write_report(payload, name):
    (REPORTS / f"{name}.json").write_text(
        json.dumps(payload, indent=2, ensure_ascii=False), "utf-8"
    )
    lines = [
        f"# {name.replace('_', ' ').title()}",
        "",
        payload["protocol"],
        "",
        "All response outputs are recorded below. Semantic correctness requires independent human review.",
        "",
        chr(96) * 3 + "json",
        json.dumps(payload["summary"], indent=2),
        chr(96) * 3,
        "",
    ]
    for row in payload["cases"]:
        result = row["result"]
        lines += [
            f"## {row['id']} — {'proxy checks pass' if row['end_to_end_proxy_pass'] else 'proxy checks fail'}",
            "",
            row["question"],
            "",
            f"Category: {result['category']}; probability {result['classifier_confidence']:.3f} "
            f"(uncalibrated); department: {result['department']}; review: {result['needs_human_review']}.",
            "",
            result["answer"],
            "",
            "Sources: " + "; ".join(f"{s['document']} / {s['section']}" for s in result["sources"]),
            "",
            f"Abstention correct: {row['abstention_correct']}; section selection: {row['correct_section_selection']}; "
            f"fact checks: {row['facts_matched']}/{row['facts_total']}; traceable: {row['source_traceable']}.",
            "",
            "Semantic review: required; no independent human review has been claimed.",
            "",
        ]
    (REPORTS / f"{name}.md").write_text("\n".join(lines), "utf-8")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--freeze", action="store_true")
    parser.add_argument("--replay", action="store_true")
    parser.add_argument("--development", action="store_true")
    args = parser.parse_args()
    freeze_path = REPORTS / "challenge_freeze.json"
    if args.freeze:
        if freeze_path.exists():
            raise SystemExit(
                "A freeze already exists; preserve it rather than overwriting the protocol."
            )
        freeze_path.write_text(json.dumps(implementation_manifest(), indent=2), "utf-8")
        print("Implementation frozen. Author the challenge independently before its first run.")
        return
    name = "upgrade_development_evaluation" if args.development else "challenge_v1"
    data_name = "upgrade_development.json" if args.development else "challenge_v1.json"
    output = REPORTS / f"{name}.json"
    if not args.development and output.exists() and not args.replay:
        raise SystemExit(
            "The first challenge run already exists. Use --replay; it is now a regression set."
        )
    manifest = implementation_manifest()
    if not args.development and not args.replay:
        frozen = json.loads(freeze_path.read_text("utf-8"))
        if frozen["sha256"] != manifest["sha256"]:
            raise SystemExit(
                "Production code/settings/model changed after freezing. Do not call this run held out."
            )
    raw = (ROOT / "data/evaluation" / data_name).read_bytes()
    cases = json.loads(raw)
    pipeline = SupportPipeline.load()
    rows = []
    for case in cases:
        if args.development and "expected_sections" not in case:
            case = {
                **case,
                "expected_sections": [case["expected_section"]] if case["expected_section"] else [],
            }
        rows.append(analyze_record(case, pipeline.analyze(case["question"]).to_dict()))
    protocol = (
        "Development/tuning set; never described as unseen."
        if args.development
        else "Regression replay after first use; not an unseen estimate."
        if args.replay
        else "First execution of an internally authored held-out challenge, authored after the production "
        "implementation/settings/model were frozen. Same development agent authored it; not external validation."
    )
    payload = {
        "protocol": protocol,
        "implementation": manifest,
        "dataset_sha256": hashlib.sha256(raw).hexdigest(),
        "mode": "extractive",
        "summary": aggregate(rows),
        "cases": rows,
    }
    write_report(payload, name + ("_replay" if args.replay else ""))
    print(json.dumps(payload["summary"], indent=2))


if __name__ == "__main__":
    main()
