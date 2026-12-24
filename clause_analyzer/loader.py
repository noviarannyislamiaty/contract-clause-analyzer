"""Load contract text from .txt or .pdf files."""

from __future__ import annotations

from pathlib import Path

_REPLACEMENTS = {
    "’": "'", "‘": "'", "“": '"', "”": '"',
    "–": "-", "—": "-", " ": " ",
}


def normalise_text(text: str) -> str:
    for src, dst in _REPLACEMENTS.items():
        text = text.replace(src, dst)
    text = text.replace("\r\n", "\n").replace("\r", "\n")
    return text


def load_text(path: str | Path) -> str:
    """Return the plain text of a contract. Supports .txt/.md and .pdf."""
    path = Path(path)
    suffix = path.suffix.lower()
    if suffix in {".txt", ".md"}:
        return normalise_text(path.read_text(encoding="utf-8"))
    if suffix == ".pdf":
        from pypdf import PdfReader

        reader = PdfReader(str(path))
        pages = [page.extract_text() or "" for page in reader.pages]
        return normalise_text("\n".join(pages))
    raise ValueError(f"Unsupported file type: {path.suffix} (use .txt or .pdf)")
