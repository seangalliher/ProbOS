"""BF-1175 (#2313): a password or key that ProbOS holds is masked in every Oracle result, on every way out.

The contract is ``prompts/bf-1175-passwords-and-keys-are-masked-in-every-oracle-result.md``. The Oracle, the masker, the
records store, the YAML it loads, the episodic store, the tool, its registry and its executor are real; the semantic layer
and the graph are doubles that return what they are given, and an agent's row is written by the real index. The last test
boots a runtime. Every value is made up.
Does not prove: that a value ProbOS does not hold is masked (it is not), or who may ask (#2322).
"""

from __future__ import annotations

import asyncio
import base64
import datetime
import inspect
import json
import logging
import threading
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import pytest

from probos.cognitive.dm_targeted_lookup import LookupDispatcher
from probos.cognitive.llm_client import MockLLMClient
from probos.cognitive.oracle_service import OracleService
from probos.config import SystemConfig
from probos.config_models.agentic import DmTargetedLookupConfig
from probos.credential_store import CredentialStore
from probos.knowledge.edges import KnowledgeEdge, KnowledgeEntityType, KnowledgeRelationType
from probos.knowledge.records_store import RecordsStore
from probos.knowledge.semantic import SemanticKnowledgeLayer
from probos.routers.system import oracle_query
from probos.runtime import ProbOSRuntime
from probos.security.secret_masking import (
    MASKING_FAILED_TEXT,
    EnvSecretSource,
    SecretMasker,
    SecretRegistry,
    secret_masker_of,
)
from probos.startup import finalize as finalize_module
from probos.tools.executor import ToolExecutor, wire_secret_masked_event
from probos.tools.oracle_query_tool import OracleQueryTool
from probos.types import Episode
from tests.test_ad1139_oracle_query_tool import _registered_oracle_tool
from tests.test_bf949_notebook_reader_identity import _store
from tests.test_bf1169_oracle_needs_an_agent_id import EPISODE_TEXT, OWNER, _memory_of_owner, _search_rows

TOKEN = "tok-Q7f2Lx9Pz4Wm8Rk3"  # 20 characters
PLACEHOLDER = "<secret:db>"
STORED = f"The key is {TOKEN}, keep it."
SHOWN = f"The key is {PLACEHOLDER}, keep it."


class _Shelf:
    """A semantic layer that returns the rows it holds."""

    def __init__(self, *rows: dict[str, Any]) -> None:
        self.rows = list(rows)

    async def search(
        self, query: str, types: list[str] | None = None, limit: int = 10, *, include_episodes: bool = True,
    ) -> list[dict[str, Any]]:
        return self.rows[:limit]

    def stats(self) -> dict[str, int]:
        return {}


class _Graph:
    """A knowledge graph with one fact, about the vault, whose other end holds the stored value."""

    async def find_edges(self, **asked: Any) -> list[KnowledgeEdge]:
        if asked.get("source_id") != "vault":
            return []
        return [KnowledgeEdge(
            source_type=KnowledgeEntityType.AGENT, source_id="vault", relation=KnowledgeRelationType.DEPENDS_ON,
            target_type=KnowledgeEntityType.CAPABILITY, target_id=TOKEN, id="edge-1",
        )]

    async def traverse(self, **asked: Any) -> list[list[KnowledgeEdge]]:
        return []


def _row(document: str, metadata: dict[Any, Any] | None = None, *, kind: str = "skill") -> dict[str, Any]:
    return {"type": kind, "id": "s0", "document": document, "score": 0.4, "metadata": metadata or {}}


class _AgentRows:
    """The index's collection of agents: it keeps the row that the real index writes."""

    row: dict[str, Any]

    def upsert(self, *, ids: list[str], documents: list[str], metadatas: list[dict[str, Any]]) -> None:
        self.row = _row(documents[0], metadatas[0], kind="agent")


