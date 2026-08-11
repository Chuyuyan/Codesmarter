# Codesmarter

[![CI](https://github.com/Chuyuyan/Codesmarter/actions/workflows/ci.yml/badge.svg)](https://github.com/Chuyuyan/Codesmarter/actions/workflows/ci.yml)

<p align="center">
  <img src="docs/architecture.svg" alt="Indexing pipeline, hybrid retrieval, and the two front ends that share one backend." width="880">
</p>

A Cursor-like AI coding assistant, built from scratch — it indexes a codebase,
retrieves the most relevant code for a question, and uses an LLM to answer,
refactor, and generate code, through both a **web UI** and a **VS Code extension**.

**Live demo:** [codesmarter.fly.dev](https://codesmarter.fly.dev) — register,
then point it at any public Git URL (or upload a ZIP) and search the code by
meaning. The hosted instance runs in shared mode: code comes in by clone or
upload only, per-user isolation is enforced, and the first cold request takes
about ten seconds while the machine wakes.

> A personal project to understand how tools like Cursor and Copilot actually work
> under the hood: semantic code chunking, hybrid retrieval, and LLM orchestration —
> end to end, no framework doing the hard parts for me.

---

## The problem

If you ask a question over a large codebase, **pure vector search isn't enough.**

Embeddings capture *meaning* — "where do we validate auth tokens?" finds the right
area even if the code never says "auth token." But they're fuzzy about **exact
symbols**: search for `verifyToken` and a vector index may rank a *semantically
similar* function above the one literally named `verifyToken`. Keyword search has
the opposite problem — `ripgrep` finds `verifyToken` instantly but understands
nothing about meaning.

Codesmarter combines both, over code that's been chunked along **real syntax
boundaries** so retrieved snippets are whole functions and classes, not arbitrary
120-line windows.

## How it works

Indexing walks the repository once and splits it with **tree-sitter**, so a chunk
is a whole function rather than an arbitrary window of lines. Each chunk is
embedded with MiniLM and stored in a FAISS `IndexFlatIP`; because the vectors are
L2-normalised, inner product *is* cosine similarity. A file watcher re-indexes
only what changed, so editing code does not mean rebuilding the index.

A question is answered from two searches at once: FAISS finds passages that mean
the same thing in different words, and **ripgrep** finds the identifier you typed
exactly. The results are fused and re-ranked before anything reaches the model,
and the same HTTP API serves both the web UI and the VS Code extension. The
diagram at the top of this file is the whole path end to end.

## Design decisions

**1. Hybrid retrieval (semantic + lexical).**
Vector recall (FAISS `IndexFlatIP` over L2-normalised MiniLM embeddings = cosine
similarity) is fused with `ripgrep` keyword hits by **reciprocal-rank fusion**:
each search contributes `1/(60 + rank)` per result, so a chunk found by both
outranks a chunk found by either alone — no score calibration between cosine
similarity and keyword matching needed. ripgrep line hits are mapped to the
indexed chunk containing them, so an exact identifier match can *introduce* a
result vector recall missed entirely, not just re-rank what it found. Every
result reports which search surfaced it (`match_sources`), and the search UI
shows it as a badge. This directly fixes the "`verifyToken` ranked below a
lookalike" failure above.

**2. Syntax-aware chunking with tree-sitter.**
Code is parsed into an AST and split along **function / class / method** boundaries
(Python, JavaScript, TypeScript, JSX/TSX). A large class is indexed both as a whole
*and* as individual methods, giving coarse and fine retrieval granularity. If
tree-sitter can't handle a file, it degrades gracefully to regex extraction, then
to fixed-size line chunks — so indexing never hard-fails on an unknown file type.

**3. Provider-agnostic LLM layer.**
DeepSeek, OpenAI, Anthropic, and Qwen sit behind one interface with caching and
retry, so switching models is a config change, not a code change.

**4. Incremental, low-latency updates.**
A `watchdog` file-watcher re-indexes only changed files instead of rebuilding the
whole index, keeping search fresh while you edit.

## Results

Illustrative, measured on **this repository** (not a load benchmark):

- **125** source files → **~590** semantic chunks in a single indexing pass,
  **0** tree-sitter parse failures across Python / JS / TS / TSX.
- Chunks map to real units — e.g. a 157-line `FaissStore` class is indexed as the
  class plus each of its 7 methods, so a query like *"how are chunks removed from
  the index?"* retrieves `remove_chunks_by_file` directly.

## Tech stack

| Layer     | Tools |
|-----------|-------|
| Backend   | Python, Flask, streaming (SSE) responses |
| Retrieval | FAISS, sentence-transformers (`all-MiniLM-L6-v2`), ripgrep |
| Parsing   | tree-sitter (Python / JavaScript / TypeScript) |
| LLM       | DeepSeek · OpenAI · Anthropic · Qwen (pluggable) |
| Watching  | watchdog (debounced incremental re-index) |
| Auth      | JWT, scrypt password hashing, per-user repo isolation |
| Clients   | VS Code extension (TypeScript), vanilla-JS web UI |

## Project structure

```
backend/
  app.py            # Flask server — all API endpoints
  config.py         # provider / model / retrieval configuration
  modules/          # parser (tree-sitter), vector_store (FAISS), search (hybrid),
                    # llm_api, cache, file_watcher, user_auth, … (~35 modules)
vscode-extension/   # TypeScript VS Code client
static/             # web UI
templates/          # project scaffolds used by /generate_project
tests/              # test scripts + fixtures
docs/               # ARCHITECTURE.md — module map and request path
```

## Running it locally

**Prerequisites:** Python 3.10+, [`ripgrep`](https://github.com/BurntSushi/ripgrep)
on your `PATH` (`brew install ripgrep` / `apt install ripgrep`), and an API key for
at least one LLM provider.

```bash
# 1. install
python -m venv .venv && source .venv/bin/activate   # Windows: .\.venv\Scripts\Activate.ps1
pip install -r requirements.txt

# 2. configure
cp .env.example .env      # then set DEEPSEEK_API_KEY (or another provider)

# 3. run — serves the API and web UI on http://127.0.0.1:5050
python backend/app.py
```

The embedding model downloads automatically on first run. For the VS Code
extension, see [`vscode-extension/SETUP.md`](vscode-extension/SETUP.md).

### API highlights

| Endpoint           | Purpose |
|--------------------|---------|
| `POST /index_repo` | index a repository into the vector store |
| `POST /search`     | hybrid semantic + keyword code search |
| `POST /chat`       | ask a question, get a cited answer (streaming) |
| `POST /refactor`   | before/after refactoring suggestions |
| `POST /generate`   | generate code (also `/generate_tests`, `/generate_docs`) |
| `GET  /health`     | health check |

## Testing

CI runs two suites on every push. [`tests/test_smoke.py`](tests/test_smoke.py)
asserts the tree-sitter grammars load and that Python / TypeScript sources chunk
into real semantic units (classes, methods, functions).
[`tests/test_repo_access.py`](tests/test_repo_access.py) covers the access
guards: that a path outside your own repositories is refused, that `../` cannot
climb out of a repository you do own, and that two users' repositories sharing a
directory name stay distinct.

```bash
python -m pytest tests/test_smoke.py tests/test_repo_access.py -v
```

Both run without the ML dependencies, so CI stays fast. The manual probe
scripts written while building each layer live in
[`tests/exploratory/`](tests/exploratory/) — kept as a record, not part of the
suite.

## Trade-offs & future work

- **RRF is unweighted.** Both searches count equally; a learned ranker (or
  per-source weights tuned on real queries) would improve precision on large
  repos.
- **`IndexFlatIP` is exact** — great up to ~10⁵ chunks; a larger corpus would want
  an approximate FAISS index (IVF/HNSW).
- **CI covers parsing, access control, and the FAISS layer** (with a stub
  encoder, so torch stays out of CI). Embedding *quality* is still only
  validated manually.

## Notes

This is a learning project, not a production service. It was built to understand
the retrieval-augmented pipeline behind modern AI coding tools — chunking,
embedding, hybrid retrieval, and LLM orchestration — from first principles.
