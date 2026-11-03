import re
import unicodedata

from src.config import MAX_MESSAGE_LENGTH


def normalize_text(text: str) -> str:
    text = unicodedata.normalize("NFKC", str(text)).lower()
    text = re.sub(r"\{\{.*?\}\}", " entity ", text)
    return re.sub(r"\s+", " ", text).strip()


def validate_message(value: object) -> str:
    if not isinstance(value, str) or not value.strip():
        raise ValueError("Enter a customer message before analyzing it.")
    if len(value) > MAX_MESSAGE_LENGTH:
        raise ValueError(f"Please keep the message under {MAX_MESSAGE_LENGTH:,} characters.")
    if not any(c.isalnum() for c in value):
        raise ValueError("Enter a message containing words or numbers.")
    return unicodedata.normalize("NFKC", value).strip()
