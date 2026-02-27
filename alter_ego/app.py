import gradio as gr
from openai import OpenAI

from .agent import CareerAgent
from .chunking import build_chunks
from .config import load_settings
from .ingestion import build_documents
from .retrieval import VectorRetriever


def build_agent(rebuild_index: bool = False) -> CareerAgent:
    settings = load_settings()
    client = OpenAI()
    retriever = VectorRetriever(settings=settings, client=client)

    if rebuild_index:
        documents = build_documents(settings)
        chunks = build_chunks(documents)
        retriever.build_and_save(chunks)
    else:
        retriever.load()

    return CareerAgent(settings=settings, retriever=retriever)


def launch_app(rebuild_index: bool = False) -> None:
    agent = build_agent(rebuild_index=rebuild_index)
    gr.ChatInterface(
        fn=agent.chat,
        title="Sree's Career Avatar",
        description="Ask grounded questions from your uploaded career documents.",
    ).launch()

