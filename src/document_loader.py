import hashlib
import re
from dataclasses import asdict, dataclass
from pathlib import Path

from pypdf import PdfReader

ALLOWED_EXTENSIONS = {".md", ".txt", ".pdf"}
MAX_FILE_BYTES = 5 * 1024 * 1024


@dataclass(frozen=True)
class Passage:
    id: str
    document: str
    section: str
    page: int | None
    text: str

    def to_dict(self) -> dict:
        return asdict(self)


def extract_document(path: Path) -> list[tuple[str, str, int | None]]:
    if path.suffix.lower() not in ALLOWED_EXTENSIONS:
        raise ValueError(f"Unsupported policy format: {path.suffix}. Use MD, TXT, or PDF.")
    if path.stat().st_size > MAX_FILE_BYTES:
        raise ValueError("Policy files must be 5 MB or smaller.")
    if path.suffix.lower() == ".pdf":
        reader = PdfReader(path)
        if reader.is_encrypted:
            raise ValueError("Encrypted PDFs are not supported.")
        if len(reader.pages) > 100:
            raise ValueError("PDFs must have at most 100 pages.")
        pages = [(p.extract_text() or "", "PDF text", i + 1) for i, p in enumerate(reader.pages)]
        if not any(text.strip() for text, _, _ in pages):
            raise ValueError("This PDF has no readable text. OCR is not included.")
        return pages
    text = path.read_text(encoding="utf-8-sig")
    if not text.strip():
        raise ValueError("The policy file is empty.")
    section, sections, buffer = path.stem, [], []
    for line in text.splitlines():
        if re.match(r"^#{1,6}\s+", line):
            if buffer:
                sections.append(("\n".join(buffer).strip(), section, None))
            section, buffer = re.sub(r"^#+\s+", "", line).strip(), []
        else:
            buffer.append(line)
    if buffer:
        sections.append(("\n".join(buffer).strip(), section, None))
    return [(t, s, p) for t, s, p in sections if t.strip()]


def chunk_text(text: str, size: int = 110, overlap: int = 20) -> list[str]:
    if not 0 <= overlap < size:
        raise ValueError("Chunk overlap must be smaller than chunk size.")
    words = text.split()
    chunks = []
    for start in range(0, len(words), size - overlap):
        chunks.append(" ".join(words[start : start + size]))
        if start + size >= len(words):
            break
    return chunks


def load_passages(paths: list[Path]) -> list[Passage]:
    passages = []
    for path in sorted(paths):
        for text, section, page in extract_document(path):
            for i, chunk in enumerate(chunk_text(text)):
                key = f"{path.name}|{section}|{page}|{i}|{chunk}"
                passages.append(Passage(hashlib.sha256(key.encode()).hexdigest()[:16],
                                        path.name, section, page, chunk))
    if not passages:
        raise ValueError("No readable policy documents found. Add MD, TXT, or PDF files.")
    return passages
