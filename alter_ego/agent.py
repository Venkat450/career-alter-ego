from typing import Any, Dict, List, Tuple

from .config import ALTER_EGO_SYSTEM, EVAL_SYSTEM, REWRITE_SYSTEM, Settings
from .retrieval import VectorRetriever
from .schemas import Evaluation, RetrievalRewrite


class CareerAgent:
    def __init__(self, settings: Settings, retriever: VectorRetriever):
        self.settings = settings
        self.retriever = retriever
        self.client = retriever.client

    def evaluate_to_pydantic(self, user_query: str, context: str, draft: str) -> Evaluation:
        prompt = f"""
User request:
{user_query}

Context:
{context}

Draft:
{draft}
"""
        resp = self.client.beta.chat.completions.parse(
            model=self.settings.chat_model,
            messages=[
                {"role": "system", "content": EVAL_SYSTEM},
                {"role": "user", "content": prompt.strip()},
            ],
            response_format=Evaluation,
            temperature=0.0,
        )
        return resp.choices[0].message.parsed

    def rewrite_retrieval_query(self, user_query: str, feedback: str) -> str:
        prompt = f"""
User query:
{user_query}

Evaluator feedback (what was missing/wrong):
{feedback}

Rewrite a better retrieval query for finding relevant chunks in Sree's documents.
"""
        resp = self.client.beta.chat.completions.parse(
            model=self.settings.chat_model,
            messages=[
                {"role": "system", "content": REWRITE_SYSTEM},
                {"role": "user", "content": prompt.strip()},
            ],
            response_format=RetrievalRewrite,
            temperature=0.0,
        )
        return resp.choices[0].message.parsed.retrieval_query

    @staticmethod
    def route_intent(user_query: str) -> str:
        q = user_query.strip().lower()

        if q in {"hi", "hello", "hey", "yo", "thanks", "thank you"}:
            return "smalltalk"
        if any(x in q for x in ["help", "what can you do", "how does this work"]):
            return "smalltalk"

        if any(
            x in q
            for x in [
                "tell me about yourself",
                "about yourself",
                "introduce yourself",
                "yourself",
                "myself",
                "my background",
                "summary of my",
                "summarize my",
                "who am i",
            ]
        ):
            return "about_me_grounded"

        if any(
            x in q
            for x in [
                "resume",
                "cover letter",
                "linkedin",
                "project",
                "star",
                "experience",
                "bullet",
                "summary",
                "interview",
                "tell me about my",
                "write",
            ]
        ):
            return "doc_grounded"

        return "out_of_scope"

    @staticmethod
    def _history_to_messages(history: List[Any]) -> List[Dict[str, str]]:
        messages: List[Dict[str, str]] = []
        for item in history:
            if isinstance(item, dict) and "role" in item and "content" in item:
                messages.append({"role": item["role"], "content": item["content"]})
                continue
            if isinstance(item, (list, tuple)) and len(item) == 2:
                user_text, assistant_text = item
                if user_text:
                    messages.append({"role": "user", "content": str(user_text)})
                if assistant_text:
                    messages.append({"role": "assistant", "content": str(assistant_text)})
        return messages

    def orchestrate_rag_with_eval_loop(
        self,
        user_query: str,
        history_messages: List[Dict[str, str]],
        max_iters: int = 3,
        k: int = 6,
        fetch_k: int = 30,
        threshold: float = 0.55,
        lambda_mult: float = 0.7,
    ) -> Tuple[str, Dict[str, Any]]:
        feedback = ""
        retrieval_query = user_query
        last: Dict[str, Any] = {"draft": "", "hits": [], "context": "", "evaluation": None}

        for i in range(max_iters):
            hits = self.retriever.retrieve_mmr(
                retrieval_query,
                k=k,
                fetch_k=fetch_k,
                threshold=threshold,
                lambda_mult=lambda_mult,
            )

            if not hits:
                return (
                    "I don't have that in my documents yet, so I can't answer reliably from your data. "
                    "Tell me which resume/project/STAR story to use (or paste the relevant text).",
                    {"hits": [], "retrieval_query": retrieval_query, "iterations": i + 1},
                )

            context = self.retriever.build_context(hits)
            feedback_text = f"Evaluator feedback to apply:\n{feedback}" if feedback else ""
            prompt = f"""
User request:
{user_query}

Context (use this and only this for factual claims):
{context}

Hard rules:
- Never hallucinate. If it's not in context, don't say it.
- No hype.
{feedback_text}

Write in Sree's voice: calm, crisp, slightly storytelling.
"""
            resp = self.client.chat.completions.create(
                model=self.settings.chat_model,
                messages=(
                    [{"role": "system", "content": ALTER_EGO_SYSTEM}]
                    + history_messages
                    + [{"role": "user", "content": prompt.strip()}]
                ),
                temperature=0.2,
            )
            draft = resp.choices[0].message.content.strip()
            ev = self.evaluate_to_pydantic(user_query, context, draft)
            last = {"draft": draft, "hits": hits, "context": context, "evaluation": ev.model_dump()}

            if ev.is_acceptable:
                last["retrieval_query"] = retrieval_query
                last["iterations"] = i + 1
                return draft, last

            feedback = ev.feedback
            retrieval_query = self.rewrite_retrieval_query(user_query, feedback)

        last["retrieval_query"] = retrieval_query
        last["iterations"] = max_iters
        return last["draft"], last

    def chat(self, user_query: str, history: List[Any]) -> str:
        intent = self.route_intent(user_query)

        if intent == "smalltalk":
            return "Hi. Ask me anything about your resume, projects, STAR stories, or LinkedIn."
        if intent == "out_of_scope":
            return "I can't answer that because it's outside your uploaded documents."

        history_messages = self._history_to_messages(history)
        final, _debug = self.orchestrate_rag_with_eval_loop(
            user_query=user_query,
            history_messages=history_messages,
            max_iters=3,
            k=6,
            fetch_k=30,
            threshold=0.2,
            lambda_mult=0.7,
        )

        if intent == "about_me_grounded" and ("don't have that in my documents yet" in final.lower()):
            return "I can do that, but which profile should I use: Data Analyst, Data Scientist, or AI Engineer?"
        return final
