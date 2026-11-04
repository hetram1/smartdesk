"""Append a predeclared, licensed external subset only after the implementation freeze."""

import hashlib
import json

import requests

from scripts.reliability_eval import DATA, FIRST, FREEZE
from src.config import ROOT


def main():
    if not FREEZE.exists() or FIRST.exists():
        raise SystemExit("Requires a frozen protocol and no first-use final report.")
    frozen = json.loads(FREEZE.read_text("utf-8"))
    cases = json.loads(DATA.read_text("utf-8"))
    if len(cases) != 168 or any(c["origin"] != "internal_agent_authored" for c in cases):
        raise SystemExit(
            "Create the 168 internal cases after freezing; do not overwrite an assembled final set."
        )
    revision = frozen["external_revision"]
    base = f"https://raw.githubusercontent.com/clinc/oos-eval/{revision}"
    response = requests.get(base + "/data/data_full.json", timeout=45)
    response.raise_for_status()
    raw = response.content
    corpus = response.json()
    selected = []
    for intent in frozen["external_intents"]:
        options = [(i, text) for i, (text, label) in enumerate(corpus["test"]) if label == intent]
        options.sort(
            key=lambda row: hashlib.sha256(("smartdesk-final-v2|" + row[1]).encode()).hexdigest()
        )
        if len(options) < 4:
            raise ValueError("Predeclared external intent is missing four test examples.")
        for index, question in options[:4]:
            selected.append(
                {
                    "id": f"final-external-{len(selected) + 1:02d}",
                    "question": question,
                    "expected_category": None,
                    "expected_sections": [],
                    "expected_facts": [],
                    "expect_abstention": True,
                    "expect_review": True,
                    "case_type": "unsupported",
                    "origin": "external_clinc150",
                    "license": "CC-BY-3.0",
                    "source_intent": intent,
                    "source_test_index": index,
                    "source_revision": revision,
                }
            )
    license_response = requests.get(base + "/LICENSE", timeout=30)
    license_response.raise_for_status()
    (ROOT / "licenses/CC-BY-3.0.txt").write_bytes(license_response.content)
    DATA.write_text(json.dumps(cases + selected, indent=2, ensure_ascii=False) + "\n", "utf-8")
    provenance = {
        "external_source": "CLINC150 / clinc/oos-eval",
        "authors": "Larson et al., EMNLP-IJCNLP 2019",
        "repository": "https://github.com/clinc/oos-eval",
        "revision": revision,
        "raw_sha256": hashlib.sha256(raw).hexdigest(),
        "license": "CC-BY-3.0",
        "license_source": base + "/LICENSE",
        "original_texts_unchanged": True,
        "selected_test_examples": len(selected),
        "selection": frozen["external_selection"],
        "scope_mapping": "Eight predeclared non-shop intents mapped to unsupported by the development agent. External question authorship does not make this an independently human-reviewed SmartDesk response benchmark.",
        "internal_examples": 168,
        "internal_origin": "Agent-authored after implementation freeze; fictional complaints/annotations under MIT",
        "human_response_reviews_completed": 0,
    }
    (ROOT / "data/evaluation/final_v2_provenance.json").write_text(
        json.dumps(provenance, indent=2) + "\n", "utf-8"
    )
    print(
        "Assembled 168 internal + 32 external cases; no model predictions were used to select them."
    )


if __name__ == "__main__":
    main()
