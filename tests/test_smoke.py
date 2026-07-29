"""Fast smoke tests for CI.

These assert the core indexing pipeline works with no network calls, API keys,
or running server — enough to catch a broken import or a regressed parser on
every push.
"""
from pathlib import Path

from backend.modules import parser

REPO = Path(__file__).resolve().parents[1]


def test_tree_sitter_available():
    assert parser.TREE_SITTER_AVAILABLE, "tree-sitter grammars failed to load"


def test_semantic_chunks_on_python_class():
    chunks = parser.semantic_chunks(REPO / "backend" / "modules" / "vector_store.py")
    types = {c["type"] for c in chunks}
    assert "class" in types, f"expected a class chunk, got {types}"
    assert "method" in types, f"expected method chunks, got {types}"
    for c in chunks:
        assert c["start"] <= c["end"]
        assert c["snippet"].strip()


def test_typescript_functions_are_chunked():
    ts = REPO / "vscode-extension" / "src" / "auth.ts"
    chunks = parser.treesitter_chunks(ts, ts.read_text(encoding="utf-8", errors="ignore"))
    assert any(c["type"] == "function" for c in chunks), "no TS functions extracted"


def test_slice_repo_is_mostly_semantic():
    chunks = parser.slice_repo(str(REPO / "backend" / "modules"))
    assert chunks, "no chunks produced"
    semantic = [c for c in chunks
                if c["type"] in ("function", "class", "method", "interface", "enum")]
    # backend/modules is real source — the overwhelming majority of chunks
    # should be true semantic units, not line-based fallback.
    assert len(semantic) > 0.8 * len(chunks), (
        f"only {len(semantic)}/{len(chunks)} chunks were semantic"
    )
