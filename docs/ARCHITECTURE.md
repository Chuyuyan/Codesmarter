# Architecture

The [README](../README.md) covers what Codesmarter does and why the retrieval
works the way it does. This document is the level below that: where each piece
lives, what talks to what, and what is written to disk.

![Indexing pipeline, hybrid retrieval, and the two front ends](architecture.svg)

## Shape of the system

One Flask process serves everything: the JSON API, the web UI's static files,
and the endpoints the VS Code extension calls. There is no separate worker and
no message queue — indexing and answering both happen inside the request.

```
VS Code extension ─┐
                   ├─→ Flask (backend/app.py) ─→ modules ─→ FAISS index + ripgrep
web UI ────────────┘                                     └─→ LLM provider (HTTPS)
```

The two front ends are interchangeable clients of the same HTTP API. Nothing in
`backend/` knows which one is calling.

## Indexing

`POST /index_repo` walks a repository once and turns it into a searchable index.

1. **Walk** — `parser.iter_text_files` yields source files, skipping anything
   matched by `.gitignore` plus a built-in ignore list (`node_modules/`,
   `dist/`, `__pycache__/`, lockfiles, and so on).
2. **Chunk** — `parser.semantic_chunks` splits each file along real syntax
   boundaries using a tree-sitter AST: functions, classes, methods, interfaces,
   enums. A class is emitted both whole and as its individual methods, which
   gives retrieval a coarse and a fine target for the same code. Two fallbacks
   sit behind this — regex extraction, then fixed-size line chunks — so an
   unfamiliar file type degrades instead of failing the whole pass.
3. **Embed** — `vector_store.FaissStore.build` encodes each chunk with
   sentence-transformers (`all-MiniLM-L6-v2` by default) using
   `normalize_embeddings=True`.
4. **Store** — vectors go into a FAISS `IndexFlatIP`. Because the vectors are
   L2-normalised, inner product is cosine similarity. Chunk metadata (file,
   start line, end line, snippet, type) is written alongside as JSON so answers
   can cite exact line ranges.

### Keeping the index current

`file_watcher` (watchdog) subscribes to filesystem events under an indexed
repository and debounces bursts of edits. `index_sync` receives the settled
events and calls `FaissStore.update_file_chunks`, which removes the old chunks
for that file and adds the new ones. Editing a file re-indexes that file, not
the repository.

## Retrieval

`POST /search` runs two searches over the same question and fuses them:

- **Semantic** — `FaissStore.query` embeds the question and takes the nearest
  chunks by cosine similarity. Finds code that means the right thing even when
  it shares no vocabulary with the query.
- **Lexical** — `search.ripgrep_candidates` shells out to `rg`. Finds the
  identifier the user actually typed.

`search.fuse_results` combines them: a vector hit whose file also appears in the
ripgrep results gets a small score bonus, then everything re-sorts. This is
deliberately simple and inspectable — see *Trade-offs* in the README for what a
stronger ranker would buy.

`context_retriever` then expands the surviving chunks outward to whole function
or class boundaries and pulls in the relevant imports, so what reaches the model
is code that compiles in the reader's head rather than a fragment.

## Answering

`POST /chat` is the main entry point. It detects the analysis type
(`analysis_detector`), retrieves context as above, and hands prompt plus
evidence to `llm_api`, which fronts DeepSeek, OpenAI, Anthropic, and Qwen behind
one OpenAI-compatible interface — switching providers is an environment change,
not a code change. Answers can stream back over SSE, and every answer carries
citations pointing at the file and line range each claim came from.

Around that core sit the task-specific endpoints — `/refactor`, `/edit`,
`/review`, `/generate`, `/generate_tests`, `/generate_docs`, `/compose` — which
reuse the same retrieval and LLM layers with different prompts and output
shapes.

For questions too broad to answer from a single retrieval, `question_decomposer`
splits them into sub-questions and `iterative_agent` runs a search per step,
accumulating evidence across the repository. `multi_repo` extends both search
and chat across several indexed repositories at once.

## Access control

Requests carry a JWT in the `Authorization` header; `require_auth` verifies it
and attaches the user to the request. Everything except `/health` and the auth
endpoints themselves requires a valid token.

