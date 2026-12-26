"""AD-1377 (#1934): GET requests to GitHub's REST API, shared by the ship's GitHub clients.

``GitHubReader`` holds the credential source and the HTTP client factory. Its ``reads`` gives a ``GitHubReads``, whose
one request method is ``get``. ``cognitive.repair_issue.GitHubIssueClient`` builds on the reader and adds the
Captain-approved filing (AD-1206); the crew's lookup (``cognitive.issue_lookup``) holds a plain reader, which has no
method that writes.

The credential goes into the request header and nowhere else. A failed request raises ``GitHubReadFailed`` with a code
and GitHub's status, never with the library's error text or the response text: such an error can quote a header.
"""

from __future__ import annotations

from collections.abc import AsyncIterator, Callable, Mapping
from contextlib import asynccontextmanager
from dataclasses import dataclass
from typing import Any, Final, Protocol

import httpx

GITHUB_API: Final = "https://api.github.com"


class Credentials(Protocol):
    def get(self, name: str, *, requester: str = "unknown") -> str | None: ...


class GitHubReadFailed(Exception):
    """A read that gave no answer. ``code`` is absent, credential, rate_limited, moved, unreachable or unexpected."""

    def __init__(self, code: str, status: int | None = None) -> None:
        super().__init__(code)
        self.code = code
        self.status = status


@dataclass(frozen=True)
class GitHubPage:
    """One answer: its JSON value, and whether GitHub names a next page."""

    data: Any
    more: bool


def github_headers(token: str | None) -> dict[str, str]:
    """The headers of a GitHub REST request, with ``token`` as its credential when there is one."""
    headers = {
        "Accept": "application/vnd.github+json",
        "X-GitHub-Api-Version": "2022-11-28",
    }
    if token:
        headers["Authorization"] = f"Bearer {token}"
    return headers


def _failure_code(response: httpx.Response) -> str:
    status = response.status_code
    if status in (404, 410):
        return "absent"
    if status == 429 or (status == 403 and (
        response.headers.get("x-ratelimit-remaining") == "0" or "retry-after" in response.headers
    )):
        return "rate_limited"
    if status in (401, 403):
        return "credential"
    if 300 <= status < 400:
        return "moved"
    return "unreachable" if status >= 500 else "unexpected"


class GitHubReads:
    """GET requests over one HTTP client with one credential."""

    def __init__(self, client: httpx.AsyncClient, token: str | None) -> None:
        self._client = client
        self._headers = github_headers(token)

    async def get(self, path: str, params: Mapping[str, Any] | None = None) -> GitHubPage:
        """The answer of GitHub's REST API at ``path``; ``GitHubReadFailed`` for anything but a 200 with JSON."""
        try:
            response = await self._client.get(f"{GITHUB_API}{path}", params=params, headers=self._headers)
        except Exception as error:
            network = isinstance(error, httpx.TransportError) and not isinstance(error, httpx.LocalProtocolError)
            raise GitHubReadFailed("unreachable" if network else "unexpected") from None
        if response.status_code != 200:
            raise GitHubReadFailed(_failure_code(response), response.status_code)
        try:
            return GitHubPage(response.json(), "next" in response.links)
        except ValueError:
            raise GitHubReadFailed("unexpected", 200) from None


class GitHubReader:
    """The ship's GitHub credential and HTTP client, for reading."""

    def __init__(
        self, *, credential_store: Credentials | None,
        http_client_factory: Callable[[], httpx.AsyncClient],
        requester: str,
    ) -> None:
        self._credentials = credential_store
        self._http = http_client_factory
        self._requester = requester

    def _token(self) -> str | None:
        return (
            self._credentials.get("github", requester=self._requester)
            if self._credentials is not None else None
        )

    @asynccontextmanager
    async def reads(self) -> AsyncIterator[GitHubReads]:
        """One HTTP client for a set of reads. The credential is asked for once; with none, requests carry none."""
        token = self._token()
        async with self._http() as client:
            yield GitHubReads(client, token)
