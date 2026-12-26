"""#1982, item A3: a stored row that holds a lone surrogate is answered by the governed EventLog read, as ``?``.

JSON can carry half of a surrogate pair; Python decodes it to a character that UTF-8 cannot encode. The log stores it
as an escape in ``data``, and before this item every governed read that covered such a row failed.

Real services: ``EventLog`` on a temporary database, ``OracleService``, ``ToolRegistry``, the MCP client over a mock
wire, the runtime's emit method and the durable router.
"""

from __future__ import annotations

import asyncio
import json
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any

import aiosqlite
import httpx
import pytest

from probos.cognitive import retraction_rule
from probos.cognitive.retraction_rule import (
    MAX_LOGGED_ID_CHARS,
    SETTLEMENT_CATEGORY,
    SETTLEMENT_EVENT,
    Judgement,
    Reason,
    RetractionRule,
    SourceKind,
    SourceVerdict,
)
from probos.integrations.mcp_bridge import MCPClient, MCPProtocolError, MCPSession
from probos.security.pii_redaction import PIIRedactor
from probos.substrate.durable_events import DurableEventRouter
from probos.substrate.event_log import EventLog, bounded_json_payload
from tests.test_ad1129_eventlog_query_tool import _START, _params, _seed_records
from tests.test_ad1195_durable_event_seam import _EmitHost
from tests.test_ad1400_sa_the_oracle_reads_the_eventlog import (
    _STOPPING,
    _attached,
    _caller,
    _log,
    _Oracle,
    _registered,
    _request,
)

_LONE: str = json.loads(r'"\ud800"')
_ESCAPE = r"\ud"
#: Two halves decoded apart: two characters here, two escapes in the stored row, one character when that row is read.
_HALVES: str = json.loads(r'"\ud83d"') + json.loads(r'"\udd00"')
_JOINED = "\U0001f500"
_ROCKET = "\U0001f680"


def _recent(category: str, event: str) -> dict[str, object]:
    """A request for rows written now, by the real clock."""
    now = datetime.now(timezone.utc)
    return _params(
        category=category, event=event, start_time=now - timedelta(hours=1), end_time=now + timedelta(hours=1),
    )


async def _stored(log: EventLog) -> list[str | None]:
    """The ``data`` text of each row, in order, exactly as the database holds it."""
    async with aiosqlite.connect(log.db_path) as db:
        return [data for (data,) in await db.execute_fetchall("SELECT data FROM events ORDER BY id")]


def _router(log: EventLog) -> DurableEventRouter:
    router = DurableEventRouter(log)
    router.bind_loop(asyncio.get_running_loop())
    return router


async def _crew_query(log: Any, request: dict[str, object]) -> list[dict[str, Any]]:
    """The rows an Engineering lieutenant's ``event_log_query`` call gets, through the registry and the Oracle."""
    result = await _registered(log, _Oracle()).check_and_invoke(
        "forge-1", "event_log_query", request, agent_department="engineering", agent_rank="lieutenant",
    )
    assert result.error is None
    return result.output["rows"]


# T1
async def test_an_mcp_error_text_reaches_the_crew_query(tmp_path: Path) -> None:
    """Wire, client, emit, router, durable row, tool, Oracle, log: the failure as an outside server could cause it."""
    body = rb'{"jsonrpc": "2.0", "id": "1", "error": {"code": -32000, "message": "tool \ud800 died"}}'

    def _answer(request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, content=body, headers={"content-type": "application/json"})

    async with _log(tmp_path) as log, httpx.AsyncClient(transport=httpx.MockTransport(_answer)) as wire:
        router = _router(log)
        client = MCPClient(
            session=MCPSession(server_url="https://mcp.example/mcp"), emit_event=_EmitHost(router)._emit_event,
        )
        client._http = wire
        with pytest.raises(MCPProtocolError):
            await client.call_tool("lookup", {})
        assert (await router.drain()).written == 1

        [row] = await _crew_query(log, _recent("event_type", "mcp_bridge_failed"))
        assert row["data"]["payload"]["reason"] == "rpc_error"
        assert row["data"]["payload"]["detail"] == "-32000:tool ? died"
        durable = (await _stored(log))[1]
        assert durable is not None and "tool ? died" in durable and _ESCAPE not in durable
        assert await log.verify_chain() == (True, None)


# T2
async def test_a_durable_payload_key_reaches_the_crew_query(tmp_path: Path) -> None:
    async with _log(tmp_path) as log:
        router = _router(log)
        router.offer({"type": "mcp_bridge_failed", "timestamp": 1.0, "data": {f"tool {_LONE}": "x"}})
        assert (await router.drain()).written == 1
        [row] = await _crew_query(log, _recent("event_type", "mcp_bridge_failed"))
        assert row["data"] == {"emitted_at": 1.0, "payload": {"tool ?": "x"}}
        assert await log.verify_chain() == (True, None)