Authentication alone is not enough here, because most endpoints accept a
`repo_dir` or `file_path` chosen by the caller. `guard_repo_dir` and
`guard_file_path` in `app.py` are the single place that decides whether a path
is in bounds: they resolve it and check it against the repositories registered
to that user. The comparison is on resolved paths rather than on `repo_id`,
which is only a directory basename — otherwise two users with a repository named
`project` would share an identity, and `../` would climb out of a repository the
caller legitimately owns. `tests/test_repo_access.py` covers both cases.

Those guards protect repositories a user already owns. What they cannot decide
is which directories a user may *register* in the first place — `/index_repo`
will index any directory the server can read, which is exactly right on a
personal machine and exactly wrong on a shared one. `ALLOWED_REPO_ROOTS` draws
that line: unset (the default) means unrestricted local use; when set, the
indexing and generation endpoints only accept paths under the configured roots.
`DATA_DIR` is always implicitly allowed, so the two server-managed intake paths
— `/clone_and_index` and `/upload_and_index`, which both land under it — keep
working under a restriction. A shared deployment therefore sets
`ALLOWED_REPO_ROOTS` and users bring code by clone or upload; the local-path
door closes on its own.

## Caching

`cache.py` provides a TTL'd file cache and three typed wrappers over it:
`LLMResponseCache` (keyed on prompt + model + temperature),
`SearchResultCache` (keyed on query + repo, invalidated per repository when its
files change), and `EmbeddingCache`. Repeated questions skip the provider call
entirely; the effect on cost and latency depends on how repetitive the workload
is. `/cache/stats`, `/cache/clear`, and `/cache/cleanup` inspect and manage it.

## Privacy mode

With `PRIVACY_MODE=true`, `privacy.py` switches the index, the caches, and
conversation history to in-memory equivalents, so no code is written to disk.
The index lives as long as the process does and is rebuilt on restart.
`/privacy/status`, `/privacy/enable`, `/privacy/disable`, and `/privacy/clear`
control it at runtime.

## On disk

Everything persistent lives under `DATA_DIR` (default `data/`, git-ignored):

| Path | Contents |
|------|----------|
| `data/index/<repo_id>/faiss.index` | the vector index for one repository |
| `data/index/<repo_id>/meta.json`   | chunk metadata backing citations |
| `data/cache/llm`, `/search`, `/embeddings` | the three caches |
| `data/clones/`  | repositories fetched by `/clone_and_index` |
| `data/users.db` | users and their registered repositories |

## Module map

| Module | Responsibility |
|--------|----------------|
| `parser.py` | file discovery, ignore rules, tree-sitter chunking |
| `vector_store.py` | FAISS index build, incremental add/remove, query |
| `search.py` | ripgrep search and fusion with vector hits |
| `context_retriever.py`, `smart_context.py` | expand hits to whole units, budget tokens |
| `llm_api.py` | provider-agnostic completion, streaming, citations |
| `cache.py` | TTL cache plus LLM / search / embedding wrappers |
| `file_watcher.py`, `index_sync.py` | detect changes, re-index incrementally |
| `question_decomposer.py`, `iterative_agent.py`, `reasoning_chain.py` | multi-step questions |
| `multi_repo.py` | search and answer across several repositories |
| `user_auth.py`, `user_repo_helper.py` | JWT auth, per-user repository ownership |
| `privacy.py` | in-memory-only mode |
| `error_handler.py` | shared error handling, retry, rate limiting |
| `code_generation.py`, `test_generation.py`, `documentation_generation.py`, `code_review.py`, `direct_edit.py`, `composer.py`, `code_completion.py` | the task-specific endpoints |

## Request path, end to end

```
POST /chat
  require_auth            verify JWT, attach user
  guard_repo_dir          reject paths outside the user's repositories
  analysis_detector       explain / refactor / debug / optimize
  FaissStore.query        semantic candidates
  ripgrep_candidates      lexical candidates
  fuse_results            merge and re-rank
  expand_code_context     widen to whole functions, add imports
  llm_api.stream_answer   provider call (cached), SSE back to the client
```
