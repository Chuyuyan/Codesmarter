"""
Tests for the FAISS store and result fusion — the retrieval layer.

Runs without torch: a deterministic stub encoder is injected into the module's
model cache, so CI exercises the index lifecycle (build, incremental add,
remove, update, query) and the RRF fusion logic with only faiss-cpu + numpy
installed. The embedding *quality* is the real model's job; everything above
it is index bookkeeping, and that is what breaks silently.
"""
import sys
from pathlib import Path

import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from backend.modules import vector_store  # noqa: E402
from backend.modules.search import fuse_results  # noqa: E402


class StubEncoder:
    """Deterministic text -> unit vector. Same text, same vector."""

    DIM = 16

    def encode(self, texts, normalize_embeddings=True):
        out = np.zeros((len(texts), self.DIM), dtype=np.float32)
        for i, t in enumerate(texts):
            rng = np.random.default_rng(abs(hash(t)) % (2**32))
            v = rng.standard_normal(self.DIM)
            out[i] = v / np.linalg.norm(v)
        return out


@pytest.fixture
def store(tmp_path, monkeypatch):
    monkeypatch.setenv("EMBEDDING_MODEL", "stub")
    vector_store._model_cache["stub"] = StubEncoder()
    yield vector_store.FaissStore("repo", base_dir=str(tmp_path))
    vector_store._model_cache.pop("stub", None)


def chunk(file, start, end, snippet):
    return {"file": file, "start": start, "end": end, "snippet": snippet, "type": "function"}


CHUNKS = [
    chunk("a.py", 1, 10, "def parse_config(path): ..."),
    chunk("a.py", 12, 20, "def load_model(name): ..."),
    chunk("b.py", 1, 30, "class TokenVerifier: ..."),
]


def test_build_and_query_exact_text_ranks_first(store):
    store.build(list(CHUNKS))
    hits = store.query("class TokenVerifier: ...", k=3)
    assert hits[0]["file"] == "b.py"
    assert hits[0]["score_vec"] == pytest.approx(1.0, abs=1e-5)


def test_query_k_beyond_index_size_does_not_wrap(store):
    """FAISS pads with -1 past the index size; metas[-1] must never leak in."""
    store.build([CHUNKS[0]])
    hits = store.query("anything at all", k=40)
    assert len(hits) == 1  # one chunk indexed, one result — not 40 copies


def test_add_chunks_extends_the_index(store):
    store.build(list(CHUNKS[:2]))
    store.add_chunks([CHUNKS[2]])
    hits = store.query("class TokenVerifier: ...", k=3)
    assert hits[0]["file"] == "b.py"
    assert store.index.ntotal == 3


def test_remove_chunks_by_file(store):
    store.build(list(CHUNKS))
    store.remove_chunks_by_file("a.py")
    assert store.index.ntotal == 1
    assert all(m["file"] == "b.py" for m in store.metas)


def test_update_file_chunks_replaces_old_content(store):
    store.build(list(CHUNKS))
    new = chunk("a.py", 1, 5, "def parse_yaml_config(path): ...")
    store.update_file_chunks("a.py", [new])
    assert store.index.ntotal == 2
    hits = store.query("def parse_yaml_config(path): ...", k=2)
    assert hits[0]["snippet"] == new["snippet"]


def test_persistence_roundtrip(store, tmp_path):
    store.build(list(CHUNKS))
    reloaded = vector_store.FaissStore("repo", base_dir=str(store.base.parent))
    reloaded.load()
    assert reloaded.index.ntotal == 3
    hits = reloaded.query("def load_model(name): ...", k=1)
    assert hits[0]["file"] == "a.py" and hits[0]["start"] == 12


# ── RRF fusion ───────────────────────────────────────────────────────────────

def vec_hit(c, score):
    d = dict(c)
    d["score_vec"] = score
    return d


def test_fusion_both_sources_outrank_single_source():
    vec = [vec_hit(CHUNKS[0], 0.9), vec_hit(CHUNKS[1], 0.8)]
    rg = [{"file": "a.py", "lineno": 15, "hit": "def load_model"}]  # inside CHUNKS[1]
    out = fuse_results(rg, vec, top_k=3, metas=CHUNKS)
    assert out[0]["start"] == 12  # found by both searches, wins
    assert out[0]["match_sources"] == ["keyword", "semantic"]


def test_fusion_keyword_only_chunk_still_surfaces():
    """The lexical side must be able to *introduce* results, not just boost."""
    vec = [vec_hit(CHUNKS[0], 0.9)]  # vector recall missed b.py entirely
    rg = [{"file": "b.py", "lineno": 5, "hit": "class TokenVerifier"}]
    out = fuse_results(rg, vec, top_k=3, metas=CHUNKS)
    files = {o["file"] for o in out}
    assert "b.py" in files
    b = next(o for o in out if o["file"] == "b.py")
    assert b["match_sources"] == ["keyword"]


def test_fusion_without_metas_degrades_to_boost_only():
    vec = [vec_hit(CHUNKS[0], 0.9)]
    rg = [{"file": "b.py", "lineno": 5, "hit": "class TokenVerifier"}]
    out = fuse_results(rg, vec, top_k=3, metas=None)
    assert {o["file"] for o in out} == {"a.py"}  # cannot introduce without metas


def test_fusion_dedupes_multiple_line_hits_in_one_chunk():
    vec = []
    rg = [
        {"file": "b.py", "lineno": 2, "hit": "x"},
        {"file": "b.py", "lineno": 3, "hit": "y"},
    ]
    out = fuse_results(rg, vec, top_k=5, metas=CHUNKS)
    assert len(out) == 1


# ── ripgrep parsing ──────────────────────────────────────────────────────────
# The lexical half of the search only works if rg's output survives parsing.

@pytest.fixture
def rg_repo(tmp_path):
    """A file whose matching lines carry colons of their own."""
    src = tmp_path / "auth"
    src.mkdir()
    (src / "password.ts").write_text(
        "import { scrypt } from 'node:crypto';\n"
        "\n"
        "export async function verifyPassword(password: string, stored: string): Promise<boolean> {\n"
        "  return timingSafeEqual(hash, stored);\n"
        "}\n"
    )
    return tmp_path


def test_ripgrep_parses_lines_containing_colons(rg_repo):
    """
    A TypeScript signature has colons in the *content*; splitting the plain
    text output on colons mis-parsed the line number and dropped the hit
    entirely — which is most hits in typed code.
    """
    pytest.importorskip("shutil")
    import shutil
    if shutil.which("rg") is None:
        pytest.skip("ripgrep not installed")

    from backend.modules.search import ripgrep_candidates
    hits = ripgrep_candidates("verifyPassword", str(rg_repo))
    assert len(hits) == 1
    assert hits[0]["lineno"] == 3
    assert hits[0]["file"].endswith("password.ts")
    assert "verifyPassword" in hits[0]["hit"]


def test_ripgrep_definition_reaches_fusion(rg_repo):
    """End to end: the definition's chunk must come back tagged 'keyword'."""
    import shutil
    if shutil.which("rg") is None:
        pytest.skip("ripgrep not installed")

    from backend.modules.search import ripgrep_candidates
    target = str(rg_repo / "auth" / "password.ts")
    metas = [chunk(target, 3, 5, "export async function verifyPassword(...)")]
    hits = ripgrep_candidates("verifyPassword", str(rg_repo))
    out = fuse_results(hits, [], top_k=5, metas=metas)
    assert len(out) == 1
    assert out[0]["match_sources"] == ["keyword"]
