# Codesmarter

A Cursor-like AI coding assistant, built from scratch. Codesmarter indexes a
codebase, retrieves the most relevant code for a question using hybrid semantic +
keyword search, and uses an LLM to answer, refactor, generate, and document —
delivered through both a **web UI** and a **VS Code extension**.

> Personal project exploring how tools like Cursor and Copilot work under the
> hood: semantic code chunking, vector retrieval, and LLM orchestration.

---

## What it does

- **Index a repository** into a searchable vector store, with automatic
  re-indexing when files change.
- **Ask questions in natural language** ("How does auth work here?") and get
  answers grounded in your actual code, with file/line citations.
- **Refactor, generate, test, and document** code through dedicated endpoints.
- **Use it where you code** — a VS Code extension, plus a standalone web UI.

## Architecture

```
  VS Code Extension  ─┐
                      ├─►  Flask API  ─►  Retrieval  ─►  LLM  ─►  Answer
  Web UI  ────────────┘                 (FAISS +          (DeepSeek /
                                          ripgrep)          OpenAI / …)
```

Retrieval is **hybrid**: semantic similarity (sentence-transformer embeddings in
a FAISS index) is fused with fast keyword search (ripgrep), then expanded to
whole-function/class boundaries so the LLM gets complete, citable context.

Code is chunked **semantically** using tree-sitter (parsing functions and classes
as units), with a regex fallback for unsupported languages.

## Tech stack

| Layer      | Tools |
|------------|-------|
| Backend    | Python, Flask, streaming responses |
| Retrieval  | FAISS, sentence-transformers (`all-MiniLM-L6-v2`), ripgrep |
| Parsing    | tree-sitter (Python / JS / TS), regex fallback |
| LLM        | Provider-agnostic — DeepSeek (default), OpenAI, Anthropic, Qwen |
| Watching   | watchdog (debounced auto-sync) |
| Auth       | JWT, scrypt password hashing, per-user repo isolation |
| Clients    | VS Code extension (TypeScript), vanilla-JS web UI |

## Project structure

```
backend/
  app.py            # Flask server — all API endpoints
  config.py         # Provider/model configuration
  modules/          # ~35 feature modules:
                    #   parser, vector_store, search, llm_api, cache,
                    #   code_completion, code_generation, test_generation,
                    #   documentation_generation, file_watcher, user_auth, …
vscode-extension/   # TypeScript VS Code client
static/ templates/  # Web UI
scripts/            # DB migration / inspection utilities
tests/              # Test suite + fixtures
docs/               # PROJECT_OVERVIEW.md, ARCHITECTURE.md
```

## Getting started

Requires Python 3.10+ and an API key for at least one LLM provider.

```bash
python -m venv .venv
source .venv/bin/activate        # Windows: .\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

Create a `.env` in the project root (see `docs/` for all options):

```env
LLM_PROVIDER=deepseek
DEEPSEEK_API_KEY=your_key_here
```

Run the server (serves the API and web UI on **http://127.0.0.1:5050**):

```bash
python backend/app.py
```

For the VS Code extension, see [`vscode-extension/SETUP.md`](vscode-extension/SETUP.md).

## API highlights

| Endpoint            | Purpose |
|---------------------|---------|
| `POST /index_repo`  | Index a repository into the vector store |
| `POST /search`      | Hybrid semantic + keyword code search |
| `POST /chat`        | Ask a question, get a cited answer (streaming) |
| `POST /refactor`    | Before/after refactoring suggestions |
| `POST /generate`    | Generate code (also `/generate_tests`, `/generate_docs`) |
| `GET  /health`      | Health check |

Full endpoint list and design notes: [`docs/PROJECT_OVERVIEW.md`](docs/PROJECT_OVERVIEW.md).

## Notes

This is a learning project, not a production service. It was built to understand
the retrieval-augmented-generation pipeline behind modern AI coding tools —
chunking, embedding, hybrid retrieval, and LLM orchestration — end to end.
