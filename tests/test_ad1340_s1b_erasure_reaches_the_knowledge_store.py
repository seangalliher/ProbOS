"""AD-1340 S1b (#1568): an erasure reaches the knowledge store's copy of an episode.

The request pipeline writes ``episodes/{id}.json`` into the knowledge store, and every start hands those copies to
``EpisodicMemory.seed()``. Before this slice an erasure left the copy, so the episode was live again after the next
start. Here a real memory with a real archive (the rig of ``test_ad1340_s1_eviction.py``), a real ``KnowledgeStore`` on
``tmp_path`` and the real app's ``POST /api/security/forget`` run together. Every test states its premise first. No
test sleeps, and none uses the default repository path.
"""

from __future__ import annotations

import contextlib
import dataclasses
import hashlib
import json
import logging
import shutil
from collections.abc import AsyncIterator
from pathlib import Path
from types import SimpleNamespace
from typing import Any
from unittest.mock import AsyncMock, MagicMock

import httpx
import pytest

from probos.api import create_app
from probos.config import KnowledgeConfig, SystemConfig
from probos.knowledge.store import KnowledgeStore
from probos.types import Episode, EpisodeStoreOutcome
from probos.warm_boot import WarmBootService
from tests.test_ad1340_s1_erasure import _Attachments
from tests.test_ad1340_s1_eviction import _archive_rows, _episode, _memory, _raw, _Rig
from tests.test_ad1340_s2a_lookup_route import _post, _runtime

requires_git = pytest.mark.skipif(shutil.which("git") is None, reason="git not available")

_PATH = "/srv/pump.log"
_SHA = hashlib.sha256(b"ad1340 s1b: one photograph").hexdigest()
_FORMS = {
    "episode": {"episode_id": "ep-000"},
    "agent": {"agent_id": "agent-b"},
    "resource": {"resource_path": _PATH},
}
each_form = pytest.mark.parametrize("form", list(_FORMS))


def _subject(i: int = 0, *, attachment: bool = False) -> Episode:
    """An episode that all three forms match. ``_episode(1)`` and later ones, of agent-a, match none of them."""
    word = ("alpha", "bravo")[i]
    outcome: dict[str, Any] = {"intent": "report", "success": True}
    if attachment:
        outcome["attachment_refs"] = [_SHA]
    return dataclasses.replace(
        _episode(i), agent_ids=["agent-b"], outcomes=[outcome],
        user_input=f"{word} section filed the coolant readings under {_PATH}",
    )


async def _knowledge(root: Path, *, auto_commit: bool = False) -> KnowledgeStore:
    store = KnowledgeStore(KnowledgeConfig(
        enabled=True, repo_path=str(root / "knowledge"), auto_commit=auto_commit, commit_debounce_seconds=60.0,
    ))
    await store.initialize()
    return store


def _copies(store: KnowledgeStore) -> list[str]:
    return sorted(path.name for path in (store.repo_path / "episodes").iterdir())


async def _live(rig: _Rig, *episodes: Episode) -> None:
    for episode in episodes:
        assert await rig.em.store(episode) is EpisodeStoreOutcome.STORED


def _vessel(rig: _Rig, store: Any, attachments: Any = None) -> MagicMock:
    runtime = _runtime(rig.root, rig.em)
    runtime._knowledge_store = store
    runtime.attachment_store = attachments
    return runtime


@contextlib.asynccontextmanager
async def _client(runtime: MagicMock) -> AsyncIterator[httpx.AsyncClient]:
    """The real app; an unhandled app error is the 500 that a real caller receives."""
    transport = httpx.ASGITransport(app=create_app(runtime), raise_app_exceptions=False)
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
        yield client


async def _forget(client: httpx.AsyncClient, body: dict[str, str]) -> httpx.Response:
    return await _post(client, "/api/security/forget", body)


