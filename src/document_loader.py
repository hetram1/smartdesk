import hashlib
import multiprocessing
import re
from dataclasses import asdict, dataclass
from pathlib import Path

from pypdf import PdfReader

from src.config import (
    MAX_DOCUMENTS,
    MAX_EXTRACTED_CHARS,
    MAX_PASSAGES,
    MAX_TOTAL_FILE_BYTES,
    PDF_TIMEOUT_SECONDS,
)

ALLOWED_EXTENSIONS = {".md", ".txt", ".pdf"}
MAX_FILE_BYTES = 5 * 1024 * 1024
SECRET_LIKE = re.compile(
    r"gh[pousr]_[A-Za-z0-9]{25,}|github_pat_[A-Za-z0-9_]{30,}|"
    r"sk-[A-Za-z0-9_-]{25,}|AKIA[0-9A-Z]{16}|"
    r"-----BEGIN (?:RSA |EC |OPENSSH )?PRIVATE KEY-----"
)


def validate_policy_text(text: str):
    if SECRET_LIKE.search(text):
        raise ValueError(
            "This document contains a credential-like string. Remove it before indexing."
        )


def validate_collection(paths: list[Path]) -> list[Path]:
    if len(paths) > MAX_DOCUMENTS:
        raise ValueError(
            f"Use at most {MAX_DOCUMENTS} policy documents, including built-in policies."
        )
    if sum(p.stat().st_size for p in paths) > MAX_TOTAL_FILE_BYTES:
        raise ValueError("The policy collection must be 20 MB or smaller.")
    unique = {}
    for path in paths:
        unique.setdefault(hashlib.sha256(path.read_bytes()).hexdigest(), path)
    return list(unique.values())


def _pdf_worker(path: str, connection):
    try:
        reader = PdfReader(path)
        if reader.is_encrypted:
            raise ValueError("Encrypted PDFs are not supported.")
        if len(reader.pages) > 100:
            raise ValueError("PDFs must have at most 100 pages.")
        pages, total = [], 0
        for i, page in enumerate(reader.pages):
            text = page.extract_text() or ""
            validate_policy_text(text)
            total += len(text)
            if total > MAX_EXTRACTED_CHARS:
                raise ValueError("Extracted policy text exceeds 200,000 characters.")
            pages.append((text, "PDF text", i + 1))
        if not any(text.strip() for text, _, _ in pages):
            raise ValueError("This PDF has no readable text. OCR is not included.")
        connection.send((True, pages))
    except Exception as exc:
        connection.send(
            (
                False,
                str(exc)
                if isinstance(exc, ValueError)
                else "The PDF is corrupted or cannot be read.",
            )
        )
    finally:
        connection.close()


def _read_pdf(path: Path, timeout: float = PDF_TIMEOUT_SECONDS):
    context = multiprocessing.get_context("spawn")
    receiver, sender = context.Pipe(duplex=False)
    process = context.Process(target=_pdf_worker, args=(str(path), sender), daemon=True)
    process.start()
    sender.close()
    try:
        if not receiver.poll(timeout):
            raise ValueError("PDF processing took too long. Use a smaller text PDF.")
        success, value = receiver.recv()
        if not success:
            raise ValueError(value)
        return value
    except EOFError as exc:
        raise ValueError("The PDF parser stopped unexpectedly.") from exc
    finally:
        receiver.close()
        process.join(timeout=0.1)
        if process.is_alive():
            process.terminate()
            process.join(timeout=2)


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
        return _read_pdf(path)
    text = path.read_text(encoding="utf-8-sig")
    validate_policy_text(text)
    if not text.strip():
        raise ValueError("The policy file is empty.")
    if len(text) > MAX_EXTRACTED_CHARS:
        raise ValueError("Extracted policy text exceeds 200,000 characters.")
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


def chunk_policy_text(text: str, size: int = 110) -> list[str]:
    """Keep complete policy sentences, overlapping one sentence when it fits."""
    units = [s.strip() for s in re.split(r"(?<=[.!?])\s+", text.strip()) if s.strip()]
    chunks, current = [], []
    for sentence in units:
        if len(sentence.split()) > 220:
            raise ValueError(
                "A policy sentence exceeds 220 words. Split it into shorter sentences before indexing."
            )
        if current and len((" ".join(current) + " " + sentence).split()) > size:
            chunks.append(" ".join(current))
            overlap = current[-1:]
            current = overlap if len((overlap[0] + " " + sentence).split()) <= size else []
        current.append(sentence)
    if current:
        chunks.append(" ".join(current))
    return chunks


def load_passages(paths: list[Path]) -> list[Passage]:
    passages = []
    seen = set()
    total_chars = 0
    for path in validate_collection(paths):
        for text, section, page in extract_document(path):
            total_chars += len(text)
            if total_chars > MAX_EXTRACTED_CHARS:
                raise ValueError("The complete knowledge base exceeds 200,000 text characters.")
            for i, chunk in enumerate(chunk_policy_text(text)):
                if (section, chunk) in seen:
                    continue
                seen.add((section, chunk))
                key = f"{path.name}|{section}|{page}|{i}|{chunk}"
                passages.append(
                    Passage(
                        hashlib.sha256(key.encode()).hexdigest()[:16],
                        path.name,
                        section,
                        page,
                        chunk,
                    )
                )
                if len(passages) > MAX_PASSAGES:
                    raise ValueError(f"The knowledge base exceeds {MAX_PASSAGES} passages.")
    if not passages:
        raise ValueError("No readable policy documents found. Add MD, TXT, or PDF files.")
    return passages