# T3
@pytest.mark.parametrize(
    ("stored", "shown"),
    [
        (r'{"detail": "a\ud800b"}', {"detail": "a?b"}),
        (r'{"detail": "a\udfff"}', {"detail": "a?"}),
        (r'{"detail": "\udd00\ud83d"}', {"detail": "??"}),
        (r'{"k\ud800": 1}', {"k?": 1}),
        (r'{"outer": {"k\ud800": 1}}', {"outer": {"k?": 1}}),
        (r'{"items": ["x", "\ud800"]}', {"items": ["x", "?"]}),
    ],
    ids=["high_half", "low_half", "wrong_order", "key", "nested_key", "list_item"],
)
async def test_a_row_stored_before_the_repair_is_answered_and_not_rewritten(
    tmp_path: Path, stored: str, shown: dict[str, Any],
) -> None:
    """``EventLog.log`` does not use the helper, so it stores what an older durable write stored: the escape."""
    async with _log(tmp_path) as log:
        await _seed_records(log, [
            {**_STOPPING, "timestamp": _START + timedelta(hours=2), "data": json.loads(stored)},
            {**_STOPPING, "timestamp": _START + timedelta(hours=3)},
        ])
        assert await _stored(log) == [None, stored, None]
        result = await _attached(log).read_event_log(_request(order="oldest_first"), caller=_caller())
        assert result.status == "answered", result.reason
        assert [row["data"] for row in result.output["rows"]] == [None, shown, None]
        assert (result.output["matched_count"], result.output["truncated"]) == (3, False)
        assert (await _stored(log))[:3] == [None, stored, None]
        assert await log.verify_chain() == (True, None)


# T4
async def test_the_aggregate_counts_such_rows(tmp_path: Path) -> None:
    evidence = {"evidence": {"intents": ["introspect", f"team{_LONE}"], "avg_weight": 0.995}}
    async with _log(tmp_path) as log:
        await _seed_records(log, [
            {
                "timestamp": _START + timedelta(hours=hour), "category": "emergent", "event": "cooperation_cluster",
                "data": evidence,
            }
            for hour in (1, 2)
        ])
        result = await _attached(log).read_event_log(
            _params(category="emergent", event="cooperation_cluster", aggregate="cooperation_signature"),
            caller=_caller(),
        )
    assert result.status == "answered", result.reason
    assert result.output["aggregate"]["groups"] == [
        {"intents": ["introspect", "team?"], "avg_weight": 0.995, "count": 2},
    ]


# T5
async def test_two_keys_that_become_equal_are_one_and_the_answer_says_it_was_cut(tmp_path: Path) -> None:
    """The read itself meets the two keys here. For a durable row that was cut before it was stored, see T11."""
    data = json.loads(r'{"k\ud800": 1, "k\udfff": 2}')
    async with _log(tmp_path) as log:
        await _seed_records(log, [{**_STOPPING, "event": "two_keys", "data": data}])
        result = await _attached(log).read_event_log(_request(event="two_keys"), caller=_caller())
    assert result.status == "answered", result.reason
    assert [row["data"] for row in result.output["rows"]] == [{"k?": 1}]
    assert result.output["truncated"] is True


# T6
def test_the_redactor_never_receives_a_lone_surrogate(monkeypatch: pytest.MonkeyPatch) -> None:
    received: list[str] = []
    redact = PIIRedactor.redact_all

    def _recording(text: str) -> str:
        received.append(text)
        return redact(text)

    monkeypatch.setattr(PIIRedactor, "redact_all", staticmethod(_recording))
    shown, cut = bounded_json_payload({f"note {_LONE}": f"mail ada@example.org {_LONE} token=ab{_LONE}cd"})
    assert received == ["note ?", "mail ada@example.org ? token=ab?cd"]
    assert (shown, cut) == ({"note ?": "mail ***@***.*** ? token=[REDACTED]"}, False)


# T7
async def test_a_settlement_row_is_measured_as_it_is_shown(tmp_path: Path) -> None:
    """The retraction rule measures its row through the same helper and stores the sources as given."""
    verdicts = tuple(
        SourceVerdict(f"record:{number:02d}" + _LONE * 300, SourceKind.RECORD, Reason.NOT_FOUND) for number in range(16)
    )
    async with _log(tmp_path) as log:
        rule = RetractionRule(
            mode="enforce", captain_counts=False, episodic_memory=None, records_store=None, reader=None, event_log=log,
        )
        assert await rule.record(
            agent_id="bones-1", conflict_id="a" * 64, kept="other", outcome="refused", judgement=Judgement(verdicts),
        )
        result = await _attached(log).read_event_log(_recent(SETTLEMENT_CATEGORY, SETTLEMENT_EVENT), caller=_caller())
    assert result.status == "answered", result.reason
    [row] = result.output["rows"]
    assert [source[0] for source in row["data"]["sources"]] == [
        (f"record:{number:02d}" + "?" * 300)[:MAX_LOGGED_ID_CHARS] for number in range(16)
    ]
    assert result.output["truncated"] is False


