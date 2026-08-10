"""
Tests for the repository access guards.

Every endpoint that takes a `repo_dir` or `file_path` is handed an arbitrary
path by the caller, so these two helpers are what stand between an authenticated
user and any file the server process can read. They are pure path logic — no
Flask, no database — which is why they can be tested directly here.
"""
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from backend.modules.user_repo_helper import (  # noqa: E402
    resolve_user_file, resolve_user_repo, verify_user_owns_repo
)


class FakeRepo:
    def __init__(self, repo_path):
        self.repo_path = str(repo_path)
        self.repo_id = Path(repo_path).name
        self.is_indexed = True


class FakeAuth:
    """Stands in for UserAuth: the helpers only call get_user_repositories."""

    def __init__(self, repos_by_user):
        self._repos = repos_by_user

    def get_user_repositories(self, user_id):
        return [FakeRepo(p) for p in self._repos.get(user_id, [])]


@pytest.fixture
def workspace(tmp_path):
    """Two users, one repo each, plus a directory nobody registered."""
    alice_repo = tmp_path / "alice" / "project"
    bob_repo = tmp_path / "bob" / "project"        # same basename as Alice's
    secrets_dir = tmp_path / "unregistered"
    for d in (alice_repo, bob_repo, secrets_dir):
        d.mkdir(parents=True)
    (alice_repo / "main.py").write_text("print('hi')\n")
    (bob_repo / "main.py").write_text("print('bob')\n")
    (secrets_dir / "id_rsa").write_text("PRIVATE KEY\n")

    auth = FakeAuth({1: [alice_repo], 2: [bob_repo]})
    return auth, alice_repo, bob_repo, secrets_dir


def test_owner_can_reach_own_repo(workspace):
    auth, alice_repo, _, _ = workspace
    assert resolve_user_repo(auth, 1, str(alice_repo)) == alice_repo.resolve()
    assert verify_user_owns_repo(auth, 1, str(alice_repo))


def test_same_basename_is_not_the_same_repo(workspace):
    """repo_id is only the directory name, so Bob's repo must not pass as Alice's."""
    auth, _, bob_repo, _ = workspace
    assert resolve_user_repo(auth, 1, str(bob_repo)) is None
    assert not verify_user_owns_repo(auth, 1, str(bob_repo))


def test_unregistered_directory_is_rejected(workspace):
    auth, _, _, secrets_dir = workspace
    assert resolve_user_repo(auth, 1, str(secrets_dir)) is None


def test_file_inside_own_repo_is_allowed(workspace):
    auth, alice_repo, _, _ = workspace
    target = alice_repo / "main.py"
    assert resolve_user_file(auth, 1, str(target)) == target.resolve()


def test_file_outside_every_repo_is_rejected(workspace):
    auth, _, _, secrets_dir = workspace
    assert resolve_user_file(auth, 1, str(secrets_dir / "id_rsa")) is None


def test_traversal_out_of_an_owned_repo_is_rejected(workspace):
    """`../` is normalised before the comparison, so it cannot climb out."""
    auth, alice_repo, _, secrets_dir = workspace
    escape = alice_repo / ".." / ".." / "unregistered" / "id_rsa"
    assert escape.resolve() == (secrets_dir / "id_rsa").resolve()  # it does point there
    assert resolve_user_file(auth, 1, str(escape)) is None         # and is still refused


def test_user_with_no_repos_reaches_nothing(workspace):
    auth, alice_repo, _, _ = workspace
    assert resolve_user_repo(auth, 99, str(alice_repo)) is None
    assert resolve_user_file(auth, 99, str(alice_repo / "main.py")) is None


@pytest.mark.parametrize("empty", [None, ""])
def test_missing_path_is_rejected(workspace, empty):
    auth, _, _, _ = workspace
    assert resolve_user_repo(auth, 1, empty) is None
    assert resolve_user_file(auth, 1, empty) is None
