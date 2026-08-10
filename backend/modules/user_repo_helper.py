"""
Helper functions for user-specific repository operations.
Ensures users can only access their own repositories.
"""
from typing import List, Optional, TYPE_CHECKING
from pathlib import Path

if TYPE_CHECKING:  # avoids importing Flask/SQLAlchemy just to satisfy a type hint,
    from backend.modules.user_auth import UserAuth  # so these helpers stay unit-testable


def _resolved_repo_roots(user_auth: "UserAuth", user_id: int) -> List[Path]:
    """Resolved on-disk paths of every repository registered to a user."""
    roots = []
    for repo in user_auth.get_user_repositories(user_id):
        try:
            roots.append(Path(repo.repo_path).expanduser().resolve())
        except (OSError, RuntimeError):
            continue  # unresolvable path (broken symlink, removed drive) — skip
    return roots


def resolve_user_repo(user_auth: "UserAuth", user_id: int, repo_dir: str) -> Optional[Path]:
    """
    Resolve `repo_dir` and return it only if this user registered that exact path.

    Compares fully resolved paths rather than repository *names*: `repo_id` is
    just the directory basename, so a name-only check would let any directory
    that happens to share a basename with one of the user's repositories through.

    Returns:
        The resolved path, or None if the user has no such repository.
    """
    if not repo_dir:
        return None
    try:
        target = Path(repo_dir).expanduser().resolve()
    except (OSError, RuntimeError):
        return None
    return target if target in _resolved_repo_roots(user_auth, user_id) else None


def resolve_user_file(user_auth: "UserAuth", user_id: int, file_path: str) -> Optional[Path]:
    """
    Resolve `file_path` and return it only if it sits inside one of the user's
    repositories.

    Resolving first is what defeats `../` traversal: the path is normalised
    before it is compared against the allowed roots, so a caller cannot climb
    out of a repository it legitimately owns.

    Returns:
        The resolved path, or None if it falls outside every repository.
    """
    if not file_path:
        return None
    try:
        target = Path(file_path).expanduser().resolve()
    except (OSError, RuntimeError):
        return None
    for root in _resolved_repo_roots(user_auth, user_id):
        if target == root or root in target.parents:
            return target
    return None


def resolve_under_roots(path: str, roots: List[str]) -> Optional[Path]:
    """
    Resolve `path` and return it only if it sits under one of `roots`.

    An empty `roots` list means no restriction: the path resolves freely.
    This is the ALLOWED_REPO_ROOTS check — it scopes which directories a
    client may hand to the indexing and generation endpoints. Resolving
    before comparing is what defeats `../` here, exactly as in
    resolve_user_file above.
    """
    if not path:
        return None
    try:
        target = Path(path).expanduser().resolve()
    except (OSError, RuntimeError):
        return None
    if not roots:
        return target
    for root in roots:
        try:
            root_resolved = Path(root).expanduser().resolve()
        except (OSError, RuntimeError):
            continue
        if target == root_resolved or root_resolved in target.parents:
            return target
    return None


def get_user_repo_dirs(user_auth: "UserAuth", user_id: int) -> List[str]:
    """
    Get list of repository directories for a user.
    
    Args:
        user_auth: UserAuth instance
        user_id: User ID
    
    Returns:
        List of repository directory paths
    """
    user_repos = user_auth.get_user_repositories(user_id)
    return [repo.repo_path for repo in user_repos if repo.is_indexed]


def verify_user_owns_repo(user_auth: "UserAuth", user_id: int, repo_dir: str) -> bool:
    """
    Verify that a repository belongs to a user.
    
    Args:
        user_auth: UserAuth instance
        user_id: User ID
        repo_dir: Repository directory path
    
    Returns:
        True if user owns the repo, False otherwise
    """
    # Compares resolved paths, not `repo_id`. `repo_id` is only the directory
    # basename, so matching on it would accept any directory sharing a name with
    # one of this user's repositories — including one belonging to someone else.
    return resolve_user_repo(user_auth, user_id, repo_dir) is not None


def get_user_repo_ids(user_auth: "UserAuth", user_id: int) -> List[str]:
    """
    Get list of repository IDs for a user.
    
    Args:
        user_auth: UserAuth instance
        user_id: User ID
    
    Returns:
        List of repository IDs
    """
    user_repos = user_auth.get_user_repositories(user_id)
    return [repo.repo_id for repo in user_repos if repo.is_indexed]