# T8
async def test_text_that_utf8_can_hold_is_untouched(tmp_path: Path) -> None:
    """The control: letters of other scripts, a whole pair (one character), a NUL, and a key that is not ASCII."""
    stored = r'{"detail": "syst\u00e8me \u505c\u6b62 \ud83d\udd00 \u0000 end", "\u00e9": 1}'
    data = json.loads(stored)
    async with _log(tmp_path) as log:
        await _seed_records(log, [{**_STOPPING, "event": "whole_text", "data": data}])
        assert (await _stored(log))[1] == stored
        result = await _attached(log).read_event_log(_request(event="whole_text"), caller=_caller())
    assert result.status == "answered", result.reason
    assert [row["data"] for row in result.output["rows"]] == [data]
    assert result.output["truncated"] is False
    assert bounded_json_payload(data) == (data, False)


# T9
async def test_no_text_column_can_store_one(tmp_path: Path) -> None:
    """Why ``data`` is the only place to look: SQLite refuses such text in a column, and the chain is left whole."""
    columns = ("category", "event", "agent_id", "agent_type", "pool", "detail", "correlation_id")
    async with _log(tmp_path) as log:
        for name in columns:
            with pytest.raises(UnicodeEncodeError):
                await log.log(**{"category": "system", "event": "stopping", name: _LONE})
        assert await _stored(log) == [None]
        assert type(await log.log("system", "stopping")) is int
        assert await log.verify_chain() == (True, None)


# T10
@pytest.mark.parametrize(
    ("tail", "shown_tail", "kept"),
    [
        (":" + _ROCKET * 29 + _HALVES * 28, ":" + _ROCKET * 29 + _JOINED * 28, 13),
        (_HALVES * 60, _JOINED * 43 + "?", 16),
    ],
    ids=["pairs", "pair_cut"],
)
async def test_a_settlement_row_whose_halves_join_is_measured_as_the_read_hands_it_on(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, tail: str, shown_tail: str, kept: int,
) -> None:
    """The rule measures before the log stores: it has to count the joined character's four bytes, not two marks."""
    measured: list[int] = []
    measure = retraction_rule._row_bytes

    def _recording(agent_id: str, detail: str, data: Any) -> int:
        measured.append(measure(agent_id, detail, data))
        return measured[-1]

    monkeypatch.setattr(retraction_rule, "_row_bytes", _recording)
    verdicts = tuple(
        SourceVerdict(f"record:{number:02d}" + tail, SourceKind.RECORD, Reason.NOT_FOUND) for number in range(16)
    )
    async with _log(tmp_path) as log:
        rule = RetractionRule(
            mode="enforce", captain_counts=False, episodic_memory=None, records_store=None, reader=None, event_log=log,
        )
        assert await rule.record(
            agent_id="bones-1", conflict_id="a" * 64, kept="other", outcome="refused", judgement=Judgement(verdicts),
        )
        result = await _attached(log).read_event_log(_recent(SETTLEMENT_CATEGORY, SETTLEMENT_EVENT), caller=_caller())
        assert await log.verify_chain() == (True, None)
    assert result.status == "answered", result.reason
    assert result.output["truncated"] is False
    [row] = result.output["rows"]
    assert [source[0] for source in row["data"]["sources"]] == [
        f"record:{number:02d}" + shown_tail for number in range(kept)
    ] + [""] * (16 - kept)
    handed_on = {name: row[name] for name in ("agent_id", "category", "data", "detail", "event")}
    text = json.dumps(handed_on, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
    assert measured[-1] == len(text.encode("utf-8"))


# T11
async def test_known_limit_a5_a_cut_made_before_the_durable_write_is_not_reported(tmp_path: Path) -> None:
    """A recorded limit, not a promise (#1982, item A5): the router drops the cut flag, so the answer cannot give it.

    Whoever does item A5 changes the last line.
    """
    payload = json.loads(r'{"k\ud800": 1, "k\udfff": 2}')
    assert bounded_json_payload(payload) == ({"k?": 1}, True)
    async with _log(tmp_path) as log:
        router = _router(log)
        router.offer({"type": "mcp_bridge_failed", "timestamp": 1.0, "data": payload})
        assert (await router.drain()).written == 1
        result = await _attached(log).read_event_log(_recent("event_type", "mcp_bridge_failed"), caller=_caller())
    assert result.status == "answered", result.reason
    assert [row["data"] for row in result.output["rows"]] == [{"emitted_at": 1.0, "payload": {"k?": 1}}]
    assert result.output["truncated"] is False
