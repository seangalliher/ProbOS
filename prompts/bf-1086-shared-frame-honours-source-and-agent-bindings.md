# BF-1086: a group round's shared frame (BF-617) honours the source binding (AD-746) and the uploader binding (AD-742c)

**Drafted by:** `claude-architect` (Claude Code, Opus 5.5), 2026-12-16

**Status:** ready to build. **Issue:** #2171. **Base:** origin/main `6e55ff9fc2166ce22636b9b40603189726cec268` (the merge of PR #2172, BF-1085).
**Decision:** option A of #2171 (the Architect's decision, 2026-12-16, inside the delegated envelope: it strengthens a privacy control; a default-bound or unbound participant keeps the shared frame unless the frame records an uploader binding that leaves it out, `shared_observation_admits`, Section 2b). Option B (a room shares its one camera by design) weakens a control and is not this contract.
**Dependencies:** none. Touches `perception/working_memory.py`, `perception/consumer.py`, `perception/wm_store.py`, `routers/thread_fanout.py` and three test files (one new).
**Estimated tests:** 10 new test functions (one parametrized over 11 rows), about 480 changed lines in 9 files (about 150 production, 310 test, 20 trackers).
**Severity:** P2 (a privacy binding is bypassed). Reach on the vessel: perception is on (`config/system.yaml:1765-1766`) and the episode binding is on (`:143`); the bypass needs a participant whose `bound_sources` is narrower than both sources (set through the profile API, `routers/perception.py`), or an ambient frame the uploader bound to other agents. The default binding (`crew_profile.py:367-369`, both sources) is not narrowed, so default-bound crew keep a camera, screen or force-described shared frame unless the frame records an uploader binding that leaves them out (Section 2b).
**License posture:** no new dependency; standard library only (`json`, `collections.abc`).

## Section list (for the Builder brief)

