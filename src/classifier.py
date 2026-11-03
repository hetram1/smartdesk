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


class Classifier:
    def __init__(self, path: Path = MODELS / "classifier.joblib"):
        if not path.exists():
            raise FileNotFoundError("Classifier missing. Run: python -m scripts.train")
        # Only load artifacts you trained locally; joblib can execute Python code.
        artifact = joblib.load(path)
        self.model = artifact["pipeline"]
        self.threshold = float(artifact["review_threshold"])

    def predict(self, message: str) -> Classification:
        probabilities = self.model.predict_proba([normalize_text(message)])[0]
        position = int(probabilities.argmax())
        category = str(self.model.classes_[position])
        score = float(probabilities[position])
        return Classification(category, DEPARTMENTS[category], score, score < self.threshold)
