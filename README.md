# Alter Ego

## Story Behind This Project

This project started with a practical problem: career information was spread across many files, versions, and formats.
Resumes, cover letters, LinkedIn profile exports, STAR stories, and project summaries all had useful details, but answering a simple question like "summarize my healthcare analytics impact in 3 bullets" still required manual searching and rewriting.

`Alter Ego` was built to solve that.
It is a grounded career assistant that answers only from your own documents and avoids fabricated details.

## Why This Design

The main design choice was intentional: keep the architecture explicit and lightweight, without relying on heavy LLM orchestration frameworks.

Instead of hiding behavior behind abstract chains, this project implements each step directly in Python:

- Document ingestion
- Chunking strategy by source type
- Embedding and FAISS indexing
- MMR-based retrieval
- Prompted generation
- Evaluation and retrieval-query rewrite loop

This approach was chosen for control, transparency, and easier debugging.
When something goes wrong, you can inspect exact functions and data flow.

## Main Focus

- Grounded responses from personal data only
- No hallucinated claims, metrics, or timelines
- Modular Python code over notebook-only logic
- Minimal abstraction, maximum traceability

## Architecture (Now Modular)

Core code has been moved into modules under `alter_ego/`:

- `config.py`: settings, prompts, and environment loading
- `schemas.py`: document and response schemas
- `ingestion.py`: PDF/TXT/MD loading from `Sources/`
- `chunking.py`: source-aware chunk generation
- `retrieval.py`: embeddings, FAISS index, search, and MMR retrieval
- `agent.py`: intent routing + RAG generation + evaluation/rewrite loop
- `app.py`: Gradio app assembly and launch

The notebook remains useful for experiments, but production flow now lives in Python modules.

## Project Layout

```text
.
|-- alter_ego/
|   |-- app.py
|   |-- agent.py
|   |-- chunking.py
|   |-- config.py
|   |-- ingestion.py
|   |-- retrieval.py
|   `-- schemas.py
|-- notebook.ipynb
|-- main.py
|-- requirements.txt
|-- pyproject.toml
|-- Sources/
`-- vector_store/
```

## Setup

```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

Create `.env`:

```env
OPENAI_API_KEY=your_openai_key_here
```

## Run

Launch app using existing vector index:

```powershell
python main.py
```

Rebuild index from `Sources/` before launch:

```powershell
python main.py --rebuild-index
```

## What We Built, In One Line

A transparent, framework-light, grounded RAG assistant for personal career intelligence, implemented as modular Python components.