| # | What | Production file | Test file | Size |
|---|---|---|---|---|
| 1 | The observation carries its sources and its bound agents | `src/probos/perception/working_memory.py` | -- | about 12 lines: XS |
| 2 | One binding rule, public and pure; the consumer fills the fields | `src/probos/perception/consumer.py` | `tests/test_bf1086_shared_frame_bindings.py` (new) | about 75 lines + 200 test: M |
| 3 | The shared append asks the rule | `src/probos/routers/thread_fanout.py` | `tests/test_bf932_s1_scene_refresh_background.py` (append) | about 20 lines + 45 test: S |
| 4 | The ring store keeps the two fields across a restart (BF-620's source) | `src/probos/perception/wm_store.py` | `tests/test_ad742f_wm_persistence.py` (append) | about 55 lines + 65 test: S |
| 5 | Trackers | `PROGRESS.md`, `DECISIONS.md` | -- | about 15 lines |

**One Builder delegation** (about 480 lines, 9 files). Stop and report if it must be split: delegation 1 = Sections 1 to 3 with their tests; delegation 2 = Section 4 with its tests, plus Section 5. Sections 1 to 3 are safe to merge without 4 (rows hydrated after a restart then read "not recorded", Section 4's Problem), but not the reverse.

**Red-on-base gate (first step, before any production edit).** Write N4, N6 and S1 (below) and run them on the unmodified tree. N4 and N6 import nothing new; S1 reads two new fields only after its red assertions, so write S1's field premise last and expect it to error on the base. Record the failing output in the build report. If N4 or S1 passes on the base, stop: #2171's premise does not hold on this tree.

---

## Problem

- `VisionConsumer._process` builds the observation (`src/probos/perception/consumer.py:733-740`) and stores it as the room's shared frame (`:744`, `self._last_observation = obs`) **before** AD-742c's uploader filter (`:745-758`) and AD-746's source filter (`:766-768`, `_filter_by_bound_sources`, defined `:1267-1320`). Only the observer fan-out (`:769-771`) and the anchor (`:781`) see the filtered set.
- A group round renders each participant's scene with `_render_agent_scene_block` (`src/probos/routers/thread_fanout.py:451`; its one production call is `:764`). BF-617 / BF-620 / BF-624 append `latest_shared_observation()` (`consumer.py:280-314`) to the participant's ring when it is fresher than the ring's own latest (`thread_fanout.py:506-515`), with no binding check. BF-1085 then binds the ring's latest, read right after that render, into the group episode (`:768`, `dispatch_frames`; read back at `:1147`).
- `VisionObservation` (`src/probos/perception/working_memory.py:36-44`) has no capture source and no bound agents, so nothing downstream of `_process` can apply either binding.
- BF-620's fallback (`consumer.py:298-314`) borrows from observer rings, which are hydrated from `perception_wm.db` after a restart (`wm_store.py:72-104`); the store's schema (`:25-38`) has neither field either.

Result (#2171's probe on the BF-1085 candidate, the same path on this base): a participant bound to `["screen"]`, excluded by the observer fan-out for a forced describe, still gets the frame in its ring, its prompt, its group episode's `visual_attachment_ref` and its recall text.

## Solution (the smallest design)

The observation records what the observer fan-out decided from: its sources and its uploader binding. One public, pure rule answers "may this agent receive this observation"; the observer fan-out and the shared append both call it, so the two paths cannot drift. The router asks it before BF-617's append. The ring store persists the two fields so BF-620's after-restart fallback keeps them.

### The five decisions

1. **Where the information lives: on `VisionObservation`.** Two fields appended last with default `None`: `capture_sources: tuple[str, ...] | None` and `bound_agent_ids: tuple[str, ...] | None`. `None` means "not recorded" (a test double, a row hydrated from a database written before this build). `_process` always records both: `capture_sources=tuple(sources_list)` (a forced describe records `("force_describe",)`, BF-1085's marker for an unknown source, `consumer.py:46`, `:963`); `bound_agent_ids` is the sorted tuple of the same parse the fan-out uses, or `None` when the intent carried no binding.
   *Rejected:* a side map in the consumer keyed by observation (a second store to keep in sync, and lost after a restart); recording the binding only on `_last_observation` (BF-620's fallback reads observer rings, not the slot); `()` as the "not recorded" default (for sources, `()` is a real degenerate value, `sources=[3]` -> `sources_list == []`, which the observer filter treats as "no source matches"; for agents, a non-empty list with no valid id restricts fan-out to nobody, `:751-756`. `None` keeps both distinct).
2. **Where the policy is evaluated: `probos.perception.consumer`, module level, public and pure.**
   - `parse_bound_agent_ids(raw: Any) -> frozenset[str] | None` -- AD-742c's parse, moved from `:749-752` unchanged.
   - `source_binding_admits(profile_store: Any, agent_id: str, sources: Collection[str]) -> bool` -- AD-746 plus BF-1085 for one agent, moved from the loop body of `_filter_by_bound_sources` (`:1294-1319`) unchanged; `_filter_by_bound_sources` keeps its early return and becomes a comprehension over it.
   - `shared_observation_admits(observation: VisionObservation, agent_id: str, profile_store: Any) -> bool` -- the uploader binding, then the source binding; a `None` source is treated as `("force_describe",)`.
   *Rejected:* a method on `VisionConsumer` (both test doubles of the consumer, `tests/test_bf617_shared_meeting_vision.py:41-48` and `tests/test_ad986a_987_group_memory_enrichment.py:350-361`, would need it, and the router would hold a `hasattr` guard for it like `:509`); the router calling `_filter_by_bound_sources` (a private helper across a module boundary); filtering inside `latest_shared_observation(agent_id)` (changes a signature two doubles implement).
3. **BF-617's purpose survives.** A participant that the frame's recorded uploader binding includes (or any participant, when the frame records none), and that has no profile, a non-concrete binding, or a binding that covers the frame's source (the default covers camera, screen and a forced describe), receives the shared frame when it is fresher than its ring's latest (`thread_fanout.py:517` on the staged tree), so the yeoman with an empty or stale ring sees the room's latest frame. A participant whose binding is narrower than the frame's source, or which the uploader's binding leaves out, does not; its prompt renders its own ring, or the BF-294 / AD-1055 sentinel when that is empty or stale.
4. **The compatibility rules are exactly the observer fan-out's**, because they are the same code: no profile store -> the source binding is not applied (the uploader binding still is, as in `_process`, where AD-742c runs before and independently of the store); a profile that is missing, has no `perception`, or whose `bound_sources` is not a non-empty list or tuple holding at least one string -> "see all"; a `profile_store.get` that raises -> "see all"; `bound_agent_ids` absent, empty or not a list or tuple -> no restriction; a non-empty list with no valid id -> nobody (unchanged observer behaviour, `:751-756`).
5. **BF-1085's episode binding is unchanged.** It binds each agent's ring as read right after `_render_agent_scene_block` (`thread_fanout.py:764-768`). An observation that the rule withholds from an agent is not appended to that agent's ring by the shared append or by the observer fan-out (the same rule). A frame a ring already holds is not purged, and the read binds the ring's latest observation even when the render dropped it as stale (AD-1055), as before. Pinned by `test_bf1085_the_dispatch_frame_includes_the_shared_observation_the_prompt_rendered` (`tests/test_ad986a_987_group_memory_enrichment.py:364`, the read follows the shared append) and by S1 below (a withheld frame: the episode binds the ring's own frame).

### Production-compatibility note

- *Every existing construction stays valid.* The two fields are appended after the six existing ones with defaults; a keyword or positional call of up to six arguments binds as before (Absence A1 lists the 36 call sites).
- *Doubles and mocks.* The two consumer doubles return real `VisionObservation`s (fields `None`) and their runtimes have no `profile_store` (`SimpleNamespace`, `test_bf617_shared_meeting_vision.py:61-67`; `test_ad986a_987_group_memory_enrichment.py:102-115`), so they are admitted. A `MagicMock` runtime (`test_bf624_stale_meeting_vision_refresh.py:56-68`) yields a `MagicMock` profile whose `bound_sources` is not a list -> "see all" -> admitted. A `MagicMock` *observation* would now be withheld (`agent_id in MagicMock()` is `False`); no test returns one (Absence A3).
- *Source scan.* `tests/test_ad742c_per_agent_camera.py:178-191` requires `"bound_agent_ids"`, `"fan_out_targets"` and `"anchor_agent_ids = list(fan_out_targets)"` in `consumer.py`; all three stay.

---

## Section 1 -- `src/probos/perception/working_memory.py`

SEARCH:
```python
    subject_identity: str = "unknown"  # "captain" | "unknown" | "other" — AD-733b populates
    session_id: str = ""
```
REPLACE:
```python
    subject_identity: str = "unknown"  # "captain" | "unknown" | "other" — AD-733b populates
    session_id: str = ""
    # BF-1086 (#2171): what the observer fan-out decided from, so a shared copy (BF-617) honours the same bindings.
    # ``None`` = not recorded (a double, or a row stored before BF-1086); ``shared_observation_admits`` treats a
    # ``None`` source as unknown (BF-1085's rule) and ``None`` agents as unrestricted.
    capture_sources: tuple[str, ...] | None = None  # the intent's sources; ("force_describe",) = unknown
    bound_agent_ids: tuple[str, ...] | None = None  # AD-742c uploader binding, sorted; () = nobody
```

## Section 2 -- `src/probos/perception/consumer.py`

**2a. Import** (`:26`): `from typing import Any, AsyncIterator` -> add `from collections.abc import Collection` on its own line above it.

**2b. Three module-level functions**, after `_FORCE_DESCRIBE_SOURCE = "force_describe"` (`:46`):

```python
def parse_bound_agent_ids(raw: Any) -> frozenset[str] | None:
    """AD-742c: the uploader's ``bound_agent_ids`` intent param as a set, or ``None`` for no restriction.

    A non-empty list or tuple restricts to its non-empty string members (possibly none, which restricts to nobody);
    anything else, absent or empty, is no restriction. BF-1086: one parse for the fan-out and the shared frame.
    """
    if isinstance(raw, (list, tuple)) and raw:
        return frozenset(str(aid) for aid in raw if isinstance(aid, str) and aid)
    return None


def source_binding_admits(profile_store: Any, agent_id: str, sources: Collection[str]) -> bool:
    """AD-746 Layer 2 + BF-1085 for one agent: may ``agent_id`` receive a frame captured from ``sources``.

    No profile store: yes (pre-AD-746). No profile, no ``perception``, or a ``bound_sources`` that is not a
    non-empty list or tuple holding a string: yes (the default sees every source; MagicMock-shaped fixtures stay
    green). A forced describe (``sources == {"force_describe"}``, capture source unknown): only when the binding
    covers every source in ``PERCEPTION_SOURCES``. Otherwise: when the binding meets at least one of ``sources``
    (a fused camera+screen frame reaches a camera-bound agent). BF-1086: the observer fan-out
    (``_filter_by_bound_sources``) and the shared frame (``shared_observation_admits``) both use this.
    """
    if profile_store is None:
        return True
    try:
        profile = profile_store.get(agent_id)
    except Exception:
        profile = None
    if profile is None or getattr(profile, "perception", None) is None:
        return True
    bound = getattr(profile.perception, "bound_sources", None)
    if not isinstance(bound, (list, tuple)) or not bound:
        return True
    bound_set = {s for s in bound if isinstance(s, str)}
    if not bound_set:
        return True
    frame_sources = set(sources)
    if frame_sources == {_FORCE_DESCRIBE_SOURCE}:
        return bound_set >= PERCEPTION_SOURCES
    return bool(frame_sources & bound_set)


def shared_observation_admits(observation: VisionObservation, agent_id: str, profile_store: Any) -> bool:
    """BF-1086 (#2171): may ``agent_id`` receive ``observation`` as a room's shared frame (BF-617).

    The same two bindings as the observer fan-out: the uploader's (AD-742c), then the agent's source binding
    (AD-746, BF-1085). An observation that did not record its sources counts as a forced describe (unknown source);
    one that did not record an uploader binding is unrestricted. Pure: reads ``profile_store.get`` only.
    """
    if observation.bound_agent_ids is not None and agent_id not in observation.bound_agent_ids:
        return False
    sources = observation.capture_sources
    return source_binding_admits(
        profile_store, agent_id, (_FORCE_DESCRIBE_SOURCE,) if sources is None else sources,
    )
```

**2c. `_process`: parse the binding once, record both fields.** Replace `:733-758` (from `obs = VisionObservation(` through the `else:` branch of the AD-742c block) with:

```python
        # AD-742c: when the uploader bound the frame to specific agents,
        # restrict fan-out to that set (intersected with registered
        # observers). When the params key is absent, fall back to legacy
        # fan-out-to-all behavior (AD-733a default).
        _bound = parse_bound_agent_ids(msg.params.get("bound_agent_ids"))
        obs = VisionObservation(
            timestamp=time.time(),
            attachment_ref=sha,
            description=description[:400],
            novelty_score=novelty_score,
            subject_identity=subject_identity,
            session_id=session_id,
            # BF-1086 (#2171): the bindings travel with the frame, so its shared copy honours them.
            capture_sources=tuple(sources_list),
            bound_agent_ids=tuple(sorted(_bound)) if _bound is not None else None,
        )
        # BF-617: record the latest observation for the shared-meeting fallback
        # (see ``latest_shared_observation``). Set before fan-out so a frame is
        # shareable even when the fan-out target set is empty; BF-1086: each
        # shared copy is checked with ``shared_observation_admits``.
        self._last_observation = obs
        if _bound is not None:
            fan_out_targets = [
                aid for aid in self._observer_agent_ids if aid in _bound
            ]
        else:
            fan_out_targets = list(self._observer_agent_ids)
```

Lines `:759-771` (the AD-746 comment, the `_filter_by_bound_sources` call, the append loop) and `:781` are unchanged.

**2d. `_filter_by_bound_sources`** (`:1267-1320`): keep the signature, the docstring (add one sentence: "BF-1086: the per-agent rule is ``source_binding_admits``, shared with the room's shared frame.") and the early return; replace everything from `frame_sources = set(sources_list)` (`:1289`) to `return kept` (`:1320`) with:

```python
        return [aid for aid in agent_ids if source_binding_admits(profile_store, aid, sources_list)]
```

After the edit, `rg -n "bound_set" src/probos` must list only `source_binding_admits`.

**2e. `__all__`** (`:1323-1327`): add `"parse_bound_agent_ids"`, `"shared_observation_admits"`, `"source_binding_admits"`.

## Section 3 -- `src/probos/routers/thread_fanout.py`

At `:490`, SEARCH `        from probos.perception.consumer import get_or_create_working_memory` REPLACE `        from probos.perception.consumer import get_or_create_working_memory, shared_observation_admits`.

SEARCH (`:512-515`):
```python
        if _shared is not None:
            _own = _wm.latest()
            if _own is None or _shared.timestamp > _own.timestamp:
                _wm.append(_shared)
```
REPLACE:
```python
        if _shared is not None:
            _own = _wm.latest()
            # BF-1086 (#2171): the shared frame honours the observer fan-out's bindings -- the uploader's (AD-742c)
            # and this agent's source binding (AD-746, BF-1085). A withheld frame is not appended here; a frame the
            # ring already holds is not removed, and the episode's dispatch read (BF-1085) binds the ring's latest.
            if (_own is None or _shared.timestamp > _own.timestamp) and shared_observation_admits(
                _shared, agent_id, getattr(runtime, "profile_store", None),
            ):
                _wm.append(_shared)
```

In the BF-617 comment (`:500-503`) replace "so everyone in the room sees the same current camera." with "so everyone in the room whose bindings admit the frame sees the same current camera (BF-1086)." Nothing else in the module changes; the 1:1 path (`routers/agents.py`) is #1960 item 3 and should call `shared_observation_admits` with the same arguments.

## Section 4 -- `src/probos/perception/wm_store.py`

Imports: add `import json`.

After `_SCHEMA` (`:38`), the precedent `cognitive/eviction_audit.py:58-61`, `:110-114`:
```python
# BF-1086 (#2171): the observation's bindings, added to new and existing files alike (one path). A JSON list of
# strings; NULL = not recorded (every row written before BF-1086).
_ADDED_COLUMNS: tuple[tuple[str, str], ...] = (
    ("capture_sources", "ALTER TABLE vision_observations ADD COLUMN capture_sources TEXT"),
    ("bound_agent_ids", "ALTER TABLE vision_observations ADD COLUMN bound_agent_ids TEXT"),
)


def _encode_str_tuple(value: tuple[str, ...] | None) -> str | None:
    return None if value is None else json.dumps(list(value))


def _decode_str_tuple(raw: object) -> tuple[str, ...] | None:
    """NULL -> ``None``; a JSON list of strings -> a tuple; anything else raises ``ValueError``."""
    if raw is None:
        return None
    value = json.loads(str(raw))  # json.JSONDecodeError is a ValueError
    if not isinstance(value, list) or not all(isinstance(v, str) for v in value):
        raise ValueError("not a JSON list of strings")
    return tuple(value)
```

In `__init__` (`:56-58`), after `conn.executescript(_SCHEMA)`:
```python
                present = {row[1] for row in conn.execute("PRAGMA table_info(vision_observations)")}
                for name, ddl in _ADDED_COLUMNS:
                    if name not in present:
                        conn.execute(ddl)
```

`load_for_agent` (`:72-104`): add `capture_sources, bound_agent_ids` to the `SELECT` after `session_id`, and build the list with a loop: decode `r[6]` and `r[7]`; on `ValueError` log a warning ("BF-1086: vision WM row for %s has an unreadable binding; not loaded") and skip that row (fail closed: a frame whose binding cannot be read is not hydrated as unrestricted); otherwise pass `capture_sources=` and `bound_agent_ids=` to the `VisionObservation(...)`.

`append` (`:106-126`): add the two columns to the `INSERT` and `_encode_str_tuple(obs.capture_sources)`, `_encode_str_tuple(obs.bound_agent_ids)` to the values.

Every method keeps its Tier-2 `try`/`except` (the module docstring, `:3-6`).

---

## Tests

### New file `tests/test_bf1086_shared_frame_bindings.py`

Fixtures: an autouse `reset_working_memories_for_tests()` before and after (as `test_bf617_shared_meeting_vision.py:34-38`); typed profiles (`CrewProfile` + `PerceptionProfile`, as `tests/test_ad746_source_binding.py:248-263`) behind a small `_Profiles` class whose `get(aid)` reads a dict (and raises for one named id where a row needs it).

| # | Name | What it proves | Base |
|---|---|---|---|
| N1 | `test_parse_bound_agent_ids_is_the_observer_rule` | `None`, `[]`, `"e1"` -> `None`; `("e1",)` -> `{"e1"}`; `["e1", "", 3]` -> `{"e1"}`; `["", 3]` -> `frozenset()` | import error |
| N2 | `test_source_binding_admits_agrees_with_the_observer_filter_on_every_case` | for agents `counselor` `["camera"]`, `ops` `["screen"]`, `legacy` default, `both` `["screen","camera"]`, `emptied` `PerceptionProfile(bound_sources=[])`, `unbound` (no profile), `mocked` (profile whose `perception` is a `MagicMock`), `raising` (`get` raises) and each of `["camera"]`, `["screen"]`, `["camera","screen"]`, `["force_describe"]`, `[]`, `["mic"]`: `[a for a in agents if source_binding_admits(store, a, s)] == consumer._filter_by_bound_sources(agents, s)`; and with `profile_store=None` every agent is admitted | import error |
| N3 | `test_shared_observation_admits` (parametrized) | rows: (a) sources `None`, default -> True; (b) sources `None`, `["screen"]` -> False; (c) `("force_describe",)`, `["camera"]` -> False; (d) `("camera",)`, `["camera"]` -> True; (e) `("camera",)`, `["screen"]` -> False; (f) `("camera","screen")`, `["screen"]` -> True; (g) agents `("a",)`, agent `b`, no store -> False; (h) agents `("a",)`, agent `a`, default -> True; (i) agents `()` -> False; (j) sources `("screen",)`, `["camera"]`, `profile_store=None` -> True; (k) no profile -> True | import error |
| N4 | `test_a_participant_bound_to_another_source_does_not_receive_the_rooms_frame` | `_render_agent_scene_block` over a `SimpleNamespace` runtime (perception on, the bf617 `_runtime` shape plus `profile_store`), a fake consumer whose shared observation is built from the six existing fields (source not recorded = unknown): `yeo` bound `["screen"]` -> the block carries the sentinel, not the scene, and `yeo`'s ring is empty | **red** (see the note below) |
| N5 | `test_default_bound_unbound_and_matching_participants_still_receive_the_rooms_frame` | same runtime: `legacy` (default), `nobody` (no profile) and `both` (`["screen", "camera"]`) each render the scene and their rings hold the shared frame (BF-617's purpose) | green |
| N6 | `test_an_uploader_bound_frame_is_not_shared_with_an_agent_outside_its_binding` (async) | the runtime of `test_bound_sources_restricts_episodic_anchor` (`tests/test_ad746_source_binding.py:109-138`) with `runtime.profile_store = None`, `perception_mode_controller = None`, `perception_engagement_registry = None`, `vision_consumer = consumer`; `consumer.register_observer("bones1")`; `await consumer._process(IntentMessage(intent="vision_observation", params={"attachment_ref": sha, "source": "camera", "session_id": "bf1086-u", "bound_agent_ids": ["data1", "bones1"]}))`. Assert: `_render_agent_scene_block(runtime, "yeo")` does not carry `"camera scene"` and `yeo`'s ring is empty; `_render_agent_scene_block(runtime, "data1")` (bound, not an observer) carries it. Then the field premise: `consumer.latest_shared_observation().capture_sources == ("camera",)` and `.bound_agent_ids == ("bones1", "data1")` | **red** on the render assertions (write the field premise last) |

Notes for the Builder:
- N1 to N3 import the three new functions **inside** each test function, so the module imports on the base and N4 to N6 can run there for the red-on-base gate.
- N4 runs on the base unedited: construct the shared observation with the six existing fields only. After Section 1 its `capture_sources` is `None` (unknown source), which `["screen"]` does not cover, so N4 is red on the base and green after. The `("camera",)` case of the row is covered by N3 (e).

### Append to `tests/test_bf932_s1_scene_refresh_background.py` (the reviewer's probe, end to end)

S1 `test_bf1086_a_forced_describe_in_a_group_round_does_not_reach_a_participant_bound_to_one_source` (`@pytest.mark.asyncio`). Reuse `_seam`, `_upload`, `_group_round`, `_close_seam`, `_NEW`, `_OLD` (`:173-174`, `:260-325`) with an ungated `_complete` returning `LLMResponse(content=_NEW, model="vision-fake")`. Before the round: `seam.rt.profile_store = _Profiles({"scout1": ["screen"], "bones1": default})` (typed profiles). `sha_new = await _upload(seam)`; `await _group_round(seam)`. Assert:
- `scout1` (bound to `screen`; the round's forced describe is of unknown source): its ring's latest `attachment_ref == "sha-old"`; `_NEW not in seam.prompts["scout1"]` and `_OLD in seam.prompts["scout1"]`; its episode (`source == "group_chat_fanout"`) has `visual_attachment_ref == "sha-old"` and `f"[saw: {_NEW}]" not in EpisodicMemory._prepare_document(episode)`.
- `bones1` (default): its episode binds `sha_new` and its prompt carries `_NEW` (BF-1085 E2 and BF-617, the control).
- Last (errors on the base): `seam.consumer.latest_shared_observation().capture_sources == ("force_describe",)` and `.bound_agent_ids is None`.
`finally: await _close_seam(seam)`. Red on the base (scout1's ring, prompt and episode carry `sha_new`).

### Append to `tests/test_ad742f_wm_persistence.py`

| # | Name | What it proves |
|---|---|---|
| W1 | `test_bf1086_the_bindings_round_trip` | an observation with `capture_sources=("screen",)`, `bound_agent_ids=("e1",)`, one with both `None`, and one with `capture_sources=()`, `bound_agent_ids=()` load back equal (`()` and `None` stay distinct) |
| W2 | `test_bf1086_an_existing_database_gains_the_columns_and_its_rows_load_unrecorded` | a file created with the seven-column schema (`wm_store.py:26-35` as on this base) holding one row; `WorkingMemoryStore(path)` twice (idempotent); `PRAGMA table_info` lists both columns; the old row loads with `capture_sources is None` and `bound_agent_ids is None` |
| W3 | `test_bf1086_a_row_whose_binding_cannot_be_read_is_not_loaded` | two rows appended; a raw `UPDATE` sets one row's `bound_agent_ids` to `'{oops'` and, in a second case, `'[1]'`; `load_for_agent` returns only the other row |

### Existing tests that must stay green (and why)

BF-617: `tests/test_bf617_shared_meeting_vision.py` (all six; no profile store, fields `None`). BF-620: `tests/test_bf620_shared_meeting_vision_restart.py` (all five; `test_non_observer_sees_borrowed_feed_end_to_end`, `:107-125`, has no profile store). BF-624: `tests/test_bf624_stale_meeting_vision_refresh.py` (all six; a `MagicMock` profile store -> "see all"; `test_up_to_date_observer_ring_is_not_downgraded`, `:95-108`, pins that the freshness check still gates the append). BF-1085: `tests/test_ad986a_987_group_memory_enrichment.py:305`, `:364`, `:414`, `:439`; `tests/test_ad746_source_binding.py:237-287` (the filter's results through the moved rule). AD-742c: `tests/test_ad742c_per_agent_camera.py` (including the source scan `:178-191`). AD-742f: `tests/test_ad742f_wm_persistence.py:39-48`, `:119-129`.

## Focused command

```
d:/ProbOS/.venv/Scripts/pytest.exe -n 0 -q tests/test_bf1086_shared_frame_bindings.py tests/test_bf617_shared_meeting_vision.py tests/test_bf620_shared_meeting_vision_restart.py tests/test_bf624_stale_meeting_vision_refresh.py tests/test_bf622_strip_visual_context.py tests/test_ad978_group_perception.py tests/test_ad986a_987_group_memory_enrichment.py tests/test_bf932_s1_scene_refresh_background.py tests/test_ad746_source_binding.py tests/test_ad746a_force_describe_mirror.py tests/test_ad742c_per_agent_camera.py tests/test_ad742f_wm_persistence.py tests/test_ad733a_vision_consumer.py tests/test_ad733b_proactive_observer.py tests/test_ad733c1_force_describe.py tests/test_ad733_2_screen_source.py tests/test_ad733_frame_endpoint.py tests/test_ad744_explicit_share.py tests/test_ad1031_camera_bid.py tests/test_bf666_force_describe_cache_expiry.py tests/test_dm_camera_hook_deadline.py tests/test_ad914_group_chat_fanout.py tests/test_ad933a_group_episode.py
```

Durations from `tests/fixtures/file_durations.json`: about 20 s for the 20 measured files (largest: `ad733_frame_endpoint` 6.6, `ad733_2_screen_source` 3.8, `ad744_explicit_share` 3.7, `ad914` 2.5). Not measured: `test_bf932_s1_scene_refresh_background.py`, `test_dm_camera_hook_deadline.py`, the new file.

## Mutation table (each mutant tied to its killer)

| ID | Mutant | Killer |
|---|---|---|
| R-M1 | the router appends without `shared_observation_admits` (the base) | N4, N6, S1 |
| R-M2 | the router passes `None` as the profile store | N4, S1 |
| R-M3 | the admit result replaces the freshness check (`if admits: append`) | `test_up_to_date_observer_ring_is_not_downgraded` (bf624 `:95`) |
| P-M1 | `shared_observation_admits` ignores `bound_agent_ids` | N3 (g), N6 |
| P-M2 | `bound_agent_ids is not None` -> truthiness (`()` unrestricted) | N3 (i) |
| P-M3 | a `None` source passed on as `()` | N3 (a) |
| P-M4 | a `None` source admitted unconditionally | N3 (b) |
| F-M1 | in `source_binding_admits`, `bound_set >= PERCEPTION_SOURCES` -> `bound_set & PERCEPTION_SOURCES` | S1, N3 (c), `tests/test_ad746_source_binding.py:237` |
| F-M2 | `source_binding_admits` returns `False` when the store is `None` | N3 (j), N2, `test_non_observer_falls_back_to_shared_observation` (bf617 `:87`) |
| F-M3 | `_filter_by_bound_sources` keeps a private copy of the loop, its forced branch removed (drift) | N2, `tests/test_ad746_source_binding.py:237` |
| C-M1 | `_process` records `capture_sources=None` | N6 (field premise) |
| C-M2 | `_process` records `bound_agent_ids=None` | N6 |
| W-M1 | `append` does not write the two columns | W1 |
| W-M2 | `load_for_agent` ignores the two columns | W1 |
| W-M3 | the column migration removed | W2 |
| W-M4 | an unreadable binding loads as `None` (unrestricted) | W3 |
| W-M5 | `()` stored as NULL | W1 |

Run each against its named killer and record the result in the build report.

## What the Captain sees

- With perception on (the vessel), every crew member at the default binding, and a room's latest frame captured from camera or screen, or force-described, that records no uploader binding (a forced describe never records one): the binding check admits that frame for each participant, so the shared append is gated by the freshness check alone, as before (BF-617).
- A crew member whose binding the Captain narrowed (for example `screen` only) no longer receives, in a group round, a frame of a source outside its binding or a forced describe (whose source is unknown); its prompt shows its own latest frame or the "no visual data" sentinel; its group episode binds its own ring's latest frame as read at dispatch (BF-1085, unchanged). A withheld frame is not appended to that ring, a frame already in the ring is not removed, and the frame read may be one the prompt dropped as stale (AD-1055).
- A room's latest frame that records an uploader binding (a frame the Captain uploaded for specific agents) is shared in a group round only with those agents. A frame uploaded for specific agents and then force-described (a group round asks for a force-describe of the latest cached frame before dispatch when perception and `dm_force_describe_enabled` are on, a vision consumer exists and the round's describe deadline is not spent, `thread_fanout.py:431-444`) is shared with each source-admitted participant, because a forced describe records no uploader binding (Blind spot 1, unchanged).
- After a restart, frames recorded after this change keep their bindings; frames recorded before it count as "source unknown, no uploader binding".

## What This Does NOT Change

- The 1:1 DM path (`routers/agents.py`): #1960 item 3, which should call `shared_observation_admits` with the same arguments.
- The latest-frame cache (`_LatestFrameCandidate`, `consumer.py:43`) and the frame route's mirror (`routers/perception.py:250`): a forced describe still carries no uploader binding (Blind spot 1).
- `latest_shared_observation()`'s signature, BF-620's choice of the freshest observer frame, `force_describe_current_frame`'s synthetic intent (`consumer.py:957-967`).
- BF-1085's dispatch read and episode binding (`thread_fanout.py:695-698`, `:768`, `:1147`).
- The observer fan-out's results (the same rule, moved) and the anchor's `agent_ids`.
- Stored episodes and stored ring rows (no backfill).

## Tracking (exact text; ASCII; insert at the top of `PROGRESS.md`, above whatever entry is first at build time, and at the top of `DECISIONS.md` Era V, above its first `###` entry)

`PROGRESS.md`:
```
**BF-1086 (2026-12-16), #2171 -- a group room's shared frame honours the source and uploader bindings.**
- BF-617's shared append gave every participant the room's latest frame, before and outside AD-742c's uploader binding and AD-746's source binding, so a participant the observer fan-out excluded still saw the frame and its group episode bound it. The observation now records its sources and its uploader binding; one rule (`shared_observation_admits`, over `source_binding_admits`, the observer fan-out's own per-agent rule) decides both paths; the ring store keeps the two fields across a restart.
- Default-bound and unbound participants still see the room's camera unless the room's latest frame records an uploader binding that leaves them out. A narrowed participant renders its own ring or the sentinel; a withheld frame is not appended to its ring (a frame already there is not removed), and its group episode binds its ring's latest frame as before (BF-1085). Rows stored before this change load as "source unknown, no uploader binding".
- Not changed: the 1:1 path (#1960 item 3 should use the same rule); a forced describe still carries no uploader binding (the latest-frame cache does not record it).
- Tests: 10 new functions; mutation: 17 rows, each killed by its named case. Contract `prompts/bf-1086-shared-frame-honours-source-and-agent-bindings.md`.
```

`DECISIONS.md` (Era V):
```
### BF-1086 -- a shared frame obeys the bindings of the fan-out that produced it (2026-12-16, #2171)
- **The rule.** A room's shared frame (BF-617) reaches a participant only when the observer fan-out's two bindings would admit it: the uploader's agent binding (AD-742c) and the participant's source binding (AD-746; a frame of unknown source needs a binding that covers every source, BF-1085). One public rule decides both paths, so they cannot drift.
- **Why.** "Everyone in the room sees the same camera" was written for a non-observer with an empty or stale ring, not to override a binding. A binding that one path enforces and another bypasses is not a control.
- **Rejected.** Recording that a room shares one camera by design (it weakens the binding; the Captain's call, not taken); a method on the consumer (doubles and a hasattr guard); filtering inside latest_shared_observation (a signature change); a side map of bindings (lost on restart).
```

AD ledger: regenerated, not hand-edited. `scripts/gen_ad_ledger.py` reads BF numbers too (`gen_ad_ledger.py:574-588`; the gate checks it, `run_test_gate.py:1240`), and these entries introduce BF-1086, so after the tracker commit the orchestrator regenerates `docs/development/ad-ledger-snapshot.json` and `docs/development/open-ads-report.md` with `scripts/gen_ad_ledger.py` and commits the pair as the stack's fourth commit (as for BF-1081 and BF-1083; `gen_ad_ledger.py --check` exits 0). The Builder does not touch the pair. `scripts/ad_ceiling.py` on this tree: CEILING AD-1431, NEXT AD-1432 (from GitHub issue titles); this contract allocates no AD.

Suggested commit subjects (no AD or BF token; each ends with the issue):
1. `Draft the build contract for the shared meeting frame's bindings (Refs #2171)`
2. `The shared meeting frame honours the source and uploader bindings (Fixes #2171)`
3. `Record the shared meeting frame binding rule in PROGRESS and DECISIONS (Refs #2171)`

## Acceptance Criteria

- [ ] The red-on-base gate recorded: N4, N6 and S1 fail on the unmodified tree (output in the build report).
- [ ] N1 to N6, S1, W1 to W3 pass.
- [ ] `rg -n "bound_set" src/probos` lists only `source_binding_admits`; `rg -n "shared_observation_admits" src/probos` lists its definition, `__all__` and the one router call.
- [ ] Every mutant in the table run against its named killer, result recorded. A precondition of the commit: the tracker's "17 rows, each killed by its named case" is true only after this campaign; if a row survives, that tracker line changes (to the count killed and the survivor named) before the commit.
- [ ] The focused command passes at `-n 0`.
- [ ] Tracker text as given, ASCII, inserted above the first entry at build time.
- [ ] Verify all changes comply with the Engineering Principles in `.github/copilot-instructions.md`.

## Diff Reviewer: properties to verify

1. One rule: the observer fan-out (`_filter_by_bound_sources`) and the shared append both reach `source_binding_admits`; no second copy of the binding logic exists in `src`.
2. The moved code is the old code: `parse_bound_agent_ids` and `source_binding_admits` give the same results as `consumer.py:749-752` and `:1286-1320` on this base for every input (N1, N2).
3. The router appends only when the freshness check and `shared_observation_admits(_shared, agent_id, getattr(runtime, "profile_store", None))` both pass; the render still returns the ring's render in every case and stays Tier-2.
4. `VisionObservation`'s new fields are last, default `None`, tuples (the class stays frozen and hashable).
5. `_process` records `capture_sources=tuple(sources_list)` and the sorted parse that also drives the fan-out; `_last_observation` is still set before the fan-out filters.
6. The ring store: the migration is idempotent; a row without the columns loads as `None`/`None`; an unreadable binding is skipped, never loaded unrestricted; every method still swallows and logs DB errors.
7. The strings `tests/test_ad742c_per_agent_camera.py:187-191` scans for are still in `consumer.py`.
8. Nothing outside the four production files changes; `latest_shared_observation()`, the 1:1 path and BF-1085's dispatch read are untouched.

## Verified Against Codebase (2026-12-16, tree `6e55ff9f`)

Searches by ripgrep (the Grep tool) over `src`, `tests` and `ui`; `git grep` is denied under the bridge.

```
V1  working_memory.py:36-44   @dataclass(frozen=True) class VisionObservation: timestamp, attachment_ref, description,
                              novelty_score, subject_identity="unknown", session_id=""
V2  consumer.py:26            from typing import Any, AsyncIterator
    consumer.py:28            from probos.crew_profile import PERCEPTION_SOURCES  # BF-1085 (#1876 E2)
    consumer.py:30            from probos.perception.working_memory import VisionObservation
    consumer.py:43            _LatestFrameCandidate = tuple[str, float]
    consumer.py:46            _FORCE_DESCRIBE_SOURCE = "force_describe"
V3  consumer.py:266-273       BF-617 comment; self._last_observation: Any = None
    consumer.py:280,298-314   def latest_shared_observation; BF-620 scan of observer rings
V4  consumer.py:610-617       sources_list from "sources" or "source" (default "camera")
    consumer.py:733-740       obs = VisionObservation(... session_id=session_id)
    consumer.py:744           self._last_observation = obs
    consumer.py:749-758       _bound_raw = msg.params.get("bound_agent_ids") ... fan_out_targets
    consumer.py:766-771       fan_out_targets = self._filter_by_bound_sources(...); wm.append(obs)
    consumer.py:781           anchor_agent_ids = list(fan_out_targets)
    consumer.py:957-967       synthetic IntentMessage params: attachment_ref, mime, captured_at, source, session_id, force
V5  consumer.py:1267-1320     def _filter_by_bound_sources; profile_store None -> list(agent_ids) (:1286-1288);
                              source_unknown (:1292); bound_set >= PERCEPTION_SOURCES (:1316); return kept (:1320)
    consumer.py:1323-1327     __all__ = ["VisionConsumer", "get_or_create_working_memory", "reset_working_memories_for_tests"]
V6  thread_fanout.py:451      def _render_agent_scene_block(runtime, agent_id)
    thread_fanout.py:490-491  lazy import of get_or_create_working_memory; _wm = ...
    thread_fanout.py:506-515  _shared = _consumer.latest_shared_observation() ...; if _own is None or _shared.timestamp > _own.timestamp: _wm.append(_shared)
    thread_fanout.py:695,698  _bind_visual = ...; dispatch_frames: dict[str, Any] = {}
    thread_fanout.py:764,768  _scene_block = _render_agent_scene_block(...); dispatch_frames[agent_id] = _dispatch_frame(agent_id)
    thread_fanout.py:1147     _obs = dispatch_frames.get(reply["agent_id"])
V7  wm_store.py:25-38         _SCHEMA: seven data columns, no binding columns
    wm_store.py:56-58         executescript(_SCHEMA); commit
    wm_store.py:80-102        SELECT six fields; VisionObservation(...) per row
    wm_store.py:113-125       INSERT seven columns
V8  routers/perception.py:216-238   bound_agent_ids parsed from the agent_ids form field into params
    routers/perception.py:250       _vc.record_uploaded_frame(sha, session_id, captured_at)   (no binding)
V9  crew_profile.py:339       PERCEPTION_SOURCES: frozenset[str] = frozenset({"camera", "screen"})
    crew_profile.py:367-369   bound_sources default ["camera", "screen"];  :375-388 __post_init__ drops unknown, dedupes
    crew_profile.py:644-646   ProfileStore.get(agent_id) -> self._profiles.get(agent_id)
V10 cognitive/eviction_audit.py:58-61, :110-114   _ADDED_COLUMNS + PRAGMA table_info migration precedent
V11 config/system.yaml:143 episode_visual_binding_enabled: true;  :1765-1766 perception: enabled: true
V12 tests: test_bf617_shared_meeting_vision.py:41-48 (_FakeConsumer), :61-67 (_runtime, no profile_store), :87
           test_bf620_shared_meeting_vision_restart.py:54-63, :107-125
           test_bf624_stale_meeting_vision_refresh.py:56-68 (MagicMock runtime), :95-108
           test_ad986a_987_group_memory_enrichment.py:90-119 (_build), :305, :350-361 (_SharedFrameConsumer), :364, :414, :439
           test_bf932_s1_scene_refresh_background.py:173-175, :220-242, :260-325
           test_ad746_source_binding.py:98-161, :237-287;  test_ad742c_per_agent_camera.py:178-191 (source scan)
           test_ad742f_wm_persistence.py:39-48, :119-129
V13 scripts/ad_ceiling.py     CEILING: AD-1431 (GitHub issue titles); NEXT: AD-1432
```

## Absence Verified (2026-12-16, tree `6e55ff9f`)

```
A1 CLAIM: the new fields cannot break an existing VisionObservation construction
   RUN:   rg -c "VisionObservation\(" over src, tests, ui
   FOUND: 36 in 16 files: src 2 (consumer.py:733, wm_store.py:95), tests 34 in 14 files, ui 0.
          Positional first argument: rg "VisionObservation\(\s*[0-9a-z_.()]+\s*," and the multiline
          rg -U "VisionObservation\(\s*\n\s*[^\s=]+\s*," -> 0 matches. Subclass: rg "\(VisionObservation\)" -> 0.
   HOLDS: yes, and by construction: both fields are appended after the six existing ones with defaults.
A2 CLAIM: the shared slot has one production reader, the group render
   RUN:   rg -n "latest_shared_observation|_last_observation" over src, tests, ui
   FOUND: src: consumer.py (:273 init, :280 def, :298-299 read, :744 write, docstring mentions), thread_fanout.py:508-509
          (the one call and its hasattr guard); tests: two doubles define latest_shared_observation
          (test_bf617:47, test_ad986a_987:357); test_bf620 and test_bf624 write or read _last_observation directly
          (11 lines); ui: 0
   HOLDS: yes (one production call: thread_fanout.py:508)
A3 CLAIM: no test makes a consumer whose shared observation is a MagicMock
   RUN:   rg -n "vision_consumer\s*=\s*(MagicMock|Mock|AsyncMock|None)|vision_consumer=(MagicMock|Mock)" tests
   FOUND: only "= None" (test_ad742e:148, test_ad791a:97, test_ad794:50, test_ad809:185, test_bf932_s1:230) and a docstring
          (test_ad733c4:7). Not covered by this search: a MagicMock runtime that never sets vision_consumer (its
          auto-attribute would return a MagicMock observation); the focused command's group-round files are the check.
   HOLDS: for explicit assignments
A4 CLAIM: none of the new names exists yet
   RUN:   rg "capture_sources|shared_observation_admits|source_binding_admits|parse_bound_agent_ids" over src, tests, ui
   FOUND: 0
   HOLDS: yes
A5 CLAIM: existing readers of "bound_agent_ids" read the intent param, not an observation attribute
   RUN:   rg -n "bound_agent_ids" over src, tests, ui
   FOUND: src: consumer.py:749, routers/perception.py:216,218,237,238; tests: test_ad733_2_screen_source.py:182,198,
          test_ad742c_per_agent_camera.py (13 lines: params and the source scan), test_ad744_explicit_share.py:96; ui: 0
   HOLDS: yes
A6 CLAIM: _render_agent_scene_block has one production caller
   RUN:   rg -n "_render_agent_scene_block\(" over src, tests, ui
   FOUND: src: thread_fanout.py:451 (def), :764 (call); tests: test_ad978, test_bf617, test_bf620, test_bf624; ui: 0
   HOLDS: yes
A7 CLAIM: the two serializers of observation fields name the fields
   RUN:   rg -n "vision_observations|WorkingMemoryStore\(" over src, tests; read routers/perception.py:280-304
   FOUND: wm_store.py (explicit SELECT and INSERT columns); routers/perception.py:291-301 (explicit dict keys);
          runtime.py:1109 and startup/finalize.py:6900 construct the store. tests/test_ad1270_* and
          tests/test_working_memory_store.py construct a different WorkingMemoryStore (connection_factory keyword).
   HOLDS: for these two; a reader that serializes by pattern (asdict/vars) was not enumerated across src
A8 CLAIM: a forced describe carries no uploader binding
   RUN:   read consumer.py:957-967 and routers/perception.py:243-255
   FOUND: the synthetic intent has no bound_agent_ids; the mirror records (sha, session_id, captured_at) only
   HOLDS: yes (Blind spot 1)
```

## Prior Art and Blind Spots

- **Internal.** BF-617 / BF-620 / BF-624 (the shared append and its two fallbacks; the purpose this contract keeps), AD-742c (uploader binding), AD-746 (source binding), BF-1085 E2 (unknown source needs a full binding) and B (the episode binds the dispatch read). Adopted: their rules unchanged, now in one place. AD-1340's `_ADDED_COLUMNS` migration (`eviction_audit.py:58-61`) adopted for Section 4.
- **External.** ProbOS-specific plumbing (one policy shared by two delivery paths of the same frame); no outside analogue searched. `docs/research/reference-projects.md` not consulted for this bug fix.
- **Blind spots.**
  1. A forced describe carries no uploader binding: the latest-frame cache and the route's mirror record `(sha, session_id, captured_at)` only (A8), so a frame uploaded for specific agents and then force-described (a group round asks for a force-describe of the latest cached frame before dispatch when perception and `dm_force_describe_enabled` are on, a vision consumer exists and the round's describe deadline is not spent, `thread_fanout.py:431-444`) reaches each source-admitted observer and participant, on both paths. Pre-existing and outside #2171; considered, deferred. It belongs with BF-1085's deferred item (carry the capture source through the cache): one follow-up that records source and binding in the cache would cover both.
  2. A narrowed participant whose room's latest frame is outside its binding gets nothing shared, even when an older admitted frame exists in an observer ring (BF-620 picks the freshest overall). Considered, deferred: a per-agent fallback is new behaviour, not a binding repair.
  3. Rows stored before this change load as "not recorded": unknown source (fails closed for a narrowed binding) and no uploader binding. Reach: after the upgrade's first restart, only until the first describe of the session sets the shared slot.
  4. #1960 item 3: the 1:1 path should apply `shared_observation_admits(obs, agent_id, runtime.profile_store)` before any shared fallback; the observation now carries what it needs.
  5. A `MagicMock` observation is withheld rather than shared (A3); no explicit test double returns one.

## Revision 1, 2026-12-16 (after review round 1 of the staged candidate; Architect)

- **Round 1 (static) was NOT READY on three findings, none a code defect; two were about this contract's text, repaired here.** The candidate's code and tests were written by a Builder in a write-only phase (nothing run); phase B (red on the base, the focused command, the mutation campaign) runs before round 2.
- **`Collection[str]`, not `Iterable[str]`** (Solution, Section 2a import, Section 2b signature). `_filter_by_bound_sources` passes ONE `sources` list to every agent, so a one-shot iterator would be spent by the first agent and the rest would be judged on an empty source set; the parameter type now says the argument is re-iterable, as the code's docstring does.
- **AD ledger line corrected** (Tracking). It said "no change"; `gen_ad_ledger.py` reads BF numbers (`:574`, `for series in ("AD", "BF")`) and the gate runs its `--check` (`run_test_gate.py:1240`), so the pair is regenerated after the tracker commit and committed by the orchestrator as the stack's fourth commit, as for BF-1081 and BF-1083. The Builder does not touch it.
- **The campaign is a precondition of the commit** (Acceptance Criteria). The tracker's "17 rows, each killed by its named case" stays, and is true only once the campaign has run; a surviving row changes that line before the commit.

## Revision 2, 2026-12-16 (after review round 3 and the round-three brake decision; the sentences are the Architect's, applied by the orchestrator)

- **Three public sentences claimed more than the code does; each is narrowed in place** (decision 5, "What the Captain sees", and the tracking text). (1) The uploader audience holds only for a frame that records an uploader binding; a forced describe records none (Blind spot 1, unchanged), and a group round asks for a force-describe of the latest cached frame before dispatch when perception and `dm_force_describe_enabled` are on, a vision consumer exists and the round's describe deadline is not spent (`thread_fanout.py:431-444`). (2) A withheld frame is not appended to the ring by the shared append or by the observer fan-out; a frame a ring already holds is not purged, and BF-1085's dispatch read binds the ring's latest observation even when the render dropped it as stale (AD-1055). (3) Default-bound and unbound participants still see the room's camera unless the room's latest frame records an uploader binding that leaves them out. The code, the tests and the mutation table are unchanged.
- **Two clauses of the brake decision's sentences are left out**: "never the withheld frame" and "so this round's dispatch read cannot return it". A ring can hold a frame that was admitted earlier (or was hydrated from a store written before this change), and the next clause of each sentence already says such a frame is not removed.

## Revision 3, 2026-12-16 (after review round 4 and the round-four brake decision; Architect)

- **Lines 6 and 9** (Decision, Severity): "backward compatible for default-bound and unbound participants" and "default crew see no change" are replaced by the condition the code applies: such a participant keeps a camera, screen or force-described shared frame unless the frame records an uploader binding that leaves it out (`shared_observation_admits`, Section 2b).
- **Line 50** (decision 3, first sentence): it now names the uploader binding and the freshness check that gate the append (`thread_fanout.py:517` on the staged tree), drops "still", and says "the room's latest frame", not "the room's camera".
- **Lines 203-204** (Section 3 REPLACE): the comment is now the comment as built (`thread_fanout.py:514-516` on the staged tree). The old text said a withheld frame is never in the ring and the dispatch read cannot bind it; a copy admitted earlier or hydrated from the store contradicts both.
- **Line 330** (What the Captain sees): the "current camera", "nothing changes" and "everyone" claims are dropped; the bullet now says the binding check admits a camera, screen or force-described frame with no uploader binding for each default-bound participant, so the freshness check alone gates the append, as before.
- **Lines 332, 494 and 509**: "each group round (force-)describes before dispatch" becomes the condition in `_maybe_force_describe_frame` (`thread_fanout.py:431-444`). Line 509 is edited in place because it is the Revision 2 note's restatement of the same parenthetical; left as it was, the record would repeat the claim this revision withdraws. Line 494's last clause now reads "would cover both" (public-text scan).
- The orchestrator restored two conditions the drafting call left out of that parenthetical (a vision consumer exists; the round's describe deadline is not spent), as the brake decision's own table has them, and cited lines 431-444, the whole gate of the function.
- The code, the tests and the mutation table are unchanged.
