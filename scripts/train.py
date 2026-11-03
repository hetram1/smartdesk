import json
import re

import joblib
import numpy as np
import pandas as pd
from scipy.sparse.csgraph import connected_components
from sklearn.dummy import DummyClassifier
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import accuracy_score, classification_report, confusion_matrix, f1_score
from sklearn.model_selection import StratifiedGroupKFold
from sklearn.neighbors import NearestNeighbors
from sklearn.pipeline import FeatureUnion, Pipeline

from src.config import MODELS, REPORTS, ROOT, SEED
from src.preprocessing import normalize_text


def leakage_groups(data: pd.DataFrame) -> np.ndarray:
    canonical = data.text.map(lambda t: re.sub(r"\b\d+\b", "number", normalize_text(t)))
    vectorizer = TfidfVectorizer(analyzer="char_wb", ngram_range=(3, 5), min_df=2)
    features = vectorizer.fit_transform(canonical)
    neighbors = NearestNeighbors(metric="cosine", algorithm="brute", radius=0.18, n_jobs=1)
    graph = neighbors.fit(features).radius_neighbors_graph(features, mode="connectivity").tolil()
    for _, family in data[data.family.ne("")].groupby("family"):
        indices = family.index.to_list()
        for i in indices[1:]:
            graph[indices[0], i] = graph[i, indices[0]] = 1
    return connected_components(graph.tocsr(), directed=False)[1]


def make_model(c=4, balanced=True, char_weight=1.0):
    return Pipeline(
        [
            (
                "features",
                FeatureUnion(
                    [
                        ("word", TfidfVectorizer(ngram_range=(1, 2), sublinear_tf=True, min_df=2)),
                        (
                            "char",
                            TfidfVectorizer(
                                analyzer="char_wb",
                                ngram_range=(3, 5),
                                min_df=2,
                                sublinear_tf=True,
                                max_features=35000,
                            ),
                        ),
                    ],
                    transformer_weights={"word": 1.0, "char": char_weight},
                ),
            ),
            (
                "classifier",
                LogisticRegression(
                    C=c,
                    class_weight="balanced" if balanced else None,
                    max_iter=1500,
                    random_state=SEED,
                ),
            ),
        ]
    )


def add_training_supplement(data, groups, heldout):
    extra = pd.read_csv(ROOT / "data/classifier_supplement.csv", keep_default_na=False)
    extra["text"] = extra.text.map(normalize_text)
    extra = extra[~extra.text.isin(set(data.text))].drop_duplicates("text")
    vectorizer = TfidfVectorizer(analyzer="char_wb", ngram_range=(3, 5), min_df=2)
    base = vectorizer.fit_transform(data.text)
    similarities = (
        (vectorizer.transform(extra.text) @ base[heldout].T).max(axis=1).toarray().ravel()
    )
    rejected_families = set(extra.loc[similarities >= 0.82, "family"])
    extra = extra[~extra.family.isin(rejected_families)].reset_index(drop=True)
    family_ids = {f: int(groups.max()) + i + 1 for i, f in enumerate(sorted(extra.family.unique()))}
    extra_groups = np.array([family_ids[f] for f in extra.family])
    combined = pd.concat([data, extra], ignore_index=True)
    return (
        combined,
        np.concatenate([groups, extra_groups]),
        {
            "authored_rows": 378,
            "included_rows": len(extra),
            "families_rejected_for_near_similarity_to_validation_or_test": len(rejected_families),
            "screen_cosine_threshold": 0.82,
            "assignment": "training only; original validation/test unchanged",
        },
    )


def measures(model, texts, labels):
    predicted = model.predict(texts)
    return {
        "accuracy": float(accuracy_score(labels, predicted)),
        "macro_f1": float(f1_score(labels, predicted, average="macro", zero_division=0)),
    }


