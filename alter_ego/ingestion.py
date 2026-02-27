import os
from typing import List

from pypdf import PdfReader

from .config import Settings
from .schemas import Document


def load_txt(path: str, source_type: str) -> List[Document]:
    with open(path, "r", encoding="utf-8", errors="ignore") as file:
        text = file.read()
    return [
        Document(
            text=text,
            source_type=source_type,
            file_name=os.path.basename(path),
            path=path,
            extra="aboutme",
        )
    ]


def load_md(path: str, source_type: str) -> List[Document]:
    with open(path, "r", encoding="utf-8", errors="ignore") as file:
        text = file.read()
    return [
        Document(
            text=text,
            source_type=source_type,
            file_name=os.path.basename(path),
            path=path,
            extra="projects",
        )
    ]


def load_pdf(path: str, source_type: str) -> List[Document]:
    reader = PdfReader(path)
    pages = []
    for page in reader.pages:
        text = page.extract_text()
        if text:
            pages.append(text)
    full_text = "\n\n".join(pages)
    return [
        Document(
            text=full_text,
            source_type=source_type,
            file_name=os.path.basename(path),
            path=path,
            extra=os.path.basename(path),
        )
    ]


def build_documents(settings: Settings) -> List[Document]:
    documents: List[Document] = []

    if os.path.exists(settings.resumes_dir):
        for file_name in os.listdir(settings.resumes_dir):
            if file_name.lower().endswith(".pdf"):
                path = os.path.join(settings.resumes_dir, file_name)
                documents.extend(load_pdf(path, source_type="resume"))

    if os.path.exists(settings.readme_dir):
        for file_name in os.listdir(settings.readme_dir):
            if file_name.lower().endswith(".md"):
                path = os.path.join(settings.readme_dir, file_name)
                documents.extend(load_md(path, source_type="readme"))

    if os.path.exists(settings.linkedin_file):
        documents.extend(load_pdf(settings.linkedin_file, source_type="linkedin"))

    if os.path.exists(settings.star_file):
        documents.extend(load_txt(settings.star_file, source_type="star"))

    return documents

