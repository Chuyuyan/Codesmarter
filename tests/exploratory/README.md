# Exploratory scripts

Manual probe scripts written while building the retrieval, chunking, and API
layers — most expect a running server and exercise one endpoint or module by
hand. They are kept as a record of how each piece was verified during
development, but they are not part of the test suite.

The actual suite lives one level up: `tests/test_smoke.py` (tree-sitter
chunking) and `tests/test_repo_access.py` (access-control guards). CI runs
both on every push.