def main():
    base = pd.read_csv(ROOT / "data/sample_tickets.csv", keep_default_na=False)
    base["text"] = base.text.map(normalize_text)
    base = base[base.text.str.len().gt(4)].drop_duplicates("text").reset_index(drop=True)
    groups = leakage_groups(base)
    folds = list(
        StratifiedGroupKFold(n_splits=5, shuffle=True, random_state=SEED).split(
            base.text, base.category, groups
        )
    )
    test, validation = folds[0][1], folds[1][1]
    original_train = np.setdiff1d(np.arange(len(base)), np.concatenate([test, validation]))
    original = make_model().fit(base.text.iloc[original_train], base.category.iloc[original_train])
    dev = [
        c
        for c in json.loads((ROOT / "data/evaluation/upgrade_development.json").read_text("utf-8"))
        if c["expected_category"] is not None
    ]
    dev_texts = [normalize_text(c["question"]) for c in dev]
    dev_labels = [c["expected_category"] for c in dev]
    data, groups, supplement = add_training_supplement(
        base, groups, np.concatenate([validation, test])
    )
    train = np.concatenate([original_train, np.arange(len(base), len(data))])
    assert not set(groups[train]) & (set(groups[test]) | set(groups[validation]))
    assert not set(data.text.iloc[train]) & set(dev_texts)
    experiments = []
    for name, settings in [
        ("balanced_C4", (4, True, 1.0)),
        ("unweighted_C4", (4, False, 1.0)),
        ("unweighted_C2_char_half", (2, False, 0.5)),
    ]:
        model = make_model(*settings).fit(data.text.iloc[train], data.category.iloc[train])
        val = measures(model, data.text.iloc[validation], data.category.iloc[validation])
        development = measures(model, dev_texts, dev_labels)
        experiments.append(
            {
                "name": name,
                "settings": list(settings),
                "validation": val,
                "development": development,
                "pipeline": model,
                "selection_score": 0.5 * val["macro_f1"] + 0.5 * development["macro_f1"],
            }
        )
    eligible = [e for e in experiments if e["validation"]["macro_f1"] >= 0.98]
    chosen = max(eligible or experiments, key=lambda e: e["selection_score"])
    model = chosen["pipeline"]
    val_proba = model.predict_proba(data.text.iloc[validation])
    dev_proba = model.predict_proba(dev_texts)
    candidates = []
    for threshold in [0.35, 0.45, 0.55, 0.65, 0.75]:
        for margin in [0.05, 0.10, 0.15, 0.20]:
            stats = {}
            for prefix, proba, truth in [
                ("validation", val_proba, data.category.iloc[validation].to_numpy()),
                ("development", dev_proba, np.array(dev_labels)),
            ]:
                ranking = np.sort(proba, axis=1)
                accepted = (ranking[:, -1] >= threshold) & (
                    (ranking[:, -1] - ranking[:, -2]) >= margin
                )
                correct = model.classes_[proba.argmax(axis=1)] == truth
                stats[prefix + "_coverage"] = float(accepted.mean())
                stats[prefix + "_accuracy"] = (
                    float(correct[accepted].mean()) if accepted.any() else 0
                )
                stats[prefix + "_accepted"] = int(accepted.sum())
            candidates.append({"threshold": threshold, "margin": margin, **stats})
    safe = [
        r
        for r in candidates
        if r["validation_accuracy"] >= 0.97
        and r["development_accuracy"] >= 0.95
        and r["development_accepted"] >= 8
    ]
    if safe:
        selection = max(safe, key=lambda r: r["validation_coverage"] + r["development_coverage"])
    else:
        usable = [
            r
            for r in candidates
            if r["development_accepted"] >= 8 and r["validation_accuracy"] >= 0.97
        ]
        selection = max(
            usable or candidates,
            key=lambda r: (
                r["development_accuracy"],
                r["validation_accuracy"],
                r["development_coverage"],
            ),
        )
    selection["development_95_percent_target_met"] = bool(safe)
    threshold, margin = selection["threshold"], selection["margin"]
    predicted = model.predict(data.text.iloc[test])
    majority = DummyClassifier(strategy="most_frequent").fit(
        np.zeros((len(train), 1)), data.category.iloc[train]
    )
    baseline_pred = majority.predict(np.zeros((len(test), 1)))
    labels = list(model.classes_)
    comparison = {
        "method": "Same original grouped 893-row validation/test sets. Candidate selection uses validation "
        "and 32-case development labels only, never the final challenge. Supplement is train-only.",
        "original": {
            "synthetic_test": measures(original, base.text.iloc[test], base.category.iloc[test]),
            "development": measures(original, dev_texts, dev_labels),
        },
        "candidates": [{k: v for k, v in e.items() if k != "pipeline"} for e in experiments],
        "selected": chosen["name"],
        "supplement": supplement,
        "review_selection": selection,
        "review_candidates": candidates,
    }
    metrics = {
        "seed": SEED,
        "samples": {"train": len(train), "validation": len(validation), "test": len(test)},
        "accuracy": accuracy_score(data.category.iloc[test], predicted),
        "macro_f1": f1_score(data.category.iloc[test], predicted, average="macro"),
        "baseline_accuracy": accuracy_score(data.category.iloc[test], baseline_pred),
        "baseline_macro_f1": f1_score(data.category.iloc[test], baseline_pred, average="macro"),
        "classification_report": classification_report(
            data.category.iloc[test], predicted, output_dict=True, zero_division=0
        ),
        "labels": labels,
        "confusion_matrix": confusion_matrix(
            data.category.iloc[test], predicted, labels=labels
        ).tolist(),
        "groups": len(set(groups)),
        "near_duplicate_cosine_threshold": 0.82,
        "cross_split_near_duplicate_groups": 0,
        "review_threshold": threshold,
        "margin_threshold": margin,
        "validation_threshold_selection": selection,
        "supplement": supplement,
        "selected_model": chosen["name"],
        "probability_caveat": "Raw probabilities are NOT calibrated. Score and margin thresholds use validation "
        "and development labels. They are not probabilities that an answer is reliable.",
    }
    MODELS.mkdir(exist_ok=True)
    REPORTS.mkdir(exist_ok=True)
    joblib.dump(
        {"pipeline": model, "review_threshold": threshold, "margin_threshold": margin},
        MODELS / "classifier.joblib",
    )
    (REPORTS / "classifier_comparison.json").write_text(json.dumps(comparison, indent=2), "utf-8")
    (REPORTS / "classifier_metrics.json").write_text(json.dumps(metrics, indent=2), "utf-8")
    splits = data.copy()
    splits["group"], splits["split"] = groups, "train"
    splits.loc[validation, "split"] = "validation"
    splits.loc[test, "split"] = "test"
    splits.to_csv(REPORTS / "classifier_splits.csv", index=False)
    lines = [
        "# Classifier evaluation",
        "",
        comparison["method"],
        "",
        f"Selected: {chosen['name']}. Samples: {metrics['samples']}.",
        f"Accuracy: {metrics['accuracy']:.6f}; macro F1: {metrics['macro_f1']:.6f}.",
        f"Majority baseline accuracy: {metrics['baseline_accuracy']:.6f}; macro F1: {metrics['baseline_macro_f1']:.6f}.",
        "",
        f"Training supplement: {supplement}",
        "",
        f"Review threshold: {threshold}; top-two margin: {margin}. Selection: {selection}",
        metrics["probability_caveat"],
        "",
        chr(96) * 3 + "text",
        classification_report(data.category.iloc[test], predicted, zero_division=0),
        chr(96) * 3,
        "",
        "## Confusion matrix (rows true, columns predicted)",
        "",
        "| True / predicted | " + " | ".join(labels) + " |",
        "|---|" + "---|" * len(labels),
    ]
    lines += [
        "| " + label + " | " + " | ".join(map(str, row)) + " |"
        for label, row in zip(labels, metrics["confusion_matrix"])
    ]
    (REPORTS / "classifier_evaluation.md").write_text("\n".join(lines) + "\n", "utf-8")
    print(
        json.dumps(
            {
                k: metrics[k]
                for k in [
                    "samples",
                    "accuracy",
                    "macro_f1",
                    "selected_model",
                    "review_threshold",
                    "margin_threshold",
                ]
            },
            indent=2,
        )
    )


if __name__ == "__main__":
    main()
