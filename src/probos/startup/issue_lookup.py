"""AD-1377 (#1934): the commit this vessel started from, and the registration of the crew's issue lookup.

The commit is read from the checkout's git data as files, with no subprocess, once, at the start: the checkout can move
under a running vessel. Edits that were not committed are not seen.
"""

from __future__ import annotations

import logging
import re
from collections.abc import Callable
from pathlib import Path
from typing import TYPE_CHECKING, Final

import httpx

from probos.cognitive.github_reader import Credentials, GitHubReader
from probos.cognitive.issue_lookup import IssueLookup
from probos.tools.drill_query_tool import DEPARTMENTS, RANK_PERMISSIONS
from probos.tools.github_issue_tool import TOOL_ID, GitHubIssueTool

if TYPE_CHECKING:
    from probos.security.secret_masking import SecretMasker
    from probos.tools.registry import ToolRegistry

logger = logging.getLogger(__name__)

#: The checkout, when the package runs from ``<checkout>/src/probos``; in an installed package it holds no ``.git``.
SOURCE_ROOT: Final = Path(__file__).parents[3]
_COMMIT = re.compile(r"[0-9a-f]{40}(?:[0-9a-f]{24})?")


def _commit(text: str) -> str | None:
    return text if _COMMIT.fullmatch(text) else None


def _head(git: Path) -> str | None:
    """The commit of ``HEAD`` in the git data ``git`` names: a directory, or a worktree's file that points at one."""
    if git.is_file():
        label, _, target = git.read_text(encoding="utf-8").partition(":")
        if label != "gitdir":
            return None
        git = git.parent / target.strip()
    shared = git
    if (git / "commondir").is_file():
        shared = git / (git / "commondir").read_text(encoding="utf-8").strip()
    label, _, ref = (git / "HEAD").read_text(encoding="utf-8").strip().partition(": ")
    if label != "ref":
        return _commit(label)
    if not ref.startswith("refs/") or ".." in ref:
        return None
    if (shared / ref).is_file():
        return _commit((shared / ref).read_text(encoding="utf-8").strip())
    for line in (shared / "packed-refs").read_text(encoding="utf-8").splitlines():
        packed, _, name = line.partition(" ")
        if name == ref:
            return _commit(packed)
    return None


def read_boot_commit(root: Path) -> str | None:
    """The commit checked out at ``root``, or None when there is no checkout or its git data gives none."""
    try:
        git = root / ".git"
        found = _head(git) if git.exists() else None
    except (OSError, ValueError) as error:
        logger.warning("AD-1377: the vessel's commit was not read (%s); it is unknown for this run", type(error).__name__)
        return None
    logger.info("AD-1377: vessel commit at start: %s", found or "unknown")
    return found


def register_github_issue_tool(
    tool_registry: ToolRegistry | None,
    *,
    repository: str,
    credential_store: Credentials | None,
    boot_commit: str | None,
    http_client_factory: Callable[[], httpx.AsyncClient] | None = None,
    secret_masker_fn: Callable[[], SecretMasker | None] = lambda: None,
) -> bool:
    """Register ``github_issue`` over ``repository`` for the six crew departments, read from ensign up, as
    ``drill_query``. False, registering nothing, when ``repository`` (``agentic_tools.issue_lookup_repository``) is
    empty, ``tool_registry`` is None or the registry already holds the tool. ``secret_masker_fn`` is asked at each
    lookup, because the runtime builds its masker later."""
    if not repository or tool_registry is None or tool_registry.get(TOOL_ID) is not None:
        return False
    reader = GitHubReader(
        credential_store=credential_store,
        http_client_factory=http_client_factory or (lambda: httpx.AsyncClient(timeout=20.0, follow_redirects=False)),
        requester=TOOL_ID,
    )
    tool_registry.register(
        GitHubIssueTool(IssueLookup(
            repository=repository, reader=reader, boot_commit=boot_commit, secret_masker_fn=secret_masker_fn,
        )),
        provider="github",
        tags=[TOOL_ID, "github", "read_only"],
        allowed_departments=DEPARTMENTS,
        default_permissions=dict(RANK_PERMISSIONS),
    )
    logger.info("AD-1377: %s registered for the six crew departments, reading %s", TOOL_ID, repository)
    return True
