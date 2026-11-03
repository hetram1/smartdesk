from dataclasses import dataclass
from pathlib import Path

import joblib

from src.config import DEPARTMENTS, MODELS
from src.preprocessing import normalize_text


@dataclass(frozen=True)
class Classification:
    category: str
    department: str
    confidence: float
    needs_review: bool
    margin: float = 0.0
    alternatives: tuple[tuple[str, float], ...] = ()


class Classifier:
    def __init__(self, path: Path = MODELS / "classifier.joblib"):
        if not path.exists():
            raise FileNotFoundError("Classifier missing. Run: python -m scripts.train")
        # Only load artifacts you trained locally; joblib can execute Python code.
        artifact = joblib.load(path)
        self.model = artifact["pipeline"]
        self.threshold = float(artifact["review_threshold"])
        self.margin_threshold = float(artifact.get("margin_threshold", 0.12))

    def predict(self, message: str) -> Classification:
        probabilities = self.model.predict_proba([normalize_text(message)])[0]
        position = int(probabilities.argmax())
        category = str(self.model.classes_[position])
        score = float(probabilities[position])
        ranking = probabilities.argsort()[::-1]
        margin = score - float(probabilities[ranking[1]])
        alternatives = tuple(
            (str(self.model.classes_[i]), float(probabilities[i])) for i in ranking[:3]
        )
        return Classification(
            category,
            DEPARTMENTS[category],
            score,
            score < self.threshold or margin < self.margin_threshold,
            margin,
            alternatives,
        )
