import json

import pandas as pd

from src.config import REPORTS, ROOT
from src.preprocessing import normalize_text


def test_split_and_template_family_isolation():
    split = pd.read_csv(REPORTS / "classifier_splits.csv", keep_default_na=False)
    assert split.groupby("group").split.nunique().max() == 1
    assert split[split.family.ne("")].groupby("family").split.nunique().max() == 1
    assert split.text.map(normalize_text).is_unique
    assert set(split.split) == {"train", "validation", "test"}


def test_metrics_match_split_sizes_and_report_baseline():
    metrics = json.loads((REPORTS / "classifier_metrics.json").read_text("utf-8"))
    split = pd.read_csv(REPORTS / "classifier_splits.csv")
    assert metrics["samples"] == split.split.value_counts().to_dict()
    assert metrics["accuracy"] > metrics["baseline_accuracy"]
    assert len(metrics["classification_report"]) >= 7


def test_demonstration_prompts_do_not_leak_exactly_into_training():
    sample = pd.read_csv(ROOT / "data/sample_tickets.csv")
    cases = json.loads((ROOT / "data/evaluation/mandatory_examples.json").read_text("utf-8"))
    assert not set(sample.text.map(normalize_text)) & {normalize_text(c["question"]) for c in cases}