async def _warm_boot(store: KnowledgeStore, rig: _Rig) -> None:
    await WarmBootService(
        knowledge_store=store,
        trust_network=SimpleNamespace(),
        hebbian_router=SimpleNamespace(),
        episodic_memory=rig.em,
        workflow_cache=None,
        config=SystemConfig(),
        register_designed_agent_fn=AsyncMock(),
        create_designed_pool_fn=AsyncMock(),
        add_skill_to_agents_fn=AsyncMock(),
        qa_reports={},
        pools={},
    ).restore()


def _deny_delete(patch: pytest.MonkeyPatch, name: str) -> None:
    """As Windows does while another process holds the file: a delete of this one name is refused."""
    real = Path.unlink

    def unlink(self: Path, missing_ok: bool = False) -> None:
        if self.name == name:
            raise PermissionError(13, "in use", str(self))
        real(self, missing_ok=missing_ok)

    patch.setattr(Path, "unlink", unlink)


# --- T1 to T3: every path, and every place the episode can be ------------------------------------------------------


@each_form
async def test_an_erased_episode_is_not_live_after_the_next_start(tmp_path: Path, form: str) -> None:
    store = await _knowledge(tmp_path)
    subject, control, copy_only = _subject(), _episode(1), _episode(2)
    async with _memory(tmp_path, "archive") as rig:
        await _live(rig, subject, control)
        for episode in (subject, control, copy_only):
            await store.store_episode(episode)
        async with _client(_vessel(rig, store)) as client:
            answer = await _forget(client, _FORMS[form])
        assert answer.status_code == 200, answer.text
        assert answer.json()["deleted_episode_ids"] == ["ep-000"]
        assert answer.json()["deleted_count"] == 1
        assert _raw(rig.em, ["ep-000"])["ids"] == []  # premise: the live row is gone

    async with _memory(tmp_path, "archive") as rig:  # the next start
        await _warm_boot(await _knowledge(tmp_path), rig)

        # ep-002 was never live before, so its presence shows that warm boot did seed
        assert sorted(_raw(rig.em, ["ep-000", "ep-001", "ep-002"])["ids"]) == ["ep-001", "ep-002"]


@each_form
async def test_an_erasure_reaches_the_copy_of_an_archived_episode(tmp_path: Path, form: str) -> None:
    store = await _knowledge(tmp_path)
    async with _memory(tmp_path, "archive") as rig:
        await _live(rig, _subject())
        await store.store_episode(_subject())
        await store.store_episode(_episode(1))
        assert await rig.em.evict_by_ids(["ep-000"], reason="activation_decay") == 1
        assert _raw(rig.em, ["ep-000"])["ids"] == []  # premise: only in the archive ...
        assert [row["episode_id"] for row in _archive_rows(rig.root)] == ["ep-000"]
        assert _copies(store) == ["ep-000.json", "ep-001.json"]  # ... and in the knowledge store

        async with _client(_vessel(rig, store)) as client:
            answer = await _forget(client, _FORMS[form])

        assert answer.status_code == 200, answer.text
        assert answer.json()["deleted_episode_ids"] == ["ep-000"]
        assert _archive_rows(rig.root) == []
        assert _copies(store) == ["ep-001.json"]


@each_form
async def test_an_episode_that_only_the_knowledge_store_holds_is_erased(tmp_path: Path, form: str) -> None:
    store = await _knowledge(tmp_path)
    async with _memory(tmp_path, "archive") as rig:
        await store.store_episode(_subject())  # as the pipeline does when the live store refused the episode
        await store.store_episode(_episode(1))
        assert _raw(rig.em, ["ep-000"])["ids"] == [] and _archive_rows(rig.root) == []  # premise: nowhere else

        async with _client(_vessel(rig, store)) as client:
            answer = await _forget(client, _FORMS[form])

        assert answer.status_code == 200, answer.text
        assert answer.json()["deleted_episode_ids"] == ["ep-000"]
        assert answer.json()["deleted_count"] == 1
        assert _copies(store) == ["ep-001.json"]


# --- T4, T5: a copy that cannot be deleted --------------------------------------------------------------------------