async def _agent_row(tmp_path: Path, description: str, source: str) -> dict[str, Any]:
    index, rows = SemanticKnowledgeLayer(db_path=tmp_path / "semantic"), _AgentRows()
    index._collections["agents"] = rows
    await index.index_agent("scout", "look", description, "", source_snippet=source)
    return rows.row


def _record(store: RecordsStore, name: str, body: str, frontmatter: str = "") -> None:
    """A record as a file, because the store's own writer refuses some of what its reader loads."""
    path = store.repo_path / "notebooks" / f"{name}.md"
    path.write_text(f"---\nauthor: Ezri\nclassification: ship\n{frontmatter}\n---\n\n{body}\n", encoding="utf-8")


class _ReadingMasker(SecretMasker):
    """Counts the characters it is asked to read."""

    read = 0

    def mask_text(self, text: str, *, cut: bool = False) -> Any:
        self.read += len(text)
        return super().mask_text(text, cut=cut)


class _CopiedText(str):
    """Counts the characters of the pieces that are taken out of it."""

    copied = 0

    def __getitem__(self, key: Any) -> str:
        piece = str.__getitem__(self, key)
        self.copied += len(piece)
        return piece


def _masker(
    tmp_path: Path, values: dict[str, str] | None = None, *, kind: type[SecretMasker] = SecretMasker, **options: Any,
) -> SecretMasker:
    """The real masker over a credential store that holds ``values`` (by default the token, named ``db``)."""
    path = tmp_path / "secrets.json"
    path.write_text(json.dumps({"db": TOKEN} if values is None else values), encoding="utf-8")
    return kind(
        credential_store=CredentialStore(store_path=path), registry=SecretRegistry(), env_source=EnvSecretSource({}),
        **options,
    )


def _oracle(ship: Any, **stores: Any) -> OracleService:
    """An Oracle wired as startup wires it. One that takes no masker gets none, so that a tree without the repair fails
    on what is shown and not on the call."""
    if "secret_masker_fn" in inspect.signature(OracleService).parameters:
        stores["secret_masker_fn"] = lambda: secret_masker_of(ship)
    return OracleService(**stores)


def _ship(masker: SecretMasker | None, *rows: dict[str, Any], **stores: Any) -> Any:
    """What the callers of the Oracle reach through: a runtime double with a real Oracle over ``rows`` and ``stores``."""
    shelf = _Shelf(*rows)
    ship = SimpleNamespace(secret_masker=masker, episodic_memory=None, _semantic_layer=shelf)
    ship.oracle = ship._oracle_service = _oracle(ship, semantic_layer=shelf, **stores)
    return ship


async def _kept_references(oracle: OracleService) -> list[Any]:
    await oracle.query_refs("key")
    return list(oracle._ref_cache.values())


_WAYS_OUT: dict[str, Any] = {
    "query": lambda ship, patch: ship.oracle.query("key"),
    "query_formatted": lambda ship, patch: ship.oracle.query_formatted("key"),
    "query_refs": lambda ship, patch: ship.oracle.query_refs("key"),
    "kept_references": lambda ship, patch: _kept_references(ship.oracle),
    "route": lambda ship, patch: oracle_query(q="key", agent_id="", k=3, tiers="", runtime=ship),
    "dm_lookup": lambda ship, patch: LookupDispatcher(
        runtime=ship, config=DmTargetedLookupConfig(),
    )._dispatch("oracle", "key", "agent-a"),
    "search": lambda ship, patch: _search_rows(patch, ship, "key"),
}


