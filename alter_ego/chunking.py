import re
from typing import List

from .schemas import Document, DocumentChunk


ALLCAPS_RE = re.compile(r"^[A-Z0-9 &/,-]{3,}$")


def normalize_text(text: str) -> str:
    text = text.replace("\r", "\n")
    text = re.sub(r"[ \t]+", " ", text)
    text = re.sub(r"\n{3,}", "\n\n", text)
    return text.strip()


def is_heading(line: str) -> bool:
    line = line.strip()
    if not line:
        return False

    common = {
        "summary",
        "professional summary",
        "experience",
        "work experience",
        "education",
        "projects",
        "skills",
        "technical skills",
        "certifications",
        "publications",
        "research",
        "leadership",
    }
    low = line.lower().strip(":").strip()
    if low in common:
        return True

    if len(line) <= 60 and ALLCAPS_RE.match(line) and any(c.isalpha() for c in line):
        return True
    return False


def chunk_star(text: str, file_name: str) -> List[DocumentChunk]:
    text = normalize_text(text)
    if "\n---\n" in text:
        parts = [p.strip() for p in text.split("\n---\n") if p.strip()]
    else:
        parts = re.split(r"\n(?=Situation\s*:)", text, flags=re.IGNORECASE)
        parts = [p.strip() for p in parts if p.strip()]

    chunks = []
    for i, part in enumerate(parts, start=1):
        chunks.append(
            DocumentChunk(
                text=part,
                source_type="star",
                file_name=file_name,
                chunk_id=f"{file_name}::star::{i}",
                meta={"section": "STAR"},
            )
        )
    return chunks


def chunk_readme(md_text: str, file_name: str) -> List[DocumentChunk]:
    text = normalize_text(md_text)
    lines = text.split("\n")

    heading_idx = [i for i, ln in enumerate(lines) if ln.strip().startswith("#")]
    if not heading_idx:
        return [
            DocumentChunk(
                text=text,
                source_type="readme",
                file_name=file_name,
                chunk_id=f"{file_name}::readme::1",
                meta={"section": "README"},
            )
        ]

    chunks = []
    for j, start in enumerate(heading_idx):
        end = heading_idx[j + 1] if j + 1 < len(heading_idx) else len(lines)
        block = "\n".join(lines[start:end]).strip()
        if not block:
            continue
        heading = lines[start].lstrip("#").strip() or "README"
        chunks.append(
            DocumentChunk(
                text=block,
                source_type="readme",
                file_name=file_name,
                chunk_id=f"{file_name}::readme::{len(chunks)+1}",
                meta={"section": heading},
            )
        )
    return chunks


def chunk_resume_like(text: str, file_name: str, source_type: str) -> List[DocumentChunk]:
    text = normalize_text(text)
    lines = [ln.rstrip() for ln in text.split("\n")]

    chunks: List[DocumentChunk] = []
    section = "UNKNOWN"
    buf: List[str] = []

    def flush() -> None:
        nonlocal buf, section
        content = "\n".join(buf).strip()
        if content:
            chunks.append(
                DocumentChunk(
                    text=content,
                    source_type=source_type,
                    file_name=file_name,
                    chunk_id=f"{file_name}::{source_type}::{len(chunks)+1}",
                    meta={"section": section},
                )
            )
        buf = []

    for ln in lines:
        if is_heading(ln):
            flush()
            section = ln.strip().strip(":")
            continue

        buf.append(ln)
        if len(buf) >= 80:
            flush()

    flush()
    return chunks


def build_chunks(documents: List[Document]) -> List[DocumentChunk]:
    chunks: List[DocumentChunk] = []
    for d in documents:
        if d.source_type == "star":
            chunks.extend(chunk_star(d.text, d.file_name))
        elif d.source_type == "readme":
            chunks.extend(chunk_readme(d.text, d.file_name))
        else:
            chunks.extend(chunk_resume_like(d.text, d.file_name, d.source_type))
    return chunks