async def test_a_copy_that_cannot_be_deleted_leaves_the_episode_whole(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
) -> None:
    store, attachments = await _knowledge(tmp_path), _Attachments()
    async with _memory(tmp_path, "archive") as rig:
        await _live(rig, _subject(attachment=True))
        await store.store_episode(_subject(attachment=True))
        async with _client(_vessel(rig, store, attachments)) as client:
            with monkeypatch.context() as patch:
                _deny_delete(patch, "ep-000.json")
                refused = await _forget(client, _FORMS["episode"])

            assert refused.status_code == 500
            assert _raw(rig.em, ["ep-000"])["ids"] == ["ep-000"]
            assert _copies(store) == ["ep-000.json"]
            assert attachments.unlinked == []

            answer = await _forget(client, _FORMS["episode"])

        assert answer.status_code == 200, answer.text
        assert _raw(rig.em, ["ep-000"])["ids"] == []
        assert _copies(store) == []
        assert attachments.unlinked == [_SHA]


@pytest.mark.parametrize("whole", ["ep-000", "ep-001"], ids=["first", "second"])
async def test_a_cascade_erases_the_rest_and_keeps_what_the_whole_episode_names(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, whole: str,
) -> None:
    """Both episodes match and name one attachment. Whichever stays whole still holds it, in either order."""
    store, attachments = await _knowledge(tmp_path), _Attachments()
    both = [_subject(0, attachment=True), _subject(1, attachment=True)]
    async with _memory(tmp_path, "archive") as rig:
        await _live(rig, *both)
        for episode in both:
            await store.store_episode(episode)
        async with _client(_vessel(rig, store, attachments)) as client:
            with monkeypatch.context() as patch:
                _deny_delete(patch, f"{whole}.json")
                partial = await _forget(client, _FORMS["agent"])

            assert partial.status_code == 500
            assert _raw(rig.em, ["ep-000", "ep-001"])["ids"] == [whole]
            assert _copies(store) == [f"{whole}.json"]
            assert attachments.unlinked == []

            answer = await _forget(client, _FORMS["agent"])

        assert answer.status_code == 200, answer.text
        assert answer.json()["deleted_episode_ids"] == [whole]
        assert _copies(store) == []
        assert attachments.unlinked == [_SHA]


# --- T6, T7: ids that name no copy, and a copy that cannot be read --------------------------------------------------


@pytest.mark.parametrize(
    "episode_id", ["../agents/scout", "what?", "EP-000"], ids=["separator", "refused-character", "letter-case"],
)
async def test_an_id_that_names_no_copy_deletes_nothing(tmp_path: Path, episode_id: str) -> None:
    store = await _knowledge(tmp_path)
    agent_file = store.repo_path / "agents" / "scout.json"
    agent_file.write_text("{}", encoding="utf-8")
    async with _memory(tmp_path, "archive") as rig:
        await store.store_episode(_subject())

        async with _client(_vessel(rig, store)) as client:
            answer = await _forget(client, {"episode_id": episode_id})

        assert answer.status_code == 200, answer.text
        assert answer.json()["deleted_episode_ids"] == []
        assert agent_file.is_file()
        assert _copies(store) == ["ep-000.json"]


async def test_a_copy_that_cannot_be_read_is_reported_after_the_matches_are_erased(
    tmp_path: Path, caplog: pytest.LogCaptureFixture,
) -> None:
    store = await _knowledge(tmp_path)
    (store.repo_path / "episodes" / "broken.json").write_text('{"user_input": "private words', encoding="utf-8")
    async with _memory(tmp_path, "archive") as rig:
        await _live(rig, _subject())
        await store.store_episode(_subject())
        async with _client(_vessel(rig, store)) as client:
            with caplog.at_level(logging.WARNING):
                incomplete = await _forget(client, _FORMS["agent"])

            assert incomplete.status_code == 500
            assert _raw(rig.em, ["ep-000"])["ids"] == []
            assert _copies(store) == ["broken.json"]
            named = [r.getMessage() for r in caplog.records if r.name == "probos.knowledge.store"]
            assert len(named) == 1 and "episode copy broken.json could not be read" in named[0]
            assert "private words" not in caplog.text

            by_id = await _forget(client, {"episode_id": "broken"})
            assert by_id.status_code == 200, by_id.text
            assert _copies(store) == []

            again = await _forget(client, _FORMS["agent"])
            assert again.status_code == 200, again.text