@pytest.mark.parametrize("way", list(_WAYS_OUT))
async def test_no_way_out_shows_a_stored_value(way: str, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """The value stands in the text and in the metadata; some ways out show both."""
    ship = _ship(_masker(tmp_path), _row(STORED, {"note": TOKEN}))

    shown = repr(await _WAYS_OUT[way](ship, monkeypatch))

    assert SHOWN in shown
    assert TOKEN not in shown


async def test_an_agents_own_memory_is_masked(tmp_path: Path) -> None:
    async with _memory_of_owner(tmp_path) as memory:
        await memory.store(Episode(user_input=STORED, agent_ids=[OWNER]))
        oracle = _ship(_masker(tmp_path), episodic_memory=memory).oracle
        plain = await oracle.query(EPISODE_TEXT, agent_id=OWNER, tiers=["episodic"])
        secret = await oracle.query(STORED, agent_id=OWNER, tiers=["episodic"])

    [memory_of_the_owner] = [result for result in plain if result.content == EPISODE_TEXT]
    assert memory_of_the_owner.metadata["agent_ids"] == [OWNER]
    assert SHOWN in [result.content for result in secret]
    assert TOKEN not in repr(secret)


async def test_metadata_is_masked_and_the_store_keeps_its_own(tmp_path: Path) -> None:
    ship = _ship(_masker(tmp_path), _row("A pump.", {"owner": {"keys": [TOKEN]}, "strategy": f"use {TOKEN}"}))

    [result] = await ship.oracle.query("pump")

    assert result.content == "A pump."
    assert result.metadata["owner"] == {"keys": [PLACEHOLDER]} and result.metadata["strategy"] == f"use {PLACEHOLDER}"
    assert ship._semantic_layer.rows[0]["metadata"]["owner"] == {"keys": [TOKEN]}


async def test_a_graph_fact_is_masked(tmp_path: Path) -> None:
    ship = _ship(_masker(tmp_path), knowledge_graph=_Graph())

    results = await ship.oracle.query("vault", tiers=["graph"])

    assert len(results) == 1, "premise: the fact is found"
    assert f"capability:{PLACEHOLDER}" in results[0].content
    assert TOKEN not in repr(results)


async def test_a_value_split_by_the_records_cut_is_masked(tmp_path: Path) -> None:
    """The records search keeps the first 200 characters: 16 of the value's 20."""
    store = await _store(tmp_path)
    await store.write_notebook("Ezri", "probe", "reactor " * 23 + TOKEN + " opens the pump.", classification="ship")
    [hit] = await store.search("reactor", scope="ship", reader_id="")
    assert hit["snippet"].endswith(" " + TOKEN[:16]), "premise: the store cuts inside the value"

    [result] = await _ship(_masker(tmp_path), records_store=store).oracle.query("reactor", tiers=["records"])

    assert result.content == "reactor " * 23 + PLACEHOLDER


async def test_a_value_split_by_the_cut_of_an_agents_source_is_masked(tmp_path: Path) -> None:
    """The index keeps the first 200 characters of a designed agent's source: 14 of the value's 20."""
    row = await _agent_row(tmp_path, "look", "x = 1 " * 31 + TOKEN + "\n")
    assert row["document"].endswith(" " + TOKEN[:14]), "premise: the index cuts inside the value"

    [result] = await _ship(_masker(tmp_path), row).oracle.query("scout")

    assert result.content == row["document"][:-14] + PLACEHOLDER


@pytest.mark.parametrize("tier", ["records", "semantic"])
async def test_a_text_narrower_than_the_cut_is_unchanged(tier: str, tmp_path: Path) -> None:
    """It was not cut, so it may end like the beginning of a value. The agent's row is long and its source short."""
    store = await _store(tmp_path)
    body = ("pump " * 40)[:190] + TOKEN[:9]
    _record(store, "narrow", body)
    row = await _agent_row(tmp_path, "look " * 60, "x = 1  # " + TOKEN[:9])

    [result] = await _ship(_masker(tmp_path), row, records_store=store).oracle.query("pump", tiers=[tier])

    assert result.content == {"records": body, "semantic": row["document"]}[tier]


async def test_a_complete_record_of_the_cuts_width_loses_such_an_end(tmp_path: Path) -> None:
    """The one exception: nothing tells a complete text of 200 characters from a cut one, so its end is masked."""
    store = await _store(tmp_path)
    start = ("pump " * 40)[:191]
    _record(store, "full", start + TOKEN[:9])
    [hit] = await store.search("pump", scope="ship", reader_id="")
    assert len(hit["snippet"]) == hit["content_chars"] == 200, "premise: the record is complete"

    [result] = await _ship(_masker(tmp_path), records_store=store).oracle.query("pump", tiers=["records"])

    assert result.content == start + PLACEHOLDER


@pytest.mark.parametrize(
    ("text", "values", "expected"),
    [
        pytest.param("a key tok-Q7f2", {"db": TOKEN}, f"a key {PLACEHOLDER}", id="eight_characters"),
        pytest.param("a key tok-Q7f", {"db": TOKEN}, "a key tok-Q7f", id="seven_stay"),
        pytest.param(f"{TOKEN} tok-Q7f2L", {"db": TOKEN}, f"{PLACEHOLDER} {PLACEHOLDER}", id="whole_and_cut"),
        pytest.param(
            "a key tok-Q7f2Lx", {"db": TOKEN, "pin": "tok-Q7f2"}, f"a key {PLACEHOLDER}", id="over_a_shorter_value",
        ),
        pytest.param(
            "a tok-tok-tok-Q7", {"db": "tok-tok-Q7f2Lx9P"}, f"a tok-{PLACEHOLDER}", id="a_value_that_repeats_itself",
        ),
    ],
)
def test_the_beginning_of_a_value_at_a_cut(
    text: str, values: dict[str, str], expected: str, tmp_path: Path,
) -> None:
    outcome = _masker(tmp_path, values).mask_text(text, cut=True)

    assert (outcome.text, outcome.failed) == (expected, False)


def test_the_work_at_a_cut_does_not_grow_with_its_square(tmp_path: Path) -> None:
    """A long value that repeats itself, and a text that differs only at its last character. Two forms of the value
    begin like the text, so two pieces of it are taken; one piece for each repetition would be 400 of them."""
    text = _CopiedText("tok-Q7f2" * 400 + "?")

    outcome = _masker(tmp_path, {"db": "tok-Q7f2" * 400 + "!"}).mask_text(text, cut=True)

    assert outcome.text is text and outcome.failed is False
    assert 0 < text.copied <= 4 * len(text)


async def test_results_without_a_stored_value_are_unchanged(tmp_path: Path) -> None:
    """A text that no store cut may end like the beginning of a value; YAML may give metadata a date for a key. The
    measure is an Oracle built without a masker getter, which shows what it found."""
    row = _row("Our keys start with tok-Q7f2", {datetime.date(2026, 12, 1): "a dated note", "tags": ["pump"]})
    without, with_masker = OracleService(semantic_layer=_Shelf(row)), _ship(_masker(tmp_path), row).oracle

    shown = repr(await with_masker.query("key"))

    assert "Our keys start with tok-Q7f2" in shown
    assert shown == repr(await without.query("key"))
    assert "mask" not in shown, "a new field of the result would reach the direct-message lookup"
    assert await with_masker.query_formatted("key") == await without.query_formatted("key")


async def test_a_value_that_only_two_texts_together_would_spell_changes_nothing(tmp_path: Path) -> None:
    """All texts of a result are read at once, and a held value may contain a NUL (AD-1337's own test of a join). The
    notes stand so that the two halves meet in either order of reading. The equal notes must be two objects: the Oracle
    reads each object once, so one object in both places would leave only one order, and not the one that is held."""
    notes = ["value-123", "nul", "".join(["value-", "123"])]
    assert notes[0] == notes[2] and notes[0] is not notes[2], "premise: two equal notes, each its own object"
    ship = _ship(_masker(tmp_path, {"db": "nul\x00value-123"}), _row("A pump.", {"notes": notes}))

    [result] = await ship.oracle.query("pump")

    assert result.content == "A pump." and result.metadata["notes"] == notes


def test_no_held_value_can_hold_half_a_surrogate_pair(tmp_path: Path) -> None:
    """The Oracle puts one between the texts that it reads at once. If the masker ever took such a value, a value could
    be found across two texts."""
    outcome = _masker(tmp_path, {"db": "key-\ud800-Q7f2Lx9P"}).mask_text("A pump.")

    assert (outcome.text, outcome.failed) == (MASKING_FAILED_TEXT, True)


async def test_a_value_that_is_a_metadata_name_withholds_that_result_only(tmp_path: Path) -> None:
    ship = _ship(_masker(tmp_path), _row("A pump.", {TOKEN: "used as a name"}), _row("A second pump."))

    results = await ship.oracle.query("pump")

    assert [result.content for result in results] == [MASKING_FAILED_TEXT, "A second pump."]
    assert results[0].metadata == {} and results[0].masked_names == frozenset({"db"})
    assert TOKEN not in repr(results)


@pytest.mark.parametrize(
    ("value", "frontmatter"),
    [
        pytest.param("abc'\"defg", '"abc\'\\"defg": a name', id="a_name_with_quotes"),
        pytest.param("8412096573", "odd: 8412096573", id="a_number"),
        pytest.param(TOKEN, "odd: !!binary " + base64.b64encode(TOKEN.encode()).decode(), id="bytes"),
        pytest.param(TOKEN, f"odd: !!set {{{TOKEN}: null}}", id="a_set"),
    ],
)
async def test_a_value_that_yaml_puts_where_nothing_is_written_withholds_that_record_only(
    value: str, frontmatter: str, tmp_path: Path,
) -> None:
    store = await _store(tmp_path)
    _record(store, "secret", "A pump.", frontmatter)
    _record(store, "plain", "A second pump.")
    oracle = _ship(_masker(tmp_path, {"db": value}), records_store=store).oracle

    results = await oracle.query("pump", tiers=["records"])

    assert sorted(result.content for result in results) == ["A second pump.", MASKING_FAILED_TEXT]
    [withheld] = [result for result in results if result.content == MASKING_FAILED_TEXT]
    assert withheld.metadata == {} and withheld.masked_names == frozenset({"db"})


@pytest.mark.parametrize(
    "frontmatter",
    [
        pytest.param("odd: 0x" + "f" * 4000, id="a_number_that_python_does_not_write"),
        pytest.param("odd: &odd [*odd]", id="a_cycle"),
    ],
)
async def test_odd_yaml_without_a_stored_value_is_shown(frontmatter: str, tmp_path: Path) -> None:
    store = await _store(tmp_path)
    _record(store, "odd", "A pump.", frontmatter)

    [result] = await _ship(_masker(tmp_path), records_store=store).oracle.query("pump", tiers=["records"])

    assert result.content == "A pump." and "odd" in result.metadata["frontmatter"]


async def test_what_yaml_repeats_by_alias_is_read_once(tmp_path: Path) -> None:
    """One note of 500 characters, named 200 times in a list and 4,096 times by a graph that doubles at each level."""
    levels = [f"level{n}: &level{n} [*level{n - 1}, *level{n - 1}]" for n in range(1, 13)]
    note = 'note: &note "' + "x" * 500 + '"'
    store = await _store(tmp_path)
    _record(store, "odd", "A pump.", "\n".join(
        [note, "notes: [" + ", ".join(["*note"] * 200) + "]", "level0: &level0 [*note]", *levels],
    ))
    masker = _masker(tmp_path, kind=_ReadingMasker)

    [result] = await _ship(masker, records_store=store).oracle.query("pump", tiers=["records"])

    assert result.content == "A pump."
    assert 500 < masker.read < 2_000


async def test_a_metadata_value_of_an_unknown_type_withholds_that_result_only(tmp_path: Path) -> None:
    """No store gives one. Its text is not known, so it cannot be said to hold no value."""
    ship = _ship(_masker(tmp_path), _row("A pump.", {"odd": object()}), _row("A second pump."))

    results = await ship.oracle.query("pump")

    assert [result.content for result in results] == [MASKING_FAILED_TEXT, "A second pump."]


@pytest.mark.parametrize(
    "row",
    [
        pytest.param(_row(f"start pre{TOKEN} end"), id="in_the_text"),
        pytest.param(_row("A pump.", {"note": f"pre{TOKEN}"}), id="in_the_metadata"),
    ],
)
async def test_a_result_that_does_not_settle_is_withheld(row: dict[str, Any], tmp_path: Path) -> None:
    """Masking builds a second stored value out of the first one's placeholder (BF-1139's condition)."""
    masker = _masker(tmp_path, {"db": TOKEN, "pin": f"pre{PLACEHOLDER}"})
    assert masker.mask_text(f"pre{TOKEN}").text == f"pre{PLACEHOLDER}", "premise: one pass leaves the second value"

    results = await _ship(masker, row, _row("A second pump.")).oracle.query("pump")

    assert [result.content for result in results] == [MASKING_FAILED_TEXT, "A second pump."]
    assert results[0].masked_names == frozenset({"db"})


async def test_a_failed_pass_withholds_every_result(tmp_path: Path) -> None:
    def unreadable() -> tuple[tuple[str, str], ...]:
        raise RuntimeError("the values cannot be read")

    ship = _ship(_masker(tmp_path, config_values=unreadable), _row(STORED, {"note": TOKEN}), _row("A second pump."))

    results = await ship.oracle.query("key")
    answer = await OracleQueryTool(oracle=ship.oracle).invoke({"query": "key"})

    assert [(result.source_tier, result.content, result.metadata) for result in results] == [
        ("semantic", MASKING_FAILED_TEXT, {}),
    ] * 2
    assert answer.masking_failed is True and MASKING_FAILED_TEXT in answer.output
    assert "The key is" not in repr(answer) and "second pump" not in repr(answer)


@pytest.mark.parametrize(
    "failing",
    [
        pytest.param(2, id="masking_the_text"),
        pytest.param(3, id="masking_the_metadata"),
        pytest.param(4, id="reading_what_is_left"),
        pytest.param(5, id="reading_the_next_result"),
    ],
)
async def test_a_pass_that_fails_late_withholds_every_result(failing: int, tmp_path: Path) -> None:
    """The stored values are read five times for these two results. Whichever reading fails, nothing is shown."""
    reads: list[int] = []

    def known() -> tuple[tuple[str, str], ...]:
        reads.append(len(reads) + 1)
        if reads[-1] == failing:
            raise RuntimeError("the values cannot be read")
        return ()

    ship = _ship(_masker(tmp_path, config_values=known), _row(STORED), _row("A second pump."))

    results = await ship.oracle.query("key")

    assert [result.content for result in results] == [MASKING_FAILED_TEXT] * 2


async def test_without_a_worker_thread_every_result_is_withheld(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture,
) -> None:
    async def refused(*_asked: Any) -> None:
        raise RuntimeError(f"no thread for {TOKEN}")

    ship = _ship(_masker(tmp_path), _row(STORED), _row("A second pump."))
    monkeypatch.setattr(asyncio, "to_thread", refused)
    with caplog.at_level(logging.WARNING):
        results = await ship.oracle.query("key")

    assert [result.content for result in results] == [MASKING_FAILED_TEXT] * 2
    assert "the masking pass failed (RuntimeError)" in caplog.text and TOKEN not in caplog.text


async def test_a_cancelled_query_is_cancelled(tmp_path: Path) -> None:
    """The pass itself cancels the query while it runs in its thread, so nothing has to be waited for."""
    loop, query, over = asyncio.get_running_loop(), asyncio.current_task(), threading.Event()
    assert query is not None

    def known() -> tuple[tuple[str, str], ...]:
        if not over.is_set():
            loop.call_soon_threadsafe(query.cancel)
            over.wait(5)
        return ()

    ship = _ship(_masker(tmp_path, config_values=known), _row("A pump."))
    try:
        with pytest.raises(asyncio.CancelledError):
            await ship.oracle.query("key")
    finally:
        over.set()


async def test_the_masker_is_looked_up_at_each_query(tmp_path: Path) -> None:
    """The runtime builds its masker after the Oracle. Until then every result is withheld; after that it is masked."""
    ship = _ship(None, _row(STORED))

    [before] = await ship.oracle.query("key")
    ship.secret_masker = _masker(tmp_path)
    [after] = await ship.oracle.query("key")

    assert (before.content, after.content) == (MASKING_FAILED_TEXT, SHOWN)


async def test_while_there_is_no_masker_every_result_is_withheld(caplog: pytest.LogCaptureFixture) -> None:
    """The getter was given and answers None each time: which values to mask is not known, so no text is shown."""
    ship = _ship(None, _row(STORED), _row("A second pump."))
    with caplog.at_level(logging.WARNING):
        answers = [await ship.oracle.query("key") for _ in range(2)]

    assert [[result.content for result in results] for results in answers] == [[MASKING_FAILED_TEXT] * 2] * 2
    assert "the masking pass failed (LookupError)" in caplog.text and TOKEN not in caplog.text


async def test_the_pass_runs_in_a_worker_thread_and_logs_labels_only(
    tmp_path: Path, caplog: pytest.LogCaptureFixture,
) -> None:
    threads: list[int] = []

    def known() -> tuple[tuple[str, str], ...]:
        threads.append(threading.get_ident())
        return ()

    ship = _ship(_masker(tmp_path, config_values=known), _row(STORED))
    with caplog.at_level(logging.WARNING):
        await ship.oracle.query("key")

    assert threads and threading.get_ident() not in threads
    assert "route=oracle masked names=['db']; 0 of 1 results withheld" in caplog.text
    assert TOKEN not in caplog.text


async def test_the_tool_call_still_names_what_was_masked(tmp_path: Path) -> None:
    """The executor's event is stored. It named the label when the executor masked the text itself."""
    masker = _masker(tmp_path)
    ship = _ship(masker, _row(STORED))
    executor = ToolExecutor(registry=_registered_oracle_tool(ship.oracle), secret_masker=masker)
    events: list[dict[str, Any]] = []
    assert wire_secret_masked_event(executor, emit_fn=lambda _event, payload: events.append(payload)) is True

    answer = await executor.invoke(
        "crewman-1", "oracle_query", {"query": "key"}, agent_department="science", agent_rank="ensign",
    )

    assert answer.error is None and SHOWN in answer.output and TOKEN not in repr(answer)
    assert [(event["names"], event["failed"]) for event in events] == [(["db"], False)]


async def test_a_started_runtime_masks_its_oracles_results(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """A real boot: the Oracle that startup built asks the runtime for the masker that startup builds later. A query
    that comes before that, in the middle of startup, shows no stored text."""
    runtime = ProbOSRuntime(config=SystemConfig(), data_dir=tmp_path / "data", llm_client=MockLLMClient())
    runtime.secret_registry.register("probe", TOKEN)
    last_phase, early = finalize_module.finalize_startup, []

    async def asked_first(**given: Any) -> Any:
        layer = runtime.oracle._semantic_layer
        runtime.oracle.attach_semantic_layer(_Shelf(_row(STORED)))
        early.extend(await asyncio.gather(runtime.oracle.query("key", tiers=["semantic"]), return_exceptions=True))
        runtime.oracle.attach_semantic_layer(layer)
        return await last_phase(**given)

    monkeypatch.setattr(finalize_module, "finalize_startup", asked_first)
    await runtime.start()
    try:
        runtime.oracle.attach_semantic_layer(_Shelf(_row(STORED)))
        contents = [result.content for result in await runtime.oracle.query("key", tiers=["semantic"])]
    finally:
        await runtime.stop()

    assert {result.content for result in early[0]} == {MASKING_FAILED_TEXT}
    assert "The key is <secret:probe>, keep it." in contents
