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
    # Graph edges connect near duplicates regardless of their eventual split or label.
    canonical = data.text.map(lambda t: re.sub(r"\b\d+\b", "number", normalize_text(t)))
    vectorizer = TfidfVectorizer(analyzer="char_wb", ngram_range=(3, 5), min_df=2)
    features = vectorizer.fit_transform(canonical)
    neighbors = NearestNeighbors(metric="cosine", algorithm="brute", radius=0.18, n_jobs=1)
    graph = neighbors.fit(features).radius_neighbors_graph(features, mode="connectivity")
    # Explicitly join all variants of a synthetic template even when phrasing is different.
    graph = graph.tolil()
    for _, family in data[data.family.ne("")].groupby("family"):
        indices = family.index.to_list()
        for i in indices[1:]:
            graph[indices[0], i] = graph[i, indices[0]] = 1
    return connected_components(graph.tocsr(), directed=False)[1]


def main():
    data = pd.read_csv(ROOT / "data" / "sample_tickets.csv", keep_default_na=False)
    data["text"] = data.text.map(normalize_text)
    data = data[data.text.str.len().gt(4)].drop_duplicates("text").reset_index(drop=True)
    groups = leakage_groups(data)
    splitter = StratifiedGroupKFold(n_splits=5, shuffle=True, random_state=SEED)
    folds = list(splitter.split(data.text, data.category, groups))
    test = folds[0][1]
    validation = folds[1][1]
    train = np.setdiff1d(np.arange(len(data)), np.concatenate([test, validation]))
    assert not set(groups[train]) & (set(groups[test]) | set(groups[validation]))
    model = Pipeline([
        ("features", FeatureUnion([
            ("word", TfidfVectorizer(ngram_range=(1, 2), sublinear_tf=True, min_df=2)),
            ("char", TfidfVectorizer(analyzer="char_wb", ngram_range=(3, 5), min_df=2,
                                     sublinear_tf=True, max_features=35000)),
        ])),
        ("classifier", LogisticRegression(C=4, class_weight="balanced", max_iter=1500,
                                          random_state=SEED)),
    ])
    model.fit(data.text.iloc[train], data.category.iloc[train])
    val_proba = model.predict_proba(data.text.iloc[validation])
    val_pred = model.classes_[val_proba.argmax(axis=1)]
    correct = val_pred == data.category.iloc[validation].to_numpy()
    candidates = []
    for threshold in np.arange(0.35, 0.91, 0.025):
        accepted = val_proba.max(axis=1) >= threshold
        if accepted.sum():
            candidates.append({"threshold": round(float(threshold), 3),
                               "coverage": float(accepted.mean()),
                               "accuracy": float(correct[accepted].mean()),
                               "accepted": int(accepted.sum())})
    suitable = [v for v in candidates if v["accuracy"] >= 0.95 and v["accepted"] >= 30]
    selection = max(suitable, key=lambda v: v["coverage"]) if suitable else candidates[-1]
    threshold = selection["threshold"]
    predicted = model.predict(data.text.iloc[test])
    baseline = DummyClassifier(strategy="most_frequent").fit(
        np.zeros((len(train), 1)), data.category.iloc[train])
    baseline_pred = baseline.predict(np.zeros((len(test), 1)))
    labels = list(model.classes_)
    metrics = {"seed": SEED, "samples": {"train": len(train), "validation": len(validation),
                "test": len(test)}, "accuracy": accuracy_score(data.category.iloc[test], predicted),
               "macro_f1": f1_score(data.category.iloc[test], predicted, average="macro"),
               "baseline_accuracy": accuracy_score(data.category.iloc[test], baseline_pred),
               "baseline_macro_f1": f1_score(data.category.iloc[test], baseline_pred, average="macro"),
               "classification_report": classification_report(data.category.iloc[test], predicted,
                                                               output_dict=True, zero_division=0),
               "labels": labels, "confusion_matrix": confusion_matrix(data.category.iloc[test],
                                                                       predicted, labels=labels).tolist(),
               "near_duplicate_cosine_threshold": 0.82, "groups": len(set(groups)),
               "cross_split_near_duplicate_groups": 0,
               "review_threshold": threshold, "validation_threshold_selection": selection,
               "validation_threshold_candidates": candidates,
               "probability_caveat": "Raw probabilities are NOT calibrated. Threshold selected on "
                                     "validation data; accuracy is not an answer-reliability score."}
    MODELS.mkdir(exist_ok=True)
    REPORTS.mkdir(exist_ok=True)
    joblib.dump({"pipeline": model, "review_threshold": threshold}, MODELS / "classifier.joblib")
    (REPORTS / "classifier_metrics.json").write_text(json.dumps(metrics, indent=2), "utf-8")
    splits = data.copy()
    splits["group"] = groups
    splits["split"] = "train"
    splits.loc[validation, "split"] = "validation"
    splits.loc[test, "split"] = "test"
    splits.to_csv(REPORTS / "classifier_splits.csv", index=False)
    lines = ["# Classifier evaluation", "", "Held-out grouped test; random seed 42.", "",
             f"Samples: {metrics['samples']}",
             f"Accuracy: {metrics['accuracy']:.4f}; macro F1: {metrics['macro_f1']:.4f}.",
             f"Majority baseline accuracy: {metrics['baseline_accuracy']:.4f}; "
             f"macro F1: {metrics['baseline_macro_f1']:.4f}.", "",
             "Word/character TF-IDF + balanced Logistic Regression. Groups join character "
             "3–5 gram cosine similarities >= 0.82 and all synthetic template variants. "
             "Groups never cross splits. Arbitrary paraphrases may still remain.", "",
             f"Review threshold: {threshold:.3f}. Validation selection: {selection}.",
             metrics["probability_caveat"], "", "```text",
             classification_report(data.category.iloc[test], predicted, zero_division=0),
             "```", "", "## Confusion matrix (rows = true, columns = predicted)", "",
             "| True / predicted | " + " | ".join(labels) + " |",
             "|---|" + "---|" * len(labels)]
    lines += ["| " + label + " | " + " | ".join(map(str, row)) + " |"
              for label, row in zip(labels, metrics["confusion_matrix"])]
    (REPORTS / "classifier_evaluation.md").write_text("\n".join(lines) + "\n", "utf-8")
    print(json.dumps({k: metrics[k] for k in ["samples", "accuracy", "macro_f1",
                                             "baseline_accuracy", "review_threshold"]}, indent=2))


if __name__ == "__main__":
    main()