# --- T8 to T11: the Git history -------------------------------------------------------------------------------------


async def _commit_versions(store: KnowledgeStore, count: int) -> None:
    for version in range(count):
        await store.store_episode(dataclasses.replace(_subject(), reflection=f"version {version}"))
        await store.flush()


@requires_git
@pytest.mark.parametrize("versions", [1, 2], ids=["one-version", "two-versions"])
async def test_a_rollback_never_writes_an_erased_copy_back(tmp_path: Path, versions: int) -> None:
    """The commit of the delete is itself one of the file's commits, so one earlier version is enough to go back to."""
    store = await _knowledge(tmp_path, auto_commit=True)
    await _commit_versions(store, versions)
    async with _memory(tmp_path, "archive") as rig:
        async with _client(_vessel(rig, store)) as client:
            answer = await _forget(client, _FORMS["episode"])
        assert answer.status_code == 200, answer.text
        assert _copies(store) == []
        await store.flush()
        assert len(await store.artifact_history("episode", "ep-000")) == versions + 1  # premise: there is a way back

        assert await store.rollback_artifact("episode", "ep-000") is False

        assert _copies(store) == []


@requires_git
async def test_a_rollback_of_a_copy_that_is_there_still_works(tmp_path: Path) -> None:
    store = await _knowledge(tmp_path, auto_commit=True)
    await _commit_versions(store, 2)
    path = store.repo_path / "episodes" / "ep-000.json"
    assert json.loads(path.read_text(encoding="utf-8"))["reflection"] == "version 1"  # premise

    assert await store.rollback_artifact("episode", "ep-000") is True

    assert json.loads(path.read_text(encoding="utf-8"))["reflection"] == "version 0"


@requires_git
async def test_an_erasure_during_a_rollback_wins(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    store = await _knowledge(tmp_path, auto_commit=True)
    await _commit_versions(store, 2)
    real, shown = store._git_run, []  # test-only private access: the rollback's Git reads

    async def git_run(*args: str) -> Any:
        answer = await real(*args)
        if args[0] == "show":
            shown.append(answer.returncode)
            (store.repo_path / "episodes" / "ep-000.json").unlink()  # the copy goes while the rollback waits for Git
        return answer

    monkeypatch.setattr(store, "_git_run", git_run)

    assert await store.rollback_artifact("episode", "ep-000") is False

    assert shown == [0]  # premise: the rollback had an earlier version in hand
    assert _copies(store) == []


@requires_git
async def test_the_delete_is_committed_without_the_episodes_id(tmp_path: Path) -> None:
    store = await _knowledge(tmp_path, auto_commit=True)
    await _commit_versions(store, 1)
    assert "episodes/ep-000.json" in (await store._git_run("ls-files")).stdout  # premise: tracked
    async with _memory(tmp_path, "archive") as rig:
        async with _client(_vessel(rig, store)) as client:
            answer = await _forget(client, _FORMS["episode"])
        assert answer.status_code == 200, answer.text

        await store.flush()

        assert [commit["message"] for commit in await store.recent_commits(1)] == ["Erase an episode copy"]
        assert "episodes/ep-000.json" not in (await store._git_run("ls-files")).stdout


# --- T12: no real store ---------------------------------------------------------------------------------------------


async def test_a_runtime_without_a_real_store_erases_as_before(tmp_path: Path) -> None:
    async with _memory(tmp_path, "archive") as rig:
        await _live(rig, _subject())
        async with _client(_vessel(rig, MagicMock())) as client:
            answer = await _forget(client, _FORMS["episode"])

        assert answer.status_code == 200, answer.text
        assert answer.json()["deleted_episode_ids"] == ["ep-000"]
        assert _raw(rig.em, ["ep-000"])["ids"] == []
