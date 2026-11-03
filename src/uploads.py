import hashlib
import tempfile
from pathlib import Path

from src.config import MAX_DOCUMENTS
from src.document_loader import (
    ALLOWED_EXTENSIONS,
    MAX_FILE_BYTES,
    extract_document,
    validate_collection,
)


class PolicyWorkspace:
    """Owned by one Streamlit session; parsed files never enter a shared resource cache."""

    def __init__(self):
        self.directory = tempfile.TemporaryDirectory(prefix="smartdesk-")
        self.parsed: dict[str, Path] = {}

    @property
    def path(self) -> Path:
        return Path(self.directory.name)

    def stage(self, name: str, content: bytes) -> Path:
        if "/" in name or "\\" in name or Path(name).name != name:
            raise ValueError("Use a plain filename without directory paths.")
        if Path(name).suffix.lower() not in ALLOWED_EXTENSIONS:
            raise ValueError("Use a Markdown, TXT, or PDF policy.")
        if len(content) > MAX_FILE_BYTES:
            raise ValueError("Policy files must be 5 MB or smaller.")
        digest = hashlib.sha256(content).hexdigest()
        if digest in self.parsed:
            return self.parsed[digest]
        if len(self.parsed) >= MAX_DOCUMENTS:
            raise ValueError(
                "This session has reached its upload limit; reset uploaded policies first."
            )
        path = self.path / (digest[:8] + "_" + name)
        path.write_bytes(content)
        try:
            extract_document(path)
        except Exception:
            path.unlink(missing_ok=True)
            raise
        self.parsed[digest] = path
        return path

    def collection(self, base: list[Path], uploads: list[tuple[str, bytes]]) -> list[Path]:
        return validate_collection(base + [self.stage(name, content) for name, content in uploads])

    def close(self):
        self.parsed.clear()
        self.directory.cleanup()
