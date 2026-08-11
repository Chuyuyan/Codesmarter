import os
import subprocess, json
from pathlib import Path
from typing import List, Dict
from backend.config import TOP_K_RG, TOP_K_EMB

def ripgrep_candidates(query: str, repo_dir: str, top_k=TOP_K_RG) -> List[Dict]:
    """
    Shell out to rg and return the matching lines as short fragments.
    rg flags used:
      --json structured output; -S smart-case matching
      --sort path deterministic order; -m 3 matches per file
      --iglob excludes dependency / build / VCS directories
    """
    try:
        # Build ripgrep command with ignore patterns
        from backend.config import DEFAULT_IGNORE_PATTERNS
        
        # --sort path: ripgrep walks directories in parallel by default, so its
        # output order is nondeterministic. Since the caller keeps only the
        # first `top_k` lines, an unsorted stream silently drops an arbitrary
        # subset of matches — the same query could find a function's definition
        # on one run and only its call site on the next. Sorting costs the
        # parallel walk but makes the lexical half of the search reproducible.
        # -m 3: at most three matches per file, so one file that mentions the
        # term everywhere cannot consume the whole budget before rg reaches the
        # file that defines it.
        rg = ["rg", "--json", "-S", "--sort", "path", "-m", "3", query, repo_dir]
        
        # Add ignore globs for common patterns
        ignore_globs = [
            "!node_modules/**",
            "!__pycache__/**",
            "!.git/**",
            "!.next/**",
            "!dist/**",
            "!build/**",
            "!.venv/**",
            "!venv/**",
            "!*.log",
        ]
        
        # Add ignore patterns
        for pattern in ignore_globs:
            rg.extend(["--iglob", pattern])
        
        out = subprocess.check_output(rg, text=True, errors="ignore")
    except Exception:
        return []

    # Parse rg's JSON output rather than its "path:line:content" text form.
    # Splitting that text on colons cannot be done reliably: the *matched code*
    # usually contains colons of its own (`password: string`, dict literals,
    # URLs), and Windows paths start with one. Guessing which colons are the
    # separators silently dropped every hit whose line contained a colon —
    # which, in typed code, is most of them.
    hits = []
    for line in out.splitlines():
        if len(hits) >= top_k:
            break
        try:
            event = json.loads(line)
        except ValueError:
            continue
        if event.get("type") != "match":
            continue
        data = event.get("data", {})
        path = (data.get("path") or {}).get("text")
        lineno = data.get("line_number")
        if not path or not lineno:
            continue  # binary match or a path rg could not decode as UTF-8
        hits.append({
            "file": path,
            "lineno": lineno,
            "hit": (data.get("lines") or {}).get("text", "").rstrip("\n"),
        })
    return hits

def fuse_results(rg_hits: List[Dict], vec_hits: List[Dict], top_k=6, metas: List[Dict] = None) -> List[Dict]:
    """
    Reciprocal-rank fusion of the two searches.

    Each list contributes 1/(K + rank) per result, so a chunk found by both
    searches outranks a chunk found by either alone — no score calibration
    between cosine similarity and keyword matching needed, which is the whole
    appeal of RRF.

    When `metas` (the indexed chunks) is provided, every ripgrep line hit is
    mapped to the chunk containing that line, and those chunks join the
    candidate pool directly. This is what lets an exact identifier match
    surface even when vector recall misses the chunk entirely — without it,
    the lexical search could only re-rank what the vector search already
    found. Without `metas` (no index available), it falls back to exactly
    that weaker behavior.

    Each returned chunk carries `match_sources` ("semantic" / "keyword") so
    callers can show *why* a result surfaced.
    """
    K = 60  # standard RRF constant; dampens the top ranks' dominance

    fused: Dict[tuple, list] = {}  # (file, start, end) -> [score, chunk, sources]

    def contribute(chunk: Dict, rank: int, source: str):
        key = (chunk.get("file"), chunk.get("start"), chunk.get("end"))
        entry = fused.setdefault(key, [0.0, chunk, set()])
        entry[0] += 1.0 / (K + rank)
        entry[2].add(source)

    for rank, v in enumerate(vec_hits):
        contribute(v, rank, "semantic")

    if metas is not None:
        # Map line hits to their containing chunks. Paths are normalised as
        # strings (abspath, no symlink resolution) so the comparison does not
        # cost a syscall per chunk.
        by_file: Dict[str, List[Dict]] = {}
        for m in metas:
            by_file.setdefault(os.path.abspath(m["file"]), []).append(m)

        lexical_rank = 0
        seen = set()
        for h in rg_hits:
            for m in by_file.get(os.path.abspath(h["file"]), []):
                if m["start"] <= h["lineno"] <= m["end"]:
                    key = (m["file"], m["start"], m["end"])
                    if key not in seen:
                        seen.add(key)
                        contribute(dict(m), lexical_rank, "keyword")
                        lexical_rank += 1
                    break
    else:
        # No chunk metadata: the lexical side can only boost, not introduce.
        rg_files = {h["file"] for h in rg_hits}
        for rank, v in enumerate(vec_hits):
            if v["file"] in rg_files:
                contribute(v, rank, "keyword")

    ranked = sorted(fused.values(), key=lambda e: e[0], reverse=True)
    out = []
    for score, chunk, sources in ranked[:top_k]:
        c = dict(chunk)
        c["score_rrf"] = round(score, 5)
        c["match_sources"] = sorted(sources)
        out.append(c)
    return out

