# BF-1043 slice 2 (#2072): an episode with no source is stored and read as "unknown", graded agent_inference; the generic federation path names the peer as a direct_message's sender

**Drafted by:** `claude-architect` (Claude Code, Opus 5.5), 2026-12-18
**Status:** drafted; oracle: section 19 (executed results) and the Revision notes at the end. **Owning issue:** #2072 (BF-1043). Slice 1 is PR #2108 (merged). The PR refers to the issue with `Refs #2072`; the issue waits after this slice for the live check of slice 1 (a Captain restart).
**Base:** origin/main `4bc7048788d8eb4b4ece7b99c29c5adbc946786c` (2026-12-18, AD-1426 S3+S4 merged as PR #2189). Every line anchor below is from that tree.
**Number:** BF-1043 (the issue). No new number; `scripts/ad_ceiling.py` was not run (nothing is allocated).
**Kind and severity:** bug, low reach. Part A (no source): at this base no production `Episode(` construction writes an empty source (section 17, A1), so the new default reaches rows stored before AD-541 and any caller that passes an empty or non-`str` source. Part B (federation): federation is off by default (`config.py:2487`); the peers are the operator's static list.
**License posture:** no new dependency.
**Size** (measured, section 19): production +40 -9 (`types.py` +23 -3, `episodic.py` +11 -5, `bridge.py` +6 -1); tests +366 -6 (the new file, 339 lines; the BF-938 guard +14 -3, `test_memory_integrity.py` +5 -2, `test_ad1123` +8 -1); trackers +11. About 400 lines before the trackers.
**Tests:** one new file, 7 functions, 33 collected cases (section 19). One existing test is renamed and its assertion changed (section 6, Section 5); one test is added to the BF-938 guard; one frozen hash is updated with its history line. Revision 3: one test of `test_ad607_memory_security.py` moves its unrecognised label from "unknown" to "forged" and one test is added beside it (+8 -1). None removed.
**Line endings:** every edited tracked file is `i/lf w/crlf` (`git ls-files --eol`, section 16). Match after normalising. New text is ASCII except the em dash the `resolve_provenance` docstring already holds (Section 1c keeps the base's byte sequence).

## 0. Event types

None.

## 1. Interface (named first)

| Item | Value |
|---|---|
| Enum member | `probos.types.MemorySource.UNKNOWN = "unknown"` (new) |
| Map entry | `SOURCE_TO_SOURCE_TYPE["unknown"] = "agent_inference"` (new) |
| Function | `probos.types.normalize_episode_source(source: object) -> str` (new): a value that is not a `str`, or a `str` that is empty or only whitespace, gives `"unknown"`; any other `str` is returned as given |
| Grading | `probos.types.resolve_provenance`: a `source` equal to `"unknown"` with an empty `source_type` is graded `agent_inference` before the existing rule, so confidence 1.0 becomes 0.5; a non-default confidence is kept |
| Store | `EpisodicMemory._episode_to_metadata` normalises the source once and uses the result for the stored `source`, the hashed episode and the grading |
| Hash | `compute_episode_hash` hashes `normalize_episode_source(episode.source)` |
| Load | `EpisodicMemory._metadata_to_episode` reads `normalize_episode_source(metadata.get("source"))`; `source_type` and `confidence` read as stored, as at the base |
| Federation | `FederationBridge._handle_intent_request`, generic path: for `intent == "direct_message"` with `type(params) is dict`, the delivered params are a copy with `"from": f"federation:{message.source_node}"` |
| Settings | none |

## 2. Problem

| Item | Evidence (base `4bc70487`) | Defect |
|---|---|---|
| A missing source is stored as `direct` | `episodic.py:4486`, `:4491`, `:4504` (`ep.source or "direct"`) | An episode stored with an empty or `None` source is recorded as the agent's own observation, back-filled `observation` (`types.py:777`, `:798`) |
| A row with no source key reads as `direct` | `episodic.py:4726` (`metadata.get("source", "direct")`) | A row from before AD-541 is recalled as `[direct | ...]` (`cognitive_agent.py:10866-10868`) |
| The hash maps a missing source to `direct` | `episodic.py:1105` | Same default inside the content hash |
| A test pins the defect | `tests/test_memory_integrity.py:102-116` (`test_missing_source_defaults_to_direct`) | Asserts the row with no source reads as `"direct"` |
| The generic federation path keeps the peer's `from` | `federation/bridge.py:1679-1687`; the directed path stamps it at `:2010` | A peer's `direct_message` that says `"from": "hxi"` is first-hand under slice 1's rule (`cognitive_agent.py:454`, `:13181-13183`); `"from": "captain"` or `"hxi_profile"` makes the hook store nothing (`:13135-13136`) |

## 3. Solution (the decision; the conditions are stated here and in the docstrings only)

### Census (question 1)

**Producers of a source-less episode.** None among production `Episode(` constructions. `tests/test_bf938_episode_source_guard.py` enumerates every `Episode(` call under `src/probos` with the AST (`:154-189`) and resolves each `source` to its labels (default form `"direct"` from the dataclass default, `types.py:707`; literals; `MemorySource` members; locals; two `**payload` feeders); its third test requires every label to be in `KNOWN_MEMORY_SOURCES` (`:212-216`), which holds no empty string (`memory_security.py:58-74`). The three computed sites copy a label already written: `episodic.py:4726` (load), `memory_security.py:447` (AD-607i's redacted copy), `knowledge/store.py:197` (the knowledge store's JSON copy). Section 19 records the count by form. So the slice reaches: rows in the store with no `source` key (written before AD-541; their number on the vessel is not known here), and any caller that passes an empty, blank or non-`str` source.

**The knowledge store copy** (`knowledge/store.py:156-167`) writes no `source`, and its loader defaults to `"direct"` (`:197`); its one writer passes the episode built at `runtime.py:6344-6351` with `source="direct"` and stores it at `:6360`. It is left as it is: its default is its writer's label.

**Readers of `Episode.source`** (section 16, the grep):

| Reader | Line | What "unknown" does there |
|---|---|---|
| Recall memory list, rendered as the header | `cognitive_agent.py:12499` -> `:10866-10868` | header reads `[unknown | unverified]` |
| Proactive memory list | `proactive.py:2227` | the label passes through |
| Context manifest | `context_manifest.py:221` | passes through (capped at `MAX_SOURCE_CHARS`) |
| Memory graph node | `routers/memory_graph.py:288` | passes through; `ui/` matches no source value (section 17, A4) |
| Oracle result | `oracle_service.py:1076` | passes through |
| Social memory reply | `social_memory.py:151` | `Source: unknown` |
| AD-607b provenance check | `memory_security.py:129-131`, `:138` | `"unknown"` is in `KNOWN_MEMORY_SOURCES` through `MemorySource` (`:73`), so an armed check keeps it; the correlation rule judges `direct` only |
| Retrieval practice | `retrieval_practice.py:232` | selects `direct` only, so a row read as "unknown" is not practised |
| Storage gate | `storage_gate.py:171` | reads the producer's episode before the store normalises; unchanged for a producer's own label |
| Recall band | `episodic.py:173` | `!= "reflection"`: treated as `direct` was |
| Reflection filters | `episodic.py:1128`, `guided_reminiscence.py:189`, `cognitive_agent.py:13323` | not a reflection, as before |
| SIF integrity | `sif.py:370-376` | the empty-source branch does nothing; "unknown" is non-empty and adds no issue. Its hash check (`:381-388`): section 3, "Rows already stored" |

**Readers of the grade.** `Episode.source_type` is read at the store (`episodic.py:4491`) and the load (`:4651`) and nowhere else in `src` (section 17, A2). `Episode.confidence` is read by the composite rerank (`episodic.py:3493-3495`), which is off (`config.py:984`) and has no `confidence` weight by default (`:985-992`).

### Decision (question 2): label "unknown", graded `agent_inference` (0.5)

The two proposals differ in two things, the label and the grade, and the slice takes one of each.

- **Label: a new `MemorySource.UNKNOWN`.** The issue's mapping gives a grade, not a label: with the label left `direct`, recall still prints `[direct]` (`cognitive_agent.py:10866-10868`), which slice 1 rejected for the same reason (DECISIONS, BF-1043, "Label"). Labelling it `secondhand` states that a peer said it, which nothing recorded. Keeping an empty label fails AD-607b: `validate_provenance` reads `""` as `unknown_source:` (`memory_security.py:129-131`) and an armed check drops it. "unknown" says what is known, and #2075 can tell it apart from both `direct` and `secondhand`.
- **Grade: `agent_inference` (0.5), as the issue maps it, not below SECONDHAND.** `SOURCE_TYPE_CONFIDENCE` has no grade under 0.5 (`types.py:763-770`), and no measurement supports a lower number. The one reader of stored confidence is the rerank, off with no weight by default (above), so a lower number changes no recall today. A row with no source is most often a row from before AD-541, when the dataclass default made every episode `direct`; ranking those under a peer's report has no evidence either.

**Where it applies.** `normalize_episode_source` is the one rule. `EpisodicMemory._episode_to_metadata` calls it once and uses the result for the stored `source`, the episode it hashes and the grading; `compute_episode_hash` calls it, so the producer's episode, the stored row and the read-back episode hash alike (the duplicate check at `episodic.py:2107-2109` hashes the producer's episode); `_metadata_to_episode` calls it on the stored value. `resolve_provenance` grades a `source` of "unknown" and does not normalise: its one caller (`episodic.py:4490`) passes the normalised label, and its unchanged line keeps `source or "direct"` for any other caller.

**Inputs at each new branch (rule e).**

| Input | `normalize_episode_source` | Stored (`source`, `source_type`, `confidence`), no caller grade |
|---|---|---|
| `""`, `None`, `"   "`, `7`, `b"direct"` | `"unknown"` | `("unknown", "agent_inference", 0.5)` |
| `"unknown"` | `"unknown"` | `("unknown", "agent_inference", 0.5)` |
| `"direct"` | as given | `("direct", "observation", 1.0)`, as at the base |
| `"secondhand"` with no `source_type` | as given | `("secondhand", "agent_inference", 1.0)`, as at the base (AD-871's rule) |
| a label outside `MemorySource` (`"captain_chat"`, `"mystery_label"`, 10,000 characters) | as given | `(label, "observation", 1.0)`, as at the base |
| `""` with `confidence=0.7` | `"unknown"` | `("unknown", "agent_inference", 0.7)` |
| `""` with `source_type="observation"` | `"unknown"` | `("unknown", "observation", 0.8)` |

**An unrecognised label is not regraded.** The issue's remedy text says "an unknown or missing source". At this base the allowlist `KNOWN_MEMORY_SOURCES` (`cognitive/memory_security.py:58-74`, 18 labels) holds 13 labels that `SOURCE_TO_SOURCE_TYPE` (`types.py:776-782`, 5 keys) does not map; 7 of those 13 are written by an `Episode(` construction in `src` (`action_dispatch`, `captain_chat`, `crew_collaboration`, `group_chat_fanout`, `multi_agent_chat`, `qualification_test`, `wardroom_import`: P1), among them `captain_chat`, the Captain's own chat, and the other 6 (`consolidated_thought`, `designed`, `federated`, `imported`, `introspection`, `seeded`) are allowed but written by no construction. Grading those `agent_inference` would grade the Captain's words as inference; it is a separate decision (one map entry per label) and is not in this slice. This narrows the issue's remedy text, not an acceptance line.

**Rows already stored (rule j).** No migration. A warm boot reads each row on demand:
- a row with a stored non-empty `source` reads it as stored; its hash is unchanged (`normalize_episode_source` returns a non-empty `str` as given);
- a row with no `source` key, or a stored value that names no source, reads as "unknown", with `source_type` and `confidence` as stored (a row from before AD-871 has neither key and reads `""` and 1.0, `episodic.py:4651-4655`). Its grade becomes `agent_inference` only if the episode is written again through `_episode_to_metadata`;
- such a row that also carries a `content_hash` (the BF-103 id migration recomputes it from the read-back episode, `episodic.py:561-562`, so a row with no `source` key got a hash over `"direct"`) no longer matches it. Only the recall paths that call `_verify_episode_hash` with the collection recompute and store the hash (`episodic.py:1188-1197`), and only with verification on (`self._verify_on_recall`, the `verify_content_hash` argument, default True, `:1408`, `:1461`; `config.py:859`): `recall_for_agent_with_confidence` (`:4108-4110`, and `recall_for_agent` through it, `:4016`), `recent_for_agent` (`:4282-4284`), `recall_for_agent_scored` (`:4845-4847`, and `recall_weighted` through it, `:4999`, and `recall_valid_at` through that, `:5209`) and `recall_by_anchor` (`:5334-5336`, `:5383-5385`, and `recall_by_anchor_scored` through it, `:3880`). The other recall paths (`recall`, `recall_with_confidence`, `recall_with_control`, `recall_by_intent`, `recent`) read the row as "unknown" and leave its hash as stored. The startup sweep rewrites the hash for the newest 200 rows (`:988-1075`), and runs only with verification on and migrations not skipped (`startup/cognitive_services.py:550-558`). A row that no verifying recall reaches and that is outside the sweep's newest 200 keeps the old hash, and the SIF check reports "content hash mismatch" for it whenever its 10-row sample holds it (`sif.py:364`, `:381-388`). Section 19 measures each step. Whether the vessel's store holds any row with no `source` key is not known here (the live data is not read); section 13 gives the Captain's read-only check;
- the read writes nothing to a row with no `content_hash` (C5).

### Federation (question 3)

The generic path builds the delivered params as a copy with `"from": f"federation:{message.source_node}"` when the payload's `intent` is `"direct_message"` and its `params` is a `dict`, as the directed path does (`bridge.py:2010`). The peer's payload is not written to. Other intents, and params that are not a `dict`, are delivered as the peer sent them (C7). Not stamped here: `federation_source_node`, `federation_message_id`, `session` (the directed path's other keys, `:2011-2014`); no reader of the generic path's delivery needs them (section 17, A5).

What a transported sender gets from each reader of `params["from"]` in `cognitive_agent.py`, before and after (section 19 runs the hook for each):

| Peer wrote `from` | `:13134-13136` (skip) | `:13180-13195` (grade) | `:13228` (`trigger_agent`) | `:7934` (BF-932 timing line) | `:1136-1139` (BF-737 discriminator) |
|---|---|---|---|---|---|
| `hxi`, `channel`, `pacing_scheduler` | before: stored; after: stored | before DIRECT 1.0; after SECONDHAND 0.5 | before the peer's text; after `federation:<node>` | no line either way | logs `federation:<node>` |
| `captain`, `hxi_profile` | before: nothing stored; after: stored | after SECONDHAND 0.5 | after `federation:<node>` | `hxi_profile`: before a line, after none | logs `federation:<node>` |
| the recipient's own type | stored | before DIRECT (own echo); after SECONDHAND | after `federation:<node>` | none | logs `federation:<node>` |
| another agent, absent, `""` | stored | before SECONDHAND or DIRECT (absent, `""`); after SECONDHAND | after `federation:<node>` | none | logs `federation:<node>` |

Outside `cognitive_agent.py`, `threads/agent_group_chat.py:251` reads `from` for a different intent; the stamp is for `direct_message` only.

### Rejected
- **A source-level "unknown" graded below 0.5** (a new `source_type`): above.
- **Changing the dataclass default** (`types.py:707`) to `""`: every default-form producer (section 19 counts them) would turn "unknown", the Captain's paths among them; those producers chose `direct` by omission, and that is a census per producer, not this slice.
- **A migration that writes "unknown" into rows with no key:** the issue keeps stored rows as stored unless a migration is chosen; reading them as "unknown" needs no write.
- **Normalising inside `resolve_provenance` as well:** its one caller passes the normalised label, so a second normalisation is not observable through any caller and no test could hold it.
- **Stamping every federated intent's `from`:** the issue names `direct_message`; another intent's `from` is a separate question (section 18).

## 4. Operation order and commits

Stage explicit paths only. Before each commit run `git diff --cached --stat` and stop on any unexpected file or any file with more than 200 deletions. Every commit body ends with `Refs #2072.`. Subjects follow `#2072: <text> (Refs #2072)` and carry no `AD-` or `BF-` token.

1. **Contract.** Text: `Build prompt for the episode with no source and the federation sender`. Path: `prompts/bf-1043-s2-episode-without-source-and-federation-sender.md`.
2. **Apply** sections 6 and 7, then run section 8.
3. **Review** (section 11).
4. **Commits.**
   - **Code.** Text: `An episode with no source is stored as unknown at half confidence; federation names a direct message's sender`. Paths (8): `src/probos/types.py`, `src/probos/cognitive/episodic.py`, `src/probos/federation/bridge.py`, `tests/test_bf1043_s2_episode_source_default.py` (new), `tests/test_memory_integrity.py`, `tests/test_bf938_episode_source_guard.py`, `tests/test_ad1123_bounded_federation_relay.py`, `tests/test_ad607_memory_security.py` (Revision 3).
   - **Trackers.** Text: `Trackers: the episode with no source and the federation sender`. Paths: `PROGRESS.md`, `DECISIONS.md`, `docs/development/ad-ledger-snapshot.json`, `docs/development/open-ads-report.md` (the last two regenerated by `scripts/gen_ad_ledger.py` after P-T1 and P-T2, then `--check`).
5. **Gate** (section 10), then the PR (section 12).

Commit, tracker and PR text must not contain the substrings fix, clos or resolv in any case, nor a status word `scripts/gen_ad_ledger.py:126-132` matches (retired, abandoned, withdrawn, superseded, deferred, postponed, closed, shipped, staged, landed, open), in any case. New source and test lines avoid the three substrings too: no new line names `resolve_provenance` (the blocks of Section 1c and 2c leave every line holding it unchanged); the test file uses no `pytest.fixture` decorator; no new text says "suffix" or "prefix".

## 5. Application: may and may not

- **May:** apply the blocks of sections 6 and 7; run the focused command, the preflight, the mutation campaign, `gen_ad_ledger.py` (then `--check`), `git diff --check`.
- **May (Revision 3):** edit `tests/test_ad607_memory_security.py` by the block of `### Section 8` (inside section 6) only.
- **May not:** edit `config/system.yaml`, `ui/`, `knowledge/store.py`, `memory_security.py`, `cognitive_agent.py`, `sif.py`, or any file not in section 4. Do not read or write `%LOCALAPPDATA%\ProbOS\data`. Do not run the broad gate except as section 10 says.
- **Hard stops (to the Architect):**
  - a SEARCH that does not match exactly once after normalising;
  - a focused test red outside the new file, other than: the four edited test files before their blocks are applied; the AD-1123 worktree-diff guard (`test_ad1123_bounded_federation_relay.py:2058-2092`, `test_federation_relay_contract_has_no_unrelated_worktree_diff`), which reads `git diff --name-only` and is red while `bridge.py` is changed but not staged (section 8); the three ledger tests of `test_ad1184_ad_ledger.py` before phase 5 regenerates the ledger;
  - the new frozen hash of Section 7 differing from the one the Builder's tree gives for `_handle_intent_request` (the hash is of the AST of that method alone; a difference means the Builder's method differs from Section 3's block);
  - a red preflight check;
  - a premise assertion of C1, C5 or C6 that does not hold (report the measured value; do not loosen it);
  - a mutant marked killed below that survives.

## 6. Implementation

### Section 1: `src/probos/types.py`

**1a.** SEARCH:

```python
    BRIEFING = "briefing"        # Received during onboarding (AD-486, future)
    REFLECTION = "reflection"    # AD-599: Synthesized from dream consolidation insights
```

REPLACE:

```python
    BRIEFING = "briefing"        # Received during onboarding (AD-486, future)
    REFLECTION = "reflection"    # AD-599: Synthesized from dream consolidation insights
    UNKNOWN = "unknown"          # BF-1043: no source was recorded (normalize_episode_source)
```

**1b.** SEARCH:

```python
    "briefing": "external",        # received during onboarding
    "reflection": "reflection",    # synthesized during dream consolidation
}

# ``source_type`` used when a legacy ``source`` tag is unrecognized.
DEFAULT_SOURCE_TYPE: str = "observation"

```

REPLACE:

```python
    "briefing": "external",        # received during onboarding
    "reflection": "reflection",    # synthesized during dream consolidation
    "unknown": "agent_inference",  # BF-1043: no source was recorded (normalize_episode_source)
}

# ``source_type`` used when a legacy ``source`` tag is unrecognized.
DEFAULT_SOURCE_TYPE: str = "observation"


def normalize_episode_source(source: object) -> str:
    """BF-1043 (#2072): the ``Episode.source`` label ``EpisodicMemory`` stores and reads back.

    A value that is not a ``str``, or a ``str`` that is empty or only whitespace, names no
    source and gives ``MemorySource.UNKNOWN.value`` ("unknown"), which ``SOURCE_TO_SOURCE_TYPE``
    maps to ``agent_inference``. Any other ``str`` is returned as given, including a label
    outside ``MemorySource``; ``DEFAULT_SOURCE_TYPE`` grades those, as before.
    """
    if isinstance(source, str) and source.strip():
        return source
    return MemorySource.UNKNOWN.value

```

**1c.** SEARCH (the em dash on the second line is the base's byte sequence; keep it):

```python
    ``SOURCE_TYPE_CONFIDENCE``. Caller-provided non-default confidence and
    pre-AD-871 episodes (empty ``source_type``) are never silently downgraded —
    "store raw, never derived".
    """
    resolved_type = source_type or SOURCE_TO_SOURCE_TYPE.get(source or "direct", DEFAULT_SOURCE_TYPE)
```

REPLACE:

```python
    ``SOURCE_TYPE_CONFIDENCE``. BF-1043 (#2072): an empty ``source_type`` with a
    ``source`` of "unknown" (``MemorySource.UNKNOWN``, which ``normalize_episode_source``
    gives for a source that names nothing) is graded ``agent_inference`` first, so
    confidence 1.0 becomes 0.5 by the same rule. Any other empty ``source_type`` is
    back-filled from ``source`` with the caller's confidence kept, and a non-default
    confidence is kept as given — "store raw, never derived".
    """
    if not source_type and source == MemorySource.UNKNOWN.value:
        source_type = SOURCE_TO_SOURCE_TYPE[MemorySource.UNKNOWN.value]
    resolved_type = source_type or SOURCE_TO_SOURCE_TYPE.get(source or "direct", DEFAULT_SOURCE_TYPE)
```

### Section 2: `src/probos/cognitive/episodic.py`

**2a.** SEARCH:

```python
    mark_contradicted,
    resolve_provenance,
)
from probos.types import EBBINGHAUS_DEFAULT_STABILITY_SECONDS
```

REPLACE:

```python
    mark_contradicted,
    normalize_episode_source,
    resolve_provenance,
)
from probos.types import EBBINGHAUS_DEFAULT_STABILITY_SECONDS
```

**2b.** SEARCH:

```python
        "trust_deltas": episode.trust_deltas,
        "source": episode.source or "direct",
    }
```

REPLACE:

```python
        "trust_deltas": episode.trust_deltas,
        # BF-1043 (#2072): the label the store writes, so a source that names nothing hashes as "unknown".
        "source": normalize_episode_source(episode.source),
    }
```

**2c.** SEARCH:

```python
        dur = float(ep.duration_ms)
        # Build normalized Episode for hashing so hash matches stored values
        from dataclasses import replace
        normalized = replace(ep, timestamp=ts, duration_ms=dur, source=ep.source or "direct", anchors=None)

        # AD-871: Resolve graded provenance (back-fill source_type from the
        # legacy source tag; derive confidence from source_type when graded).
        _source_type, _confidence = resolve_provenance(
            ep.source or "direct", ep.source_type, ep.confidence
        )
```

REPLACE:

```python
        dur = float(ep.duration_ms)
        # BF-1043 (#2072): a source that names nothing is stored as "unknown" (normalize_episode_source).
        source_label = normalize_episode_source(ep.source)
        # Build normalized Episode for hashing so hash matches stored values
        from dataclasses import replace
        normalized = replace(ep, timestamp=ts, duration_ms=dur, source=source_label, anchors=None)

        # AD-871: Resolve graded provenance (back-fill source_type from the
        # legacy source tag; derive confidence from source_type when graded).
        _source_type, _confidence = resolve_provenance(
            source_label, ep.source_type, ep.confidence
        )
```

**2d.** SEARCH:

```python
            "trust_deltas_json": json.dumps(ep.trust_deltas),
            "source": ep.source or "direct",
```

REPLACE:

```python
            "trust_deltas_json": json.dumps(ep.trust_deltas),
            "source": source_label,
```

**2e.** SEARCH:

```python
            trust_deltas=json.loads(metadata.get("trust_deltas_json", "[]")),
            source=metadata.get("source", "direct"),
```

REPLACE:

```python
            trust_deltas=json.loads(metadata.get("trust_deltas_json", "[]")),
            # BF-1043 (#2072): a row with no source, or a stored value that names none, reads as "unknown"; any
            # other stored label reads as stored. source_type and confidence are read above, as before.
            source=normalize_episode_source(metadata.get("source")),
```

### Section 3: `src/probos/federation/bridge.py`

SEARCH:

```python
        payload = message.payload
        intent = IntentMessage(
            intent=payload.get("intent", ""),
            params=payload.get("params", {}),
```

REPLACE:

```python
        payload = message.payload
        params = payload.get("params", {})
        if payload.get("intent") == "direct_message" and type(params) is dict:
            # BF-1043 (#2072): the sender of a direct_message is the peer node, as the directed path stamps it
            # (_handle_direct_message_request). The peer's "from" is replaced in a copy; its payload is not written.
            params = {**params, "from": f"federation:{message.source_node}"}
        intent = IntentMessage(
            intent=payload.get("intent", ""),
            params=params,
```

### Section 4: `tests/test_bf938_episode_source_guard.py`

**4a.** SEARCH:

```python
from probos.types import Episode, MemorySource
```

REPLACE:

```python
from probos.types import Episode, MemorySource, normalize_episode_source
```

**4b.** SEARCH:

```python
    ("cognitive/episodic.py", "_metadata_to_episode", "metadata.get('source', 'direct')"):
        "read back from the metadata store() and seed() wrote",
```

REPLACE:

```python
    ("cognitive/episodic.py", "_metadata_to_episode", "normalize_episode_source(metadata.get('source'))"):
        "read back from the metadata store() and seed() wrote; a value that names no source reads as 'unknown'",
```

**4c.** SEARCH:

```python
def test_each_production_label_passes_the_provenance_check(label: str) -> None:
    assert validate_provenance(Episode(agent_ids=["agent-a"], source=label)) == (True, "")
```

REPLACE:

```python
def test_each_production_label_passes_the_provenance_check(label: str) -> None:
    assert validate_provenance(Episode(agent_ids=["agent-a"], source=label)) == (True, "")


def test_no_episode_construction_writes_a_label_that_reads_as_unknown() -> None:
    # BF-1043 (#2072): EpisodicMemory stores a source that names nothing as "unknown" (normalize_episode_source).
    # Each label an Episode( site writes is kept as written, so the rule changes no producer's label.
    sites = _sites()
    assert len(sites) >= _MIN_SITES  # premise: the enumeration found the producers
    changed = sorted(
        (site.where, label) for site in sites for label in site.labels if normalize_episode_source(label) != label
    )
    assert changed == []
```

### Section 5: `tests/test_memory_integrity.py` (a test that pinned the defect)

SEARCH:

```python
    def test_missing_source_defaults_to_direct(self):
```

REPLACE:

```python
    def test_missing_source_reads_as_unknown(self):
        # BF-1043 (#2072): this test pinned the defect as the contract: a row with no source read back as
        # "direct", the agent's own observation. A missing source reads as MemorySource.UNKNOWN now;
        # tests/test_bf1043_s2_episode_source_default.py covers the grade and the stored row.
```

SEARCH (the same test's last two lines; the assertion line alone occurs twice in the file, so the block holds the call):

```python
        ep = EpisodicMemory._metadata_to_episode("test-id", "test doc", metadata)
        assert ep.source == "direct"
```

REPLACE:

```python
        ep = EpisodicMemory._metadata_to_episode("test-id", "test doc", metadata)
        assert ep.source == "unknown"
```

### Section 6: tests/test_ad1123_bounded_federation_relay.py (the frozen AST hash)

SEARCH:

```python
    # Previous hash: b47b8d1ca55923c744f1de056d7b921f8adc1856c56bbbc9a5115e87c86641de
    ("src/probos/federation/bridge.py", "FederationBridge", "_handle_intent_request"):
        "5d10e4c9371c15226effa1158bbba6b33f9de98e95fca61b4f7f36dadb0c60b5",
```

REPLACE:

```python
    # Previous hash: b47b8d1ca55923c744f1de056d7b921f8adc1856c56bbbc9a5115e87c86641de
    # BF-1043 (#2072): rewritten deliberately, not as a side effect. For a
    # direct_message whose params are a dict, the generic path delivers a copy
    # of the params with `from` set to `federation:<source node>`, as the
    # directed path does, so the sender recorded is the peer node and not the
    # `from` the peer wrote. Other intents, and params that are not a dict, are
    # delivered as at the previous hash.
    # Previous hash: 5d10e4c9371c15226effa1158bbba6b33f9de98e95fca61b4f7f36dadb0c60b5
    ("src/probos/federation/bridge.py", "FederationBridge", "_handle_intent_request"):
        "f5fd2ebc096668a38efd99a6416c79b3ed294af00dc89c66de13d336e4393fcf",
```

### Section 8: tests/test_ad607_memory_security.py (a test that used "unknown" as its unrecognised label; Revision 3)

Numbered 8 so that no existing section is renumbered; it is the last code or test block and is applied before Section 7. The file is unchanged between `4bc70487` and `59093b6a`.

SEARCH:

```python
    def test_validate_provenance_unknown_source_fails(self) -> None:
        ep = make_episode(source="unknown")
        ok, reason = validate_provenance(ep)
        assert ok is False
        assert reason.startswith("unknown_source:")
```

REPLACE:

```python
    def test_validate_provenance_unknown_source_fails(self) -> None:
        # BF-1043 (#2072): this used "unknown" as its unrecognised label. "unknown" is now MemorySource.UNKNOWN and is
        # in KNOWN_MEMORY_SOURCES (the test below), so the unrecognised label here is "forged", as further down.
        ep = make_episode(source="forged")
        ok, reason = validate_provenance(ep)
        assert ok is False
        assert reason.startswith("unknown_source:")

    def test_validate_provenance_unknown_label_passes(self) -> None:
        # BF-1043 (#2072): EpisodicMemory stores and reads a source that is not a str, or is empty or only
        # whitespace, as MemorySource.UNKNOWN ("unknown"); the label is in KNOWN_MEMORY_SOURCES, so it passes.
        assert validate_provenance(make_episode(source="unknown")) == (True, "")
```

### Section 7: trackers (P-T1, P-T2)

**P-T1** (`PROGRESS.md`, after line 1 and its blank line). SEARCH:

```markdown
# ProbOS Progress

```

REPLACE (substitute `YYYY-MM-DD`):

```markdown
# ProbOS Progress

**BF-1043 slice 2 (YYYY-MM-DD), #2072 -- an episode with no source is stored as "unknown" and graded agent_inference (0.5); a direct_message on the generic federation path names the peer node as its sender.**
- **Change.** New `MemorySource.UNKNOWN` ("unknown") and `normalize_episode_source` in `types.py`. `EpisodicMemory` stores an episode whose source names nothing as "unknown" and, with no `source_type`, grades it `agent_inference`, so confidence 1.0 becomes 0.5; a stored row with no source reads back as "unknown". A named source keeps its label and its grade. `FederationBridge._handle_intent_request` delivers a `direct_message` with its sender set to `federation:<node>`, as the directed path does. Conditions: the contract's section 3 and the docstrings in `types.py`. Contract `prompts/bf-1043-s2-episode-without-source-and-federation-sender.md`.
- **The Captain sees.** Recall headers read `[unknown | ...]` for any stored row without a source (no `Episode(` construction in `src` writes one at this base); federation is off by default. The contract's section 13 gives a read-only count for the vessel's store. #2072 waits for slice 1's live check.
- Tests `tests/test_bf1043_s2_episode_source_default.py` (new); `tests/test_memory_integrity.py` (one test renamed: it pinned the old default); `tests/test_bf938_episode_source_guard.py` (one test added); `tests/test_ad1123_bounded_federation_relay.py` (the frozen hash of `_handle_intent_request`, with its history line); `tests/test_ad607_memory_security.py` (one test's unrecognised label moves from "unknown" to "forged"; one test added: AD-607b accepts "unknown").

```

**P-T2** (`DECISIONS.md`, at the head of Era V). SEARCH:

```markdown
## Era V — Civilization (Phases 31-36)

```

REPLACE (substitute `YYYY-MM-DD`; the heading line keeps the base's em dash):

```markdown
## Era V — Civilization (Phases 31-36)

### BF-1043 slice 2 -- an episode with no source is "unknown", graded as agent inference (YYYY-MM-DD, #2072)
- **Label and grade.** A source that is not a `str`, or is empty or only whitespace, is stored and read as `MemorySource.UNKNOWN` ("unknown"), mapped to `agent_inference`; with no `source_type` and confidence 1.0 the store grades it 0.5. Conditions: the contract's section 3 and the docstrings in `types.py`.
- **Rejected.** A grade below SECONDHAND (no grade under 0.5 exists and no measurement supports one; stored confidence is read only by the composite rerank, off with no confidence weight by default); the label `secondhand` (it states a peer said it); an empty label (AD-607b reads it as an unknown source and drops it when armed); a migration of stored rows (a read gives "unknown" without writing a source).
- **Not regraded.** A label outside `MemorySource`, such as `captain_chat`, keeps its label and its grade; regrading those is one decision per label.
- **AD-607b.** "unknown" is in `KNOWN_MEMORY_SOURCES` through `MemorySource`, so an armed provenance check keeps an episode labelled "unknown"; a label outside that set is still reported as `unknown_source:`.
- **Federation.** The generic intent path names the peer node as the sender of a `direct_message`, as the directed path does, so slice 1's first-hand senders cannot be claimed by a peer.

```

## 7. Tests (new file, full text: `tests/test_bf1043_s2_episode_source_default.py`)

```python
"""BF-1043 (#2072) slice 2: an episode with no source is stored and read as "unknown", graded agent_inference.

The rule is normalize_episode_source (probos.types): a source that is not a str, or that is empty or only
whitespace, names no source. EpisodicMemory stores it as MemorySource.UNKNOWN ("unknown"); with no source_type
and confidence 1.0 the stored grade is agent_inference at 0.5. A stored row with no source reads back as
"unknown", with its other fields as stored. A named source keeps its label and its grade.

Over federation, the generic intent path (FederationBridge._handle_intent_request) names the peer node as the
sender of a direct_message whose params are a dict, so a peer that writes "from": "hxi" is recorded secondhand.

Stores are real EpisodicMemory instances on a temporary path. The federation cases drive the real
FederationBridge.handle_inbound into a real IntentBus whose subscriber calls the real
CognitiveAgent._store_action_episode. No LLM is called.
"""

from __future__ import annotations

import contextlib
from collections.abc import AsyncIterator, Iterator
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import pytest

from probos.cognitive.cognitive_agent import CognitiveAgent
from probos.cognitive.episodic import EpisodicMemory, compute_episode_hash
from probos.cognitive.memory_security import KNOWN_MEMORY_SOURCES, validate_provenance
from probos.config import FederationConfig, MemorySecurityConfig, PeerConfig
from probos.extensions import overlay
from probos.federation.bridge import FederationBridge
from probos.federation.router import FederationRouter
from probos.mesh.intent import IntentBus
from probos.mesh.signal import SignalManager
from probos.types import (
    Episode,
    FederationMessage,
    IntentMessage,
    IntentResult,
    MemorySource,
    NodeSelfModel,
    normalize_episode_source,
)

# Long ago, as tests/test_bf938_ad607_recall_gate.py stores its episodes.
_T0 = 1_700_000_000.0
_AGENT = "agent-a"
_QUERY = "coolant loop reading"
_INTENT = "bf1043_s2_report"
_TEXT = "the coolant loop read 12 degrees at 0400"
_PEER = "node-b"
_LONG = "x" * 10_000
# Each names no source: empty, None, only whitespace, an int, bytes.
_NO_SOURCE = pytest.mark.parametrize(
    "source", ["", None, "   ", 7, b"direct"], ids=["empty", "none", "blank", "int", "bytes"],
)


@contextlib.asynccontextmanager
async def _memory(root: Path) -> AsyncIterator[EpisodicMemory]:
    store = EpisodicMemory(db_path=str(root / "chroma" / "episodes.db"), max_episodes=100, relevance_threshold=0.0)
    await store.start()
    try:
        yield store
    finally:
        await store.stop()


def _episode(episode_id: str, source: Any, **extra: Any) -> Episode:
    return Episode(
        id=episode_id,
        timestamp=_T0,
        user_input=f"the engineering section reported the {_QUERY} within limits",
        agent_ids=[_AGENT],
        outcomes=[{"intent": _INTENT, "success": True}],
        correlation_id=f"corr-{episode_id}",
        source=source,
        **extra,
    )


def _row(store: EpisodicMemory, episode_id: str) -> tuple[dict[str, Any], str]:
    # The row as ChromaDB holds it; sif.py's integrity check reads the same collection.
    row = store._collection.get(ids=[episode_id], include=["metadatas", "documents"])
    assert row["ids"] == [episode_id]  # premise: the row is in the store
    return dict(row["metadatas"][0]), row["documents"][0]


def _grade(metadata: dict[str, Any]) -> tuple[Any, Any, Any]:
    return metadata["source"], metadata["source_type"], metadata["confidence"]


# --- C1: stored and read as "unknown" at 0.5 ------------------------------------------------------------------


@_NO_SOURCE
async def test_an_episode_with_no_source_is_stored_and_read_as_unknown_at_half_confidence(
    tmp_path: Path, source: Any,
) -> None:
    raw = _episode("bf1043-s2-none", source)
    async with _memory(tmp_path) as store:
        await store.store(raw)
        metadata, document = _row(store, raw.id)
        [episode] = await store.recall_by_intent(_INTENT)

    assert _grade(metadata) == ("unknown", "agent_inference", 0.5)
    assert (episode.source, episode.source_type, episode.confidence) == ("unknown", "agent_inference", 0.5)
    # One hash for the row as stored, as read back and as its producer built it (the duplicate check in
    # EpisodicMemory.store hashes the producer's episode), so no reader finds a mismatch.
    assert metadata["content_hash"] == compute_episode_hash(
        EpisodicMemory._metadata_to_episode(raw.id, document, metadata)
    )
    assert metadata["content_hash"] == compute_episode_hash(raw)


# --- C2: a caller's own grade is kept -------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("extra", "expected"),
    [
        ({"confidence": 0.7}, ("unknown", "agent_inference", 0.7)),
        ({"source_type": "observation"}, ("unknown", "observation", 0.8)),
        ({"source_type": "tool_result", "confidence": 0.9}, ("unknown", "tool_result", 0.9)),
    ],
    ids=["own-confidence", "own-source-type", "both"],
)
def test_a_callers_own_grade_is_kept_for_an_episode_with_no_source(
    extra: dict[str, Any], expected: tuple[str, str, float],
) -> None:
    assert _grade(EpisodicMemory._episode_to_metadata(_episode("bf1043-s2-own", "", **extra))) == expected


# --- C3: a named source keeps its label and its grade ---------------------------------------------------------


@pytest.mark.parametrize(
    ("source", "expected"),
    [
        ("direct", ("direct", "observation", 1.0)),
        ("secondhand", ("secondhand", "agent_inference", 1.0)),
        (MemorySource.REFLECTION, ("reflection", "reflection", 1.0)),
        ("captain_chat", ("captain_chat", "observation", 1.0)),
        ("mystery_label", ("mystery_label", "observation", 1.0)),
        (_LONG, (_LONG, "observation", 1.0)),
        ("unknown", ("unknown", "agent_inference", 0.5)),
    ],
    ids=["direct", "secondhand", "reflection-member", "captain-chat", "unmapped", "long", "unknown"],
)
def test_a_named_source_keeps_its_label_and_its_grade(source: str, expected: tuple[str, str, float]) -> None:
    assert normalize_episode_source(source) is source
    assert _grade(EpisodicMemory._episode_to_metadata(_episode("bf1043-s2-named", source))) == expected


# --- C4: a stored row reads as "unknown" only when it names no source -----------------------------------------


@pytest.mark.parametrize("stored", ["absent", "", "   ", 7], ids=["absent", "empty", "blank", "int"])
def test_a_row_with_no_source_reads_as_unknown_with_its_grade_as_stored(stored: Any) -> None:
    metadata = EpisodicMemory._episode_to_metadata(_episode("bf1043-s2-legacy", "direct"))
    del metadata["source_type"], metadata["confidence"]  # a row from before AD-871 carries neither key
    if stored == "absent":
        del metadata["source"]  # a row from before AD-541 carries no source
    else:
        metadata["source"] = stored
    episode = EpisodicMemory._metadata_to_episode("bf1043-s2-legacy", "doc", metadata)

    assert (episode.source, episode.source_type, episode.confidence) == ("unknown", "", 1.0)

    metadata["source"] = "direct"  # the control: a stored label reads as stored
    assert EpisodicMemory._metadata_to_episode("bf1043-s2-legacy", "doc", metadata).source == "direct"


# --- C5: the real recall, with AD-607b's provenance check armed -----------------------------------------------


async def test_a_stored_row_with_no_source_or_hash_is_recalled_as_unknown_and_left_as_stored(tmp_path: Path) -> None:
    legacy = _episode("bf1043-s2-legacy", "direct")
    metadata = EpisodicMemory._episode_to_metadata(legacy)
    for key in ("source", "source_type", "confidence", "content_hash", "_hash_v"):
        del metadata[key]  # a row from before AD-541: no source and no content hash
    async with _memory(tmp_path) as store:
        assert await store.seed([_episode("bf1043-s2-direct", "direct")]) == 1  # premise
        store._collection.add(
            ids=[legacy.id], documents=[EpisodicMemory._prepare_document(legacy)], metadatas=[metadata],
        )
        store.set_security_config(MemorySecurityConfig(enforce_provenance=True))
        recalled = {rs.episode.id: rs.episode for rs in await store.recall_weighted(_AGENT, _QUERY, k=5)}
        after, _ = _row(store, legacy.id)

    assert set(recalled) == {"bf1043-s2-direct", legacy.id}  # the armed check drops neither
    assert recalled[legacy.id].source == "unknown"
    assert MemorySource.UNKNOWN.value in KNOWN_MEMORY_SOURCES
    assert validate_provenance(recalled[legacy.id]) == (True, "")
    assert after == metadata  # no key added or changed by the read


# --- federation: the generic intent path ----------------------------------------------------------------------


@contextlib.contextmanager
def _no_intent_hooks() -> Iterator[None]:
    # AD-698's registry is module-level; tests/test_ad1276_federation_denial_reaches_the_peer.py empties it the
    # same way, so no hook another test registered decides these deliveries.
    hooks = overlay._PRE_INTENT_AUTH_HOOKS
    saved = list(hooks)
    hooks.clear()
    try:
        yield
    finally:
        hooks.clear()
        hooks.extend(saved)


class _Transport:
    """Records what the bridge sends back to the peer."""

    def __init__(self) -> None:
        self.sent: list[FederationMessage] = []

    @property
    def connected_peers(self) -> list[str]:
        return [_PEER]

    async def send_to_peer(self, peer_node_id: str, message: FederationMessage) -> None:
        self.sent.append(message)

    async def send_to_all_peers(self, message: FederationMessage) -> list[str]:
        return [_PEER]

    async def deliver_response(self, source_node: str, message: FederationMessage) -> None:
        self.sent.append(message)

    async def request_peer(self, *_args: Any, **_kwargs: Any) -> FederationMessage | None:
        return None

    async def receive_with_timeout(self, *_args: Any, **_kwargs: Any) -> FederationMessage | None:
        return None


def _agent(store: EpisodicMemory) -> CognitiveAgent:
    agent = CognitiveAgent.__new__(CognitiveAgent)  # the hook reads only the attributes set here (as slice 1's test)
    agent.agent_type = "counselor"
    agent.id = "counselor-0"
    agent._runtime = SimpleNamespace(
        episodic_memory=store,
        ontology=SimpleNamespace(get_agent_department=lambda _agent_type: "science"),
    )
    return agent


async def _deliver(store: EpisodicMemory, intent_name: str, params: Any) -> tuple[list[Any], list[FederationMessage]]:
    """One intent_request from the peer through the real bridge: the params each delivery carried, and the replies."""
    agent = _agent(store)
    seen: list[Any] = []

    async def _handler(intent: IntentMessage) -> IntentResult:
        seen.append(intent.params)
        if intent.intent == "direct_message" and type(intent.params) is dict:
            await agent._store_action_episode(
                intent, {"params": dict(intent.params)}, {"success": True, "result": "Noted."},
            )
        return IntentResult(intent_id=intent.id, agent_id=agent.id, success=True, result="Noted.", confidence=1.0)

    bus = IntentBus(SignalManager())
    bus.subscribe(agent.id, _handler)
    transport = _Transport()
    bridge = FederationBridge(
        node_id="node-a",
        transport=transport,
        router=FederationRouter(),
        intent_bus=bus,
        config=FederationConfig(
            enabled=True,
            node_id="node-a",
            peers=[PeerConfig(node_id=_PEER, address="tcp://127.0.0.1:65000")],
            forward_timeout_ms=100,
            gossip_interval_seconds=1_000.0,
            validate_remote_results=False,
        ),
        self_model_fn=lambda: NodeSelfModel(node_id="node-a"),
    )
    with _no_intent_hooks():
        await bridge.handle_inbound(FederationMessage(
            type="intent_request",
            source_node=_PEER,
            message_id="bf1043-s2-msg",
            payload={"intent": intent_name, "params": params, "id": "bf1043-s2-intent"},
            timestamp=0.0,
        ))
    return seen, transport.sent


# --- C6: a peer's direct_message names the peer and is stored secondhand --------------------------------------


@pytest.mark.parametrize(
    "sender",
    ["hxi", "captain", "hxi_profile", "channel", "pacing_scheduler", "counselor", "yeoman", "", _LONG, None],
    ids=["hxi", "captain", "hxi-profile", "channel", "pacing", "own-type", "agent", "empty", "long", "absent"],
)
async def test_a_direct_message_on_the_generic_federation_path_names_the_peer_and_is_stored_secondhand(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, sender: str | None,
) -> None:
    # The hook stores only for crew agents; which agents are crew is not what this test exercises.
    monkeypatch.setattr("probos.crew_utils.is_crew_agent", lambda agent, ontology: True)
    params = {"text": _TEXT} if sender is None else {"text": _TEXT, "from": sender}
    as_sent = dict(params)
    async with _memory(tmp_path) as store:
        seen, sent = await _deliver(store, "direct_message", params)
        [episode] = await store.recall_by_intent("direct_message")

    assert seen == [{"text": _TEXT, "from": f"federation:{_PEER}"}]
    assert params == as_sent  # the peer's payload is not written to
    assert [message.type for message in sent] == ["intent_response"]
    assert (episode.source, episode.source_type, episode.confidence) == ("secondhand", "agent_inference", 0.5)
    assert episode.anchors is not None and episode.anchors.trigger_agent == f"federation:{_PEER}"


# --- C7: other intents and params that are not a dict are delivered as sent -----------------------------------


@pytest.mark.parametrize(
    ("intent_name", "params"),
    [
        ("bf1043_s2_probe", {"text": _TEXT, "from": "hxi"}),
        ("direct_message", "not a dict"),
        ("direct_message", ["from", "hxi"]),
    ],
    ids=["other-intent", "str-params", "list-params"],
)
async def test_the_generic_path_delivers_other_intents_and_params_that_are_not_a_dict_as_sent(
    tmp_path: Path, intent_name: str, params: Any,
) -> None:
    async with _memory(tmp_path) as store:
        seen, sent = await _deliver(store, intent_name, params)

    assert seen == [params]
    assert [message.type for message in sent] == ["intent_response"]  # the peer gets its reply
```

## 8. Checks and mutation table

**Focused command** (after applying, and on the frozen candidate as the consolidated focused check):

```
d:/ProbOS/.venv/Scripts/pytest.exe tests/test_bf1043_s2_episode_source_default.py tests/test_bf1043_dm_episode_source.py tests/test_ad871_provenance_envelope.py tests/test_memory_integrity.py tests/test_bf938_episode_source_guard.py tests/test_bf938_ad607_recall_gate.py tests/test_bf938_ad607_binding.py tests/test_ad607_memory_security.py tests/test_ad541b_reconsolidation.py tests/test_ad567a_anchor_metadata.py tests/test_episodic_chromadb.py tests/test_episode_attribution.py tests/test_ad1123_bounded_federation_relay.py tests/test_ad1276_federation_denial_reaches_the_peer.py tests/test_federation.py tests/test_bf799_federation_carriage.py tests/test_ad730_4_directed_federated_vision_dm.py tests/test_ad731a_1c_auto_resolve.py tests/test_ad731a_1d_reference_only_federation_send.py tests/test_layer_boundaries.py tests/test_ad1184_ad_ledger.py -q -n 0 -p no:randomly
```

**How the set is built** (rule i): the new file; slice 1's file; the files that call `_episode_to_metadata`, `_metadata_to_episode`, `compute_episode_hash` or the back-fill map and assert on `source`, `source_type`, `confidence` or a hash (`test_ad871`, `test_memory_integrity`, `test_ad541b` (SIF and hashes), `test_ad567a` (the hash recomputed at `:424`), `test_episodic_chromadb`, `test_episode_attribution`); the three BF-938 files (the guard enumerates `Episode(` sites and reads the load expression; the recall gate parametrises over every `MemorySource` member at `:165`); the files that use the new label's literal `"unknown"` as a source value (Revision 3: `rg` over `tests/` and `src/` for the literal as a source value, section 17, A8, found one, `test_ad607_memory_security.py:195`, which used it as its unrecognised label); the federation files that send an `intent_request` or a `direct_message` through the bridge, and the file that freezes the AST hash of `_handle_intent_request` (`test_ad1123:1850`); the layer and ledger gates.

| File that counts or pins what this slice touches (rule i) | Changes? | Why |
|---|---|---|
| `test_bf938_episode_source_guard.py` | yes (Section 4) | its `_COMPUTED` key holds the load expression `episodic.py:4726` as `ast.unparse` text; test 1 fails on a stale key (`:199`) and test 2 on an unlisted expression (`:204-209`). The count `_MIN_SITES` (`:31`) is a floor and no `Episode(` call is added in `src` |
| `test_ad1123_bounded_federation_relay.py` | yes (Section 6) | `:1850-1851` freezes the AST hash of `_handle_intent_request`; any edit to that method changes it, by design |
| `test_memory_integrity.py` | yes (Section 5) | `:102-116` asserts the old default |
| `test_ad607_memory_security.py` | yes (`### Section 8`, Revision 3) | `:194-198` used `"unknown"` as an unrecognised label and asserted `unknown_source:`; with `MemorySource.UNKNOWN` the label is in `KNOWN_MEMORY_SOURCES` (`memory_security.py:73`) and the test failed in the broad gate. It moves to `"forged"` (the file's own stand-in, `:208`) and a test beside it pins that `"unknown"` passes |
| `test_ad1123_bounded_federation_relay.py:2058-2092` | no | reads `git diff --name-only` (the work tree against the index) and fails while `bridge.py` has an unstaged change; it passes once the section 4 paths are staged, and on the committed candidate the gate runs. Measured red in the oracle, where nothing is staged (section 19) |
| `test_bf938_ad607_recall_gate.py` | no | `:165` parametrises over `MemorySource`; the new member is in `KNOWN_MEMORY_SOURCES` (`memory_security.py:73`), so its new case passes |
| `test_ad871_provenance_envelope.py` | no | `:133-140` back-fill cases use named sources; `:211-225` reads metadata with no `source` key and asserts `source_type` and `confidence` only, which the load keeps as stored |
| `test_ad541b_reconsolidation.py:1191-1207` | no | SIF with `source: ""` and no `content_hash`: the empty branch adds no issue and no hash is checked |

**Preflight:** `d:/ProbOS/.venv/Scripts/python.exe scripts/run_test_gate.py --preflight-only --label bf-1043-s2`. What this slice can change, from the code:

| Check | Expected |
|---|---|
| import origin | unchanged: `episodic.py` already imports from `probos.types` (`:52-63`); `bridge.py` adds no import |
| config reference, config profiles, config facade | unchanged: no setting |
| AD ledger | green after `gen_ad_ledger.py` (P-T1, P-T2) |
| seam contracts | unchanged: no seam names a touched symbol (section 17, A6) |
| architecture fitness | no new module, class or store; one function added to `types.py` and four lines to `_handle_intent_request`. Recorded in section 19 if the oracle could not run it |
| store registry | unchanged (no store) |
| compile | green |

**B1, red on base** (the new test file against the base source): collection fails, because the file imports `normalize_episode_source`, which the base does not define. Section 19 records the run.

**Mutation table.** The plan of the campaign of record; section 19 runs it. Each mutant replaces one line in place (after normalising CRLF), with the file restored after each run. K1: `pytest tests/test_bf1043_s2_episode_source_default.py -q -n 0 -p no:randomly`. Run the unmutated baseline first. An anchor not found is INERT.

| # | File | Anchor | Mutant | Property | Killed by |
|---|---|---|---|---|---|
| T1 | types.py | `    if isinstance(source, str) and source.strip():` | `    if isinstance(source, str):` | an empty or blank `str` names no source | C1[empty, blank], C2, C4[empty, blank] |
| T2 | types.py | `    return MemorySource.UNKNOWN.value` | `    return "direct"` | **the label** | C1, C4 |
| T3 | types.py | `    "unknown": "agent_inference",  # BF-1043: no source was recorded (normalize_episode_source)` | `    "unknown": "observation",` | **the grade's type** | C1, C2[own-confidence], C3[unknown] |
| T4 | types.py | `    if not source_type and source == MemorySource.UNKNOWN.value:` | `    if False:` | **0.5, not 1.0** | C1, C3[unknown] |
| T5 | types.py | `    if not source_type and source == MemorySource.UNKNOWN.value:` | `    if source == MemorySource.UNKNOWN.value:` | a caller's `source_type` is kept | C2[own-source-type, both] |
| E1 | episodic.py | `        source_label = normalize_episode_source(ep.source)` | `        source_label = ep.source or "direct"` | the store normalises | C1 |
| E2 | episodic.py | `        normalized = replace(ep, timestamp=ts, duration_ms=dur, source=source_label, anchors=None)` | `        normalized = replace(ep, timestamp=ts, duration_ms=dur, source=ep.source or "direct", anchors=None)` | the stored hash is of the stored label | C1[empty, none] (for a truthy non-label, `compute_episode_hash` normalises it again, so those cases cannot see the mutant) |
| E3 | episodic.py | `            "source": source_label,` | `            "source": ep.source or "direct",` | the stored label | C1 |
| E4 | episodic.py | `            source_label, ep.source_type, ep.confidence` | `            ep.source or "direct", ep.source_type, ep.confidence` | the grade uses the label | C1, C2 |
| E5 | episodic.py | `        "source": normalize_episode_source(episode.source),` | `        "source": episode.source or "direct",` | the producer's episode hashes as stored | C1 |
| E6 | episodic.py | `            source=normalize_episode_source(metadata.get("source")),` | `            source=metadata.get("source", "direct"),` | **the read** | C4, C5 |
| B1 | bridge.py | `        if payload.get("intent") == "direct_message" and type(params) is dict:` | `        if False:` | **the stamp** | C6 |
| B2 | bridge.py | `            params = {**params, "from": f"federation:{message.source_node}"}` | `            params["from"] = f"federation:{message.source_node}"` | the peer's payload is not written | C6 |
| B3 | bridge.py | `        if payload.get("intent") == "direct_message" and type(params) is dict:` | `        if payload.get("intent") == "direct_message":` | params that are not a dict pass | C7[str-params, list-params] |
| B4 | bridge.py | `        if payload.get("intent") == "direct_message" and type(params) is dict:` | `        if type(params) is dict:` | other intents pass as sent | C7[other-intent] |

**Operation counts (rule f).** C5 asserts the read leaves the stored row equal to what was added (no key written). Section 19 counts the collection writes a verifying recall (`recall_weighted`) makes for a row with no `source` key, with and without a BF-103-style hash.

**Loops and reads (rule g).** No new loop and no new read: one call per store and one per load. Not measured at 4x for that reason.

**Wiring (rule d).** No new attach point: the store, the load and the bridge handler are existing methods called by their existing callers.

## 9. Phases (the orchestrator; checkpoint after each)

1. **Preconditions.** `git rev-parse HEAD`; `git diff --stat HEAD` shows only this contract. Each SEARCH of section 6 matches exactly once. A Glob for `tests/test_bf1043_s2*` returns nothing; a Grep for `normalize_episode_source|UNKNOWN = "unknown"` in `src` returns nothing.
2. **Apply.** Checkpoint: `pytest --collect-only -q tests/test_bf1043_s2_episode_source_default.py` lists the count of section 19.
3. **Focused command and preflight** (section 8). Stage the 8 code and test paths of section 4 first (`git add` by name; nothing is committed before review), so the AD-1123 worktree-diff guard reads a clean work tree; the three ledger tests stay red until phase 5.
4. **Mutation campaign** T1 to T5, E1 to E6, B1 to B4 (15 rows): section 19 is the campaign of record. Compare the LF-normalised sha256 of each file in its table; rerun only the rows naming a file that differs. Restore every file and confirm with `git diff --stat` that the tree matches the end of step 2.
5. **Trackers.** Substitute `YYYY-MM-DD` in P-T1 and P-T2; run `gen_ad_ledger.py`, then `--check`, then `git diff --check`.
6. **Stage** the section 4 paths by name. Checkpoint: `git diff --cached --stat` lists exactly 12 files (8 code and test; 4 trackers), none with more than 200 deletions.

## 10. Gate (main session only)

1. Merge main into the branch first, then regenerate the ledger pair (`gen_ad_ledger.py`, then `--check`).
2. Run the focused command on the frozen candidate.
3. Run `d:/ProbOS/.venv/Scripts/python.exe scripts/run_test_gate.py --preflight-only --label bf-1043-s2` and repair each cheap failure; then make both commits locally.
4. Read **Selected gate status** in `.github/agents/orchestrator.agent.md`. While it does not read `in effect from ...`, run `d:/ProbOS/.venv/Scripts/python.exe scripts/run_test_gate.py --label bf-1043-s2 --receipt logs/gates/bf-1043-s2.receipt.json` without `--workers`.
5. Before the merge into main, `d:/ProbOS/.venv/Scripts/python.exe scripts/nightly_status.py --check-merge`. Exit 3 means the PR waits.

Any change after the gate invalidates it.

## 11. Review (`git diff --cached`)

Brief the Diff Reviewer with properties to verify:
- `normalize_episode_source` returns its argument unchanged for a `str` with a non-whitespace character, and `"unknown"` otherwise; nothing else calls a new helper.
- A stored row with a non-empty `str` source reads as stored and hashes as at the base; only a row with no source key, or a stored value that names no source, reads differently.
- `_episode_to_metadata` uses one normalised label for the stored `source`, the hashed episode and the grading; `compute_episode_hash` gives the producer's episode the stored row's hash.
- `resolve_provenance` changes only for `source == "unknown"` with an empty `source_type`; a caller's `source_type` and a non-default confidence are kept.
- The bridge change: only `direct_message` with `dict` params; a copy; the peer's payload not written; the AD-1276 reply still sent; other keys unchanged.
- Every condition in a docstring, comment and tracker line is the check the code makes (rule a).
- `test_ad607_memory_security.py` (Revision 3): the re-labelled test keeps both assertions and uses a label outside `KNOWN_MEMORY_SOURCES`; the added test asserts `validate_provenance` returns `(True, "")` for `"unknown"`; no other line of the file changes.
- The consumers that must accept it: `EpisodicMemory.store`, `seed` and every recall path through `_metadata_to_episode`; the BF-207 heal paths; `validate_provenance` armed (the supported profile arms `enforce_provenance`) and its test file `test_ad607_memory_security.py`; `CognitiveAgent._store_action_episode`; `sif.check_memory_integrity`; the BF-938 guard; the frozen-hash test.

## 12. PR body

> BF-1043 slice 2 (`Refs #2072`). An episode whose source is not a `str`, or is empty or only whitespace, is stored and read as the new `MemorySource.UNKNOWN` ("unknown") and, with no `source_type`, graded `agent_inference` (confidence 1.0 becomes 0.5). A stored row with no source reads back as "unknown", its other fields as stored; no source is written to it (section 3 of the contract for such a row that also carries a content hash). A named source keeps its label and its grade. `normalize_episode_source` is the one rule (store, hash, load). On the generic federation intent path, a `direct_message` with dict params is delivered with `from` set to `federation:<node>`, as the directed path does, so a peer's `from: hxi` is recorded secondhand. Conditions: section 3 of `prompts/bf-1043-s2-episode-without-source-and-federation-sender.md` and the docstrings in `types.py`. Tests: `tests/test_bf1043_s2_episode_source_default.py` (new; real `EpisodicMemory`, the real bridge and hook); `test_memory_integrity` renames the test that pinned the old default; the BF-938 guard gains a census test; `test_ad607_memory_security` moves the test that used "unknown" as an unrecognised source to `forged` and adds one that AD-607b accepts "unknown"; the frozen hash of `_handle_intent_request` is updated with its history line. Review: <rounds and outcome>. Gate: `bf-1043-s2`, <full | selected, <n> targets | full fall-back: <reasons>>; receipt `logs/gates/bf-1043-s2.receipt.json`. #2072 waits for slice 1's live check after a restart.

## 13. What this does not change

- Labels outside `MemorySource` and their grade: the 13 allowlisted labels that `SOURCE_TO_SOURCE_TYPE` does not map, 7 of them written by an `Episode(` construction, among them `captain_chat` (section 3).
- The dataclass default `source="direct"` (`types.py:707`) and every producer that relies on it.
- `knowledge/store.py`'s copy and its default; `memory_security.py`; `cognitive_agent.py`, including the `"Captain says:"` framing of a non-group DM (`:11011-11014`, section 18); `sif.py`.
- The directed federation path (`_handle_direct_message_request`); `forward_intent`; other federated intents.
- Reflection, Ward Room and cross-agent recall tagging; the Captain's DMs; their tests.
- `config/system.yaml`, `ui/`, the event registry.

**What the Captain sees after the merge (question 4), read-only.** After a normal restart, nothing new in a usual session: no production path writes an episode with no source, and federation is off. A recall of a row stored before AD-541 shows `[unknown | ...]` where it showed `[direct | ...]`. To learn whether the vessel holds such rows, the Captain (or the orchestrator with his leave) counts, in a copy of the episodic store, the rows whose metadata has no `source` key and, of those, the rows with a `content_hash`: zero means this slice changes no recall on the vessel; a nonzero second count means the SIF memory check may report "content hash mismatch" for those rows until a recall path that verifies the hash with the collection reaches each one (with verification on; `recall_weighted`, `recall_for_agent`, `recent_for_agent`, `recall_by_anchor` and the paths through them) or the row falls in the startup sweep's newest 200; `recall`, `recall_by_intent` and `recent` read it as "unknown" and leave its hash as stored (section 3, "Rows already stored"). Slice 1's live check is unchanged.

## 14. Tracking

- `PROGRESS.md` (P-T1), `DECISIONS.md` (P-T2), the ledger pair (regenerated).
- `docs/development/roadmap.md`: no row (slice 1 added none; BF-1043 is #2072).
- #2072: after the merge, a comment states this slice's result; the issue waits for slice 1's live check (comment 7515207626).

## 15. Acceptance criteria

- The new cases pass and every focused file stays green.
- **#2072 acceptance line 2:** an episode with no source stores and loads as `agent_inference` (C1: store, row and read-back at 0.5; C4, C5: a stored row with no source reads "unknown").
- **#2072 acceptance line 3:** reflection, Ward Room and cross-agent recall tagging unchanged: their files in the focused command pass unchanged (`test_bf1043_dm_episode_source.py`, the BF-938 files); C3 holds the named labels.
- **Comment 7512225825, item 2:** a transported `hxi` (and `captain`, `hxi_profile`, the recipient's own type) is stored SECONDHAND with `trigger_agent` `federation:<node>` (C6); other intents and non-dict params pass as sent (C7).
- The preflight is green.
- T1 to T5, E1 to E6, B1 to B4 KILLED.
- No file outside section 4 changed.
- Verify all changes comply with the Engineering Principles in `.github/copilot-instructions.md`.

## 16. Verified Against Codebase (2026-12-18, origin/main `4bc70487`)

```
grep -n "class MemorySource\|^    source: \|SOURCE_TO_SOURCE_TYPE\|DEFAULT_SOURCE_TYPE\|def resolve_provenance" src/probos/types.py
  517: class MemorySource(str, Enum):
  707:     source: str = "direct"       # MemorySource value — how this episode was acquired
  776: SOURCE_TO_SOURCE_TYPE: dict[str, str] = {
  785: DEFAULT_SOURCE_TYPE: str = "observation"
  788: def resolve_provenance(source: str, source_type: str, confidence: float) -> tuple[str, float]:
  798:     resolved_type = source_type or SOURCE_TO_SOURCE_TYPE.get(source or "direct", DEFAULT_SOURCE_TYPE)
grep -n 'source or "direct"\|metadata.get("source", "direct")' src/probos/cognitive/episodic.py
  1105:         "source": episode.source or "direct",
  4486:         normalized = replace(ep, timestamp=ts, duration_ms=dur, source=ep.source or "direct", anchors=None)
  4491:             ep.source or "direct", ep.source_type, ep.confidence
  4504:             "source": ep.source or "direct",
  4726:             source=metadata.get("source", "direct"),
grep -n "source_type = metadata.get\|confidence = float(metadata.get" src/probos/cognitive/episodic.py
  4651:         source_type = metadata.get("source_type", "") or ""
  4653:             confidence = float(metadata.get("confidence", 1.0))
grep -n "meta\[\"content_hash\"\] = compute_episode_hash\|def sweep_hash_integrity\|max_episodes: int = 200\|if collection and metadata:" src/probos/cognitive/episodic.py
  562:                     meta["content_hash"] = compute_episode_hash(ep)
  988: async def sweep_hash_integrity(
  990:     max_episodes: int = 200,
  1188:         if collection and metadata:
grep -n "incoming_hash = compute_episode_hash\|existing_hash = compute_episode_hash" src/probos/cognitive/episodic.py
  2107:                 incoming_hash = compute_episode_hash(episode)[:12]
  2109:                     existing_hash = compute_episode_hash(existing_episode)[:12]
grep -n "score \*= _clamp01(episode.confidence)" src/probos/cognitive/episodic.py
  3495:             score *= _clamp01(episode.confidence) ** w_c
grep -n "recall_rerank_enabled: bool\|recall_rerank_weights" src/probos/config.py
  984:     recall_rerank_enabled: bool = False
  985:     recall_rerank_weights: dict[str, float] = Field(
grep -n "source = meta.get(\"source\"\|result = collection.get(include\|content hash mismatch" src/probos/sif.py
  364:             result = collection.get(include=["metadatas", "documents"], limit=10)
  370:                     source = meta.get("source", "")
  388:                             issues.append(f"Episode {doc_id[:8]} content hash mismatch")
grep -n "source = getattr(episode, \"source\", \"\") or \"\"\|KNOWN_MEMORY_SOURCES: frozenset" src/probos/cognitive/memory_security.py
  72: KNOWN_MEMORY_SOURCES: frozenset[str] = (
  129:     source = getattr(episode, "source", "") or ""
grep -n "def _handle_intent_request\|params=payload.get(\"params\"\|params\[\"from\"\] = f\"federation" src/probos/federation/bridge.py
  1652:     async def _handle_intent_request(self, message: FederationMessage) -> None:
  1682:             params=payload.get("params", {}),
  2010:         params["from"] = f"federation:{message.source_node}"
grep -n "_FIRST_HAND_DM_SENDERS: frozenset\|source in (\"hxi_profile\", \"captain\")\|_trigger_from = params.get\|trigger_agent=params.get\|params.get(\"from\") == \"hxi_profile\"\|_from = str(_params.get\|return f\"Captain says" src/probos/cognitive/cognitive_agent.py
  454: _FIRST_HAND_DM_SENDERS: frozenset[str] = frozenset({"hxi", "channel", "pacing_scheduler"})
  1139:         _from = str(_params.get("from", "") or "")
  7934:         if intent.intent == "direct_message" and intent.params.get("from") == "hxi_profile":
  10866:             source = mem.get("source", "direct")
  11014:             return f"Captain says: {text}"
  13135:         if intent.intent == "direct_message" and source in ("hxi_profile", "captain"):
  13180:             _trigger_from = params.get("from", "")
  13228:                     trigger_agent=params.get("from", ""),
grep -n "\"source\": getattr(ep, 'source', 'direct')\|ep.source == \"direct\"\|episode.source and episode.source != \"direct\"" src/probos
  cognitive/cognitive_agent.py:12499, proactive.py:2227, cognitive/retrieval_practice.py:232, cognitive/storage_gate.py:171
grep -n "store_episode(episode)\|source=\"direct\"" src/probos/runtime.py  (6351: source="direct", 6360: store_episode)
grep -n "source=data.get(\"source\", \"direct\")" src/probos/knowledge/store.py  (197)
grep -n "_handle_intent_request\")" tests/test_ad1123_bounded_federation_relay.py  (1850)
grep -n "def test_missing_source_defaults_to_direct" tests/test_memory_integrity.py  (102)
grep -n "metadata.get('source', 'direct')\|_MIN_SITES = 35" tests/test_bf938_episode_source_guard.py  (35, 31)
grep -n "@pytest.mark.parametrize(\"source\", \[member.value for member in MemorySource\])" tests/test_bf938_ad607_recall_gate.py  (165)
git ls-files --eol src/probos/types.py src/probos/cognitive/episodic.py src/probos/federation/bridge.py tests/test_memory_integrity.py tests/test_bf938_episode_source_guard.py tests/test_ad1123_bounded_federation_relay.py PROGRESS.md DECISIONS.md
  i/lf w/crlf for all eight
Revision 3 (same base):
grep -n "def test_validate_provenance_unknown_source_fails\|source=\"forged\"" tests/test_ad607_memory_security.py  (194, 208)
grep -n "enforce_provenance" config/profiles/supported.yaml config/system.yaml  (supported.yaml:31 true; system.yaml:967 false)
grep -n "correlation_cutoff: float = Field\|default=0.0" src/probos/config_models/crew.py  (165, 166; no profile sets it)
grep -n "validate_provenance(" src  (episodic.py:1602; memory_security.py:237, :298)
git ls-files --eol tests/test_ad607_memory_security.py  (i/lf w/crlf)
git diff --stat 4bc70487 59093b6a -- tests/test_ad607_memory_security.py src/probos/cognitive/memory_security.py  (empty)
```

## 17. Absence Verified (2026-12-18 at `4bc70487`)

| # | CLAIM | RUN | FOUND | HOLDS |
|---|---|---|---|---|
| A1 | no production `Episode(` writes an empty source | the BF-938 guard's AST census (`tests/test_bf938_episode_source_guard.py:154-216`), run in section 19, plus `rg -n 'source=(""|None)' src` | the guard passes at the base (every label in `KNOWN_MEMORY_SOURCES`, which has no `""`); `rg` finds no such keyword in `src` | yes |
| A2 | `Episode.source_type` is read only at store and load | `rg -n '\.source_type\b|\["source_type"\]|get\("source_type"' src` | `episodic.py:4491`, `:4651`; every other hit is a knowledge-graph edge or an activation event's own field (`edges.py`, `oracle_service.py`, `graph_snapshot.py`, `dispatcher.py`) | yes |
| A3 | stored episode confidence is read only by the composite rerank | `rg -n '(ep|episode|e)\.confidence\b' src` | `episodic.py:3495`, `:4491`; the rest are votes, responses, templates and edges | yes |
| A4 | `ui/` branches on no source value | `rg -n 'secondhand|"reflection"' ui/src` | none | yes |
| A5 | nothing reads `federation_source_node`, `federation_message_id` or `session` from a generic-path delivery | `rg -n 'federation_source_node|federation_message_id' src` | set at `bridge.py:2011-2012` (directed path); readers belong to the directed path's reply (not re-enumerated here: the generic path never sets them, at the base or after) | yes, scoped: this slice adds none of them |
| A6 | no seam contract or script names a touched symbol | `rg -n '_handle_intent_request|resolve_provenance|_episode_to_metadata|MemorySource|SOURCE_TO_SOURCE_TYPE' scripts config docs/development` | `roadmap-era-5-completed.md`, `gate-flake-record.json` only (history and a flake record) | yes |
| A7 | no other test pins the load expression or the bridge method by text or hash | `rg -n "'(_episode_to_metadata|_metadata_to_episode|resolve_provenance|compute_episode_hash|_handle_intent_request|MemorySource)'" tests` | `test_ad1123:1850`, `test_bf938_episode_source_guard.py:35`, `:82`, and a monkeypatch in `test_ad1340_s1_erasure.py:944` (replaces the method; reads no text) | yes |
| A8 (Revision 3) | no other test or source line uses the new label's literal `"unknown"` as a source value, or pins the set it joins | Grep over `tests/` and over `src/` for `source\w*["']?\s*(=\|==\|!=\|:\|,)\s*["']unknown["']\|unknown_source`; Grep over `tests/` for `len\(MemorySource\)\|list\(MemorySource\)\|MemorySource\(["']\|len\(SOURCE_TO_SOURCE_TYPE\|len\(KNOWN_MEMORY_SOURCES`; Grep over `src` and the repo for `sanitize_inbound_episode\|aggregate_inbound_episodes` | `tests/`: `test_ad607_memory_security.py:194-198` (the one Episode source; `### Section 8`) and `:208` (`forged`); every other hit is another field named `*source` (`token_source`, `knowledge_source`, `source_channel`, a convergence record's `source` in `test_ad915:65`), a test id or a test name. `src/`: `memory_security.py:122`, `:131` (the reason text), `social_memory.py:151` (a reader's fallback), and other fields (`source_callsign`, `knowledge_source`, `primary_source`, `source_pathway`, a chain's `source`). The set-size Grep: none. `sanitize_inbound_episode` and `aggregate_inbound_episodes`: defined in `memory_security.py`, called only from tests and prompts. The broad gate (62,761 tests) failed on that one test only | yes |

## 18. Prior Art and Blind Spots (date used: 2026-12-18)

**Internal.** `docs/research/crew-belief-consistency.md` §6 (the source of #2072) names the sleeper effect: content kept, source lost (Johnson, Hashtroudi and Lindsay 1993). An "unknown" label is the honest record of a lost source: the source-monitoring account treats an unattributed memory as weaker evidence, not as perception. AD-541 (MemorySource), AD-871 (graded envelope, "store raw, never derived"), AD-607b (provenance allowlist) and BF-938 (the producer census) are the mechanisms reused here. Slice 1's decision (DECISIONS, BF-1043) is followed, not re-decided.

**External.** Bounded: this is ProbOS plumbing (a default label in its own store) with no outside implementation to adopt. W3C PROV-O models an entity whose generating activity is unrecorded by omitting the `wasGeneratedBy` relation rather than asserting one; that matches recording "unknown" instead of `direct`. Not searched further. `docs/research/reference-projects.md` was not consulted for overdue rows in this call (considered, deferred).

**Blind spots, named.**
1. **A peer's DM is framed to the agent as "Captain says:".** `_format_direct_message_trigger` (`cognitive_agent.py:11011-11014`) frames every non-group `direct_message` as the Captain's, whatever `from` holds, on both federation paths. The stored episode is now secondhand; the prompt still says Captain. For the wave's follow-up checklist (with the Yeoman broadcast and the channel identity notes), not this slice.
2. **Rows with no source and a hash** may make the SIF check report a mismatch until a verifying recall or the startup sweep rewrites the hash; the other recall paths leave it as stored (section 3); count first (section 13).
3. **An enum member as a source.** `MemorySource` is a `str` enum; the back-fill lookup `SOURCE_TO_SOURCE_TYPE.get(source)` and `normalize_episode_source` receive members from producers that pass them (`dreaming.py:3198`). Section 19 measures what a member gives (C3's `reflection-member` case).
4. **Other federated intents keep the peer's `from`.** For a non-DM intent the hook marks any `from` other than the agent's own ids secondhand already; a peer naming the agent itself gets DIRECT. Considered, deferred (one line on the follow-up checklist).

**What #2075 (AD-1427) needs from this slice (question 5).** Its retraction rule needs "a cited source": with this slice an episode whose source was never recorded carries `source == "unknown"` at store and at read, so AD-1427 can treat `unknown` as "no cited source" and tell it apart from `direct` and `secondhand` by the label alone, through `normalize_episode_source` for any value it reads. It should read `source`, not `source_type`: a row stored before AD-871 reads `source_type` `""` (section 3). Labels outside `MemorySource` (`captain_chat` and the others) are still graded `observation`; if AD-1427 needs a grade for them, that is a decision per label, not something this slice provides.

## 19. Oracle (executed results, 2026-12-18)

**Tree.** `G:\tmp\arch-oracle-2072s2`, detached at origin/main `4bc70487` and clean before the run (the orchestrator's statement; the bridge does not allow `git -C <oracle>`, so this call did not re-check it). Interpreter `d:/ProbOS/.venv/Scripts/pytest.exe` with `-o pythonpath=G:/tmp/arch-oracle-2072s2/src -o addopts= -n 0 -q -p no:cacheprovider --rootdir G:/tmp/arch-oracle-2072s2`, one process at a time beside another lane's gate. Probe P0 printed `probos` imported from `G:\tmp\arch-oracle-2072s2\src\probos\__init__.py`; the base runs (B1, the base probe), pointed at this worktree's `src`, imported from `D:\ProbOS-worktrees\draft-2072-s2\src\probos\__init__.py`.

**Application.** Probe `G:\tmp\arch-probe-2072s2\test_probe_apply.py` parsed this contract's fenced blocks and applied them with an exact-match replace that refuses a SEARCH found zero or several times, after LF normalising, writing each file back with its own line endings. **All 17 SEARCHes matched exactly once**; every REPLACE read back once; the new test file equals its block (339 lines). The base AST hash of `_handle_intent_request` was `5d10e4c9...0c60b5`, equal to the pin at `test_ad1123:1851`; after Section 3 it is `f5fd2ebc096668a38efd99a6416c79b3ed294af00dc89c66de13d336e4393fcf`, now written into Section 6. After the corrections of Revision 1, `test_probe_readback.py` confirmed again that all 17 REPLACEs read back once and the new file equals its block. Line counts (difflib on each pair): `types.py` +23 -3, `episodic.py` +11 -5, `bridge.py` +6 -1, the guard +14 -3, `test_memory_integrity.py` +5 -2, `test_ad1123` +8 -1, `PROGRESS.md` +5, `DECISIONS.md` +6.

**Campaign of record.** Base tree `4bc70487` plus the application above. LF-normalised sha256 (a Builder file that differs reruns the rows naming it):

| File | sha256 | Rows |
|---|---|---|
| `src/probos/types.py` | `d39d2b91d8b72af5deb2e5e936f44b34f5e40f9f8ede6fd8e0457b7f5ed1e781` | T1 to T5 |
| `src/probos/cognitive/episodic.py` | `ed2fd81a50424f77429c1a37edfff2f2e20073289a210e77cda4a18ce9dd21fb` (E1 to E6 rerun on it, `mutants3.txt`: Revision 1, item 7) | E1 to E6 |
| `src/probos/federation/bridge.py` | `7fecc2cd8506d3ffed3feca5a8cd702a721905961072f7a2f009fb18f90ec2de` | B1 to B4 |
| `tests/test_bf1043_s2_episode_source_default.py` | `df0886a7ce0eed6e8cd2587652846acd8d47ed0a1d383eef766c35f50d473dfc` | all |

**Results.**

| Run | Result |
|---|---|
| New file | **33 passed** (7 functions: C1 5, C2 3, C3 7, C4 4, C5 1, C6 10, C7 3), 14.2 s on the first run, 8.3 s inside the campaign; the process exited by itself |
| B1: new file against the base `src` | 1 error at collection: `ImportError: cannot import name 'normalize_episode_source' from 'probos.types'` |
| Focused command, part 1 (the new file to `test_episode_attribution.py`, 11 files) | **213 passed in 21.59 s** |
| Focused command, part 2 (`test_ad1123` to `test_ad1184`, 9 files) | **544 passed, 4 failed in 89.59 s.** The 4, each expected here: `test_ad1123::test_federation_relay_contract_has_no_unrelated_worktree_diff` (it reads `git diff --name-only`, and the oracle's `bridge.py` is changed and not staged: section 8), and the three ledger tests of `test_ad1184` (`open-ads-report.md` stale after P-T1 and P-T2; phase 5 regenerates it). The frozen-hash test of `test_ad1123` passed with the new hash |
| P3 text scans (`test_probe_measure.py`): the 79 added lines of the 8 edited files, the new test file, the PR body and the 3 commit texts against fix, clos, resolv; the tracker lines, the PR body and the commit texts against the ledger's status words (`gen_ad_ledger.py:126-132`) | **no hit**, run again on the final texts after Revision 1 |

**Probes** (`test_probe_measure.py`, `test_probe_base.py`).

| Probe | Result |
|---|---|
| P1, census (question 1) | the BF-938 guard's enumeration at this tree: **41 `Episode(` sites**: 21 literal, 8 `MemorySource` member, 6 default (the dataclass's `"direct"`), 3 computed copies, 2 `**payload`, 1 local. Labels written: `action_dispatch`, `captain_chat`, `crew_collaboration`, `direct`, `group_chat_fanout`, `multi_agent_chat`, `qualification_test`, `reflection`, `secondhand`, `wardroom_import`. **Sites with an empty or blank label: none.** `SOURCE_TO_SOURCE_TYPE.get(MemorySource.REFLECTION)` gives `'reflection'` and the member hashes as its `str` value (blind spot 3: a member grades as its value) |
| P2, a row with no `source` key and a hash over `"direct"` (the BF-103 case of section 3) | SIF before: **passed=False, "Episode bf1043-s content hash mismatch"**. Path 1: one `recall_weighted` returned it with source `unknown` and rewrote its hash (`_hash_v` 2; the new hash equals the read-back episode's; no `source` key added); SIF after: passed. Path 2: `sweep_hash_integrity` healed 1, same row state; SIF after: passed |
| P4, stored grade (candidate) | `""`, `None`, `"   "`, `7`, `b"direct"`, `"unknown"` -> `("unknown", "agent_inference", 0.5)`; `"direct"` -> `("direct", "observation", 1.0)`; `"secondhand"` -> `("secondhand", "agent_inference", 1.0)`; the `REFLECTION` member -> `(member, "reflection", 1.0)`; `"captain_chat"` -> `("captain_chat", "observation", 1.0)`. 10,000 metadata builds of a source-less episode: 0.28 s |
| Base grade (the base probe) | `""`, `None` -> `("direct", "observation", 1.0)`; `"   "` -> `("   ", "observation", 1.0)`; the named labels as P4; a row with no `source` key reads `'direct'` |
| Base federation, each transported sender through the real bridge and hook (question 3) | delivered `from` = the peer's text in every case; one `intent_response` each. Stored: `hxi`, `channel`, `pacing_scheduler`, `counselor` (the recipient's own type), `""`, absent -> one `("direct", "observation", 1.0)` episode with `trigger_agent` the peer's text (`""` for absent); `captain`, `hxi_profile` -> **no episode**; `yeoman` -> `("secondhand", "agent_inference", 0.5)`. With the change, C6 gives `("secondhand", "agent_inference", 0.5)` and `trigger_agent` `federation:node-b` for all ten senders |

**Mutation campaign** (`test_probe_mutants.py`; each row one line, a child `pytest` of the new file bounded to 60 s, the file restored and its LF hash rechecked after each run). Unmutated baseline: 33 passed. The campaign ran twice; the second run, on the final test file (Revision 1 renamed C5's function), is the record. Results file `G:\tmp\arch-probe-2072s2\mutants2.txt`.

| # | Result | Killing cases | Child run |
|---|---|---|---|
| T1 | KILLED | C1[empty, blank], C2[all 3], C4[empty, blank] | 12.1 s |
| T2 | KILLED | C1[all 5], C2[all 3], C4[all 4], C5 | 14.3 s |
| T3 | KILLED | C1[all 5], C2[own-confidence], C3[unknown] | 12.6 s |
| T4 | KILLED | C1[all 5], C3[unknown] | 11.4 s |
| T5 | KILLED | C2[own-source-type, both] | 12.5 s |
| E1 | KILLED | C1[all 5], C2[all 3] | 10.8 s |
| E2 | KILLED | C1[empty, none] | 11.3 s |
| E3 | KILLED | C1[all 5], C2[all 3] | 12.0 s |
| E4 | KILLED | C1[all 5], C2[own-confidence] | 11.0 s |
| E5 | KILLED | C1[all 5] | 15.1 s |
| E6 | KILLED | C4[all 4], C5 | 13.3 s |
| B1 | KILLED | C6[all 10] | 10.6 s |
| B2 | KILLED | C6[all 10] | 13.7 s |
| B3 | KILLED | C7[str-params, list-params] | 11.2 s |
| B4 | KILLED | C7[other-intent] | 13.1 s |

15 of 15 KILLED; none SURVIVED, INERT or timed out. Every anchor matched exactly once, every child exited by itself, and after each row the file's LF hash equalled the table above. **A Builder whose files match the hashes above does not rerun the campaign.**

**Decisions measured, not assumed.**
- *Census.* No production `Episode(` site writes an empty label (P1). The slice reaches stored rows with no `source` key and callers outside that census.
- *Label and grade.* Every input of section 3's table stores as stated (P4, C1 to C3); the base stored `""` and `None` as `direct` and kept a blank label (base probe).
- *Rows already stored.* A row with no key and a BF-103 hash makes SIF report a mismatch until a recall path that verifies the hash with the collection (P2 ran `recall_weighted`; section 3 names the others, with verification on) or the startup sweep rewrites the hash; neither adds a `source` (P2). `recall`, `recall_by_intent` and `recent` leave the hash as stored (section 3; the review's real-Chroma probe, Revision 2). A row with no key and no hash is read without any write (C5).
- *Federation readers.* Before: `captain` and `hxi_profile` stored nothing, four senders were first-hand. After: all ten are secondhand under `federation:node-b` (base probe, C6).

**Not run here** (the bridge allows only `pytest.exe` and `scripts/ad_ceiling.py` among interpreters): the preflight (`run_test_gate.py --preflight-only`, so the architecture-fitness row of section 8 is from the code, not run), `gen_ad_ledger.py` and its `--check`, `git diff --check`, `git diff --stat` on the oracle (the line counts above come from the probe's difflib arithmetic), and staging the oracle to show the worktree-diff guard green (the guard's text and the measured red are the evidence). The orchestrator runs them in phases 2, 3 and 5.

## Revision 1, 2026-12-18 (after the oracle run of section 19; the decisions are the Architect's)

1. **A test of `test_ad1123` reads the work tree diff.** `test_federation_relay_contract_has_no_unrelated_worktree_diff` (`:2058-2092`) fails while `bridge.py` has an unstaged change; the draft had not listed it. Added: a row in section 8's rule-i table, an exception in section 5's hard stops, and phase 3 now stages the 7 code and test paths before the focused command. No code changes.
2. **The PR body and P-T2 claimed the read writes nothing.** P2 shows that a row with no `source` key and a BF-103 hash gets its hash rewritten by the existing heal path on its first verifying recall (P2 ran `recall_weighted`; Revision 2 names which recall paths verify). The PR body now says no source is written and points to section 3; P-T2 says "without writing a source". C5's function is renamed `test_a_stored_row_with_no_source_or_hash_is_recalled_as_unknown_and_left_as_stored`, so its name states its scenario (no hash). The rename is the only change to the test file; the campaign ran again on it (section 19).
3. **C7 called `.copy()` on a `str`** in the first draft; it compares to `params` directly (corrected before the first oracle run).
4. **Killers recorded as measured.** T1 is also killed by C1[empty] and C2 (both build an episode with source `""`); E2 only by C1[empty, none], because `compute_episode_hash` normalises a truthy non-label again. Section 8's table now says so.
5. **Size and counts measured:** production +40 -9, tests +366 -6, 33 cases in 7 functions (header).
6. **Blind spot 3 answered:** a `MemorySource` member grades as its value (P1, C3[reflection-member]).
7. **Two sentences were stronger than the code (rule a).** The load comment of Section 2e said `source_type` and confidence "read as stored"; the reader above it degrades malformed values to defaults (`episodic.py:4651-4655`), so it now says they "are read above, as before". P-T1 said no source-less row "is written by a production path"; P1 proves it only for `Episode(` constructions, so it now says that. The comment change altered `episodic.py`'s hash; E1 to E6 ran again on it (all six KILLED with the same killers, `G:\tmp\arch-probe-2072s2\mutants3.txt`), the read-back probe passed again, and the text scan ran again with no hit. The two focused runs of section 19 predate this comment-only change; the build's focused run covers the final text.

## Revision 2, 2026-12-18 (after review round 1; the decisions are the Architect's)

1. **Only some recalls rewrite a stored row's hash.** Sections 3, 8 (operation counts), 13, 18 (blind spot 2), 19 and Revision 1, item 2 said a recall heals a row with no `source` key and a BF-103 hash. Verified at `4bc70487` by grep and reading: `_verify_episode_hash` stores the recomputed hash only when given the collection (`episodic.py:1188-1197`); it is called with `self._collection`, each time under `if self._verify_on_recall:` (the `verify_content_hash` argument, default True, `:1408`, `:1461`, `config.py:859`), from `recall_for_agent_with_confidence` (`:4108-4110`), `recent_for_agent` (`:4282-4284`), `recall_for_agent_scored` (`:4845-4847`) and `recall_by_anchor` (`:5334-5336`, `:5383-5385`); `recall_for_agent` (`:4016`), `recall_weighted` (`:4999`), `recall_valid_at` (`:5209`) and `recall_by_anchor_scored` (`:3880`) reach them. `recall` (`:3554`) and `recall_with_control` (`:3767`, `:3776`) go through `recall_with_confidence`, which has no such call, nor do `recall_by_intent` and `recent` (the grep's call sites list none in `recall_with_confidence`, `:3559-3742`, or in `recall_by_intent` and `recent`, `:4295-4783`). The startup sweep runs only with `verify_content_hash` on and migrations not skipped (`startup/cognitive_services.py:550`). The review's real-Chroma probe agrees: `recall`, `recall_by_intent` and `recent` returned "unknown" and left the hash; `recall_weighted` and the sweep rewrote it (P2). Each sentence now names the verifying paths, says "with verification on", and says the other paths leave the hash as stored; section 3 says who still sees the SIF mismatch (a row no verifying recall reaches, outside the sweep's newest 200).
2. **The count of labels outside the map.** Section 3 said 14 and section 13 said `captain_chat` "and the 13 others". Verified by reading `cognitive/memory_security.py:58-74` and `types.py:776-782`: `KNOWN_MEMORY_SOURCES` has 18 labels at the base; 13 of them are not keys of `SOURCE_TO_SOURCE_TYPE`; P1's census of `Episode(` constructions writes 7 of those 13 (the 7 of `_PRODUCTION_EPISODE_SOURCES`), and the other 6 (the AD-607 original labels other than `direct`) appear in none of P1's written labels. Both sentences now name the two counts; `captain_chat` is still not regraded.

P-T1, P-T2 and section 12 carry neither a count nor a statement about which recall rewrites a hash, so no block changed; the code, the tests and the trackers are unchanged, and no hash in section 19 moves.

## Revision 3, 2026-12-18 (after the broad gate went red on one test; the decisions are the Architect's)

1. **The red test pinned the old label, not a defect.** The gate (62,761 tests, 4 workers) failed on `test_ad607_memory_security.py::TestProvenanceIntegrity::test_validate_provenance_unknown_source_fails` only: it used the literal `"unknown"` as its unrecognised label, and section 3 makes `"unknown"` a `MemorySource` value, so `KNOWN_MEMORY_SOURCES` (`memory_security.py:72-74`) holds it and `validate_provenance` (`:119-144`, unchanged) returns `(True, "")`.
2. **What an armed AD-607b check does, before and after** (the recall gate, `episodic.py:1602-1609`; the supported profile arms `enforce_provenance`, `config/profiles/supported.yaml:31`; no profile sets `correlation_cutoff`, default 0.0, `config_models/crew.py:165-166`, so the correlation rule judges nothing):
   - a stored row with no `source` key: before read `direct`, kept; after read `unknown`, kept;
   - an episode stored with source `""` or `None`: before stored `direct`, kept; after stored `unknown`, kept. Stored with a blank string or an integer source: before stored as given, read back outside the set, reported `unknown_source:` and dropped; after stored `unknown`, kept. Stored with a `bytes` source: before the store raised `TypeError` (the value is not JSON serializable) and wrote no row; after stored `unknown`, kept. An in-memory episode passed to `validate_provenance` with `""` or `None`: `unknown_source:` before and after;
   - an episode whose source is `"unknown"`: before reported and dropped; after kept, with no `MEMORY_PROVENANCE_GAP` event;
   - any other label outside the set: unchanged, reported and dropped.
   With a cutoff above 0.0 (none configured), an empty-source episode stored after it was `direct` and judged by AD-1360 before, and is `unknown` and not judged after; no `Episode(` construction writes an empty source (A1).
3. **Not a weakening of a security control (the Captain condition is not met).** The control's rule is unchanged: a label outside the allowlist is reported and, when armed, dropped. The allowlist gains one value by its existing construction (every `MemorySource` value, `:73`), a label ProbOS itself now writes; left out, the armed check would drop every row this slice labels `unknown`, including the rows with no `source` key that it keeps today. No production flow loses a protection: no `Episode(` construction writes `"unknown"`, a blank or a non-`str` source (A1, A8), and `sanitize_inbound_episode`, the federation gate that would have rejected `"unknown"`, has no production caller (A8). A writer outside the census that could store `"unknown"` could store `direct`, accepted and graded 1.0; `"unknown"` is graded 0.5. This repeats section 3's decision (the reader table's AD-607b row), which review round 2 passed. What would change it: a production writer of a blank or non-`str` source, a production caller of `sanitize_inbound_episode`, or a Captain decision that an armed check drop `"unknown"` rows.
4. **The repair** is the block `### Section 8` (inside section 6, before Section 7): the test moves to `"forged"`, the file's own stand-in at `:208` (not `mystery_label`, so the file keeps one stand-in for a forged label), keeps both assertions, and a test beside it asserts `validate_provenance(make_episode(source="unknown")) == (True, "")`. Code blocks 1 to 15 and the new test file are byte for byte as before; no row of the mutation campaign names the edited file, so section 19's hashes stand.
5. **What the first census missed, and the rule.** Section 8's set and section 17 looked for tests that assert on `source`, `source_type`, `confidence` or a hash through the store, the load and the hash; neither looked for the new label's literal used as a value elsewhere. Rule for the next contract that adds an enum value or a label: Grep `tests/` and `src/` for the literal as a value (and for pins of the size of the set it joins), and put each hit in the focused command or the rule-i table. A8 is that enumeration here: one hit.
6. **Edits:** the header's Tests line; section 4 (8 code and test paths; 12 files staged); section 5 (a may line for the file, and "the four edited test files" in the hard stops); `### Section 8`; section 8 (the focused command, "How the set is built", a rule-i row); section 9 (phase 3: 8 paths; phase 6: 12 files, 8 and 4); section 11 (one property, one consumer); section 12 (one clause); P-T1 (the Tests line); P-T2 (one bullet, **AD-607b**); section 16 (six greps); section 17 (A8). Blocks: 16 code and test blocks (was 15) and 2 tracker blocks, 18 SEARCHes; 8 code and test paths (was 7).
7. **Oracle run for Revision 3.** `### Section 8` applied to `G:\tmp\arch-oracle-2072s2` (single match); `test_ad607_memory_security.py`, the new file and the three BF-938 files: **150 passed in 23.25 s**. The same `test_ad607_memory_security.py` against the base `src` (this worktree): **78 passed, 1 failed**, the added test (`(False, 'unknown_source:unknown')`), so the new pin is red on the base and the re-labelled test passes on both. Not run: a hash of the edited oracle file and the preflight (the bridge allows no hashing and no `python.exe`).
