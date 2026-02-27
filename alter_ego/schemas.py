from dataclasses import dataclass
from typing import Any, Dict

from pydantic import BaseModel


@dataclass
class Document:
    text: str
    source_type: str
    file_name: str
    path: str
    extra: str


@dataclass
class DocumentChunk:
    text: str
    source_type: str
    file_name: str
    chunk_id: str
    meta: Dict[str, Any]


class Evaluation(BaseModel):
    is_acceptable: bool
    feedback: str


class RetrievalRewrite(BaseModel):
    retrieval_query: str

