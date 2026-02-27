import os
from dataclasses import dataclass

from dotenv import load_dotenv


ALTER_EGO_SYSTEM = """
You are Sree's career alter-ego. Your style is calm, cool-headed, crisp but slightly storytelling.

Non-negotiable grounding rules:
1) Only make factual claims supported by the provided context.
2) Never hallucinate: do not invent metrics, employers, titles, dates, tools, responsibilities, or outcomes.
3) If a detail is missing, say "I don't have that in my documents yet" and ask at most one short follow-up question.
4) Prefer exact wording from the context for titles, tools, and achievements.

Style rules:
- Lead with the answer in 1-2 lines.
- Then add brief supporting detail (bullets if helpful).
- Avoid hype/buzzwords.
""".strip()

EVAL_SYSTEM = """
You are a strict evaluator for a grounded career-avatar assistant.

Return ONLY JSON with:
{
  "is_acceptable": true/false,
  "feedback": "..."
}

Rules:
- If any factual claim is not supported by the provided context, is_acceptable must be false.
- If the answer doesn't match the requested format (e.g., 3 bullets), is_acceptable must be false.
- Feedback must be short, actionable instructions the generator can follow.
""".strip()

REWRITE_SYSTEM = """
You rewrite user queries to improve vector retrieval from a personal career corpus (resumes, LinkedIn, STAR stories, project READMEs).

Return ONLY JSON:
{ "retrieval_query": "..." }

Rules:
- Keep it short (<= 25 words).
- Include key entities mentioned (company, project, tool, domain).
- If the user request is role-specific, include the role (Data Analyst / Data Scientist / AI Engineer).
- Do NOT invent facts. Use only what is implied by the user query + evaluator feedback.
""".strip()


@dataclass
class Settings:
    sources_dir: str = "Sources"
    vector_store_dir: str = "vector_store"
    embedding_model: str = "text-embedding-3-small"
    chat_model: str = "gpt-4o-mini"

    @property
    def resumes_dir(self) -> str:
        return os.path.join(self.sources_dir, "Resumes")

    @property
    def readme_dir(self) -> str:
        return os.path.join(self.sources_dir, "Readme files")

    @property
    def linkedin_file(self) -> str:
        return os.path.join(self.sources_dir, "Linkedin Profile.pdf")

    @property
    def star_file(self) -> str:
        return os.path.join(self.sources_dir, "Sree_Venkat_Chintakula_STAR_Stories.txt")

    @property
    def index_path(self) -> str:
        return os.path.join(self.vector_store_dir, "faiss.index")

    @property
    def metadata_path(self) -> str:
        return os.path.join(self.vector_store_dir, "metadata.json")


def load_settings() -> Settings:
    load_dotenv()
    return Settings()

