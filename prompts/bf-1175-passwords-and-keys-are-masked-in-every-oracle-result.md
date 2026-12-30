# BF-1175: passwords and keys are masked in every Oracle result

**Drafted by:** `claude-architect` (Claude Code, Opus 5.6), 2026-12-30
**Revised by:** `claude-architect` (Claude Code, Opus 5.6), 2026-12-30 (round 1 of the review: six findings repaired; round 2: two repaired, one recorded; 2.2 and 2.3 say how; round 3: contract text and one T-1 case repaired, nothing under `src/`: the opening paragraphs of sections 8 and 9, what is said of the startup window, the masker's 8-character floor, the register of the follow-ups, and the case that M30 did not turn red; round 4: the masker's floor and forms in the two tracker texts, the order of the texts in section 5, and the campaign of record in section 6)
**Status:** I ran no test and imported nothing: every line number and every expected result below comes from reading. Section 4 is the orchestrator's to run. **Owning issue:** #2313 (epic #2310). **This is its second and last slice: it meets the third "Done when" line, with the reach that 2.1 states, and #2313 ends with it (section 9).**
**Dependencies:** the first slice (BF-1169, merged in pull request #2334). Nothing is needed from the batch AD-1438 + BF-1174. **Base:** commit `106281711769465e0033e86eccac849bb46714f6` (`origin/main`), tree `1aa24c1d23f04f9d14f9d1e707c310fb2cd6b63a`. Its `src/`, `tests/`, `scripts/` and `config/` equal those of tree `6b33df275c01e1a0cedeff686e4c372d7f1a9ca0`, which I read first (`git diff --stat` between the two is empty there). SEARCH texts anchor on text; `:N` is a reading aid.
**Number:** BF-1175, given by the orchestrator (claimed on #2173). A defect and not a feature: the epic's settled rule is that passwords and keys stay masked for everyone, the masker exists (AD-1337), and the Oracle does not use it.
**Kind:** six source files, one new test file, no setting. **Size:** 19 edit blocks in `src/`, 2 tracker blocks, 1 new file of 28 test functions (47 cases).

Design: holds: every way out of the Oracle starts at the return of `query()` (2.1), so one pass there covers them all, with the masker that the other seams use. The findings of both rounds are about how that pass checks itself and what it does without a masker, not about where it stands: one reading of all that a result shows, before and after masking, replaces the three separate checks, and both repairs of round 2 are a line in it. The one thing that pass cannot see, a value that a store had cut in two, gets its own rule in the same masker.

**Captain's standing rules (2026-12-22), for every command in this item:** never pipe long inline Python through PowerShell (a script is a file, run as a file); a command that fails with "Access is denied (os error 5)" before it starts is reported as a possible Defender block, not reworded, and Defender settings are never changed.

## 1. Problem

An Oracle result can hold a password or a key that someone once wrote into a memory, a record or a graph fact. The Oracle hands it on as stored. A crew member who asks through the `oracle_query` tool is covered, because the tool executor masks what tools return. The text that is put into a crew member's prompt before a reply, the lookups inside a reasoning chain, the direct-message lookup, `GET /oracle` and the shared rows of `/search` are not.

## 2. Decisions

### 2.1 Is the premise true, and how far does it reach

Yes. `cognitive/oracle_service.py` holds no masking of any kind (section 14).

**The ways out.** All of them read the list that `query()` returns at `:835`.

| Way out | Where | Masked on the base |
|---|---|---|
| Prompt text before a reply (recall tier ORACLE, and graph facts for the tiers below) | `cognitive/cognitive_agent.py:12575`, `:12607` through `query_formatted()` | no; `:12585` also writes the first 200 characters to the debug log |
| A chain's `oracle_lookup` and `oracle_refs` | `cognitive/sub_tasks/query.py:276`, `:348` | no (its neighbor `ward_room_lookup` does, `:453`) |
| The reference cache of `query_refs()` | `cognitive/oracle_service.py:969` | no |
| The direct-message lookup | `cognitive/dm_targeted_lookup.py:214` | no; it prints each result with `repr()` (`:274`), metadata included |
| The commons text of a crew member's subtask | `cognitive/crew_executor.py:1812` | no seam found on it |
| The `oracle_query` tool | `cognitive/provenance.py:236`, `tools/oracle_query_tool.py:355` | yes, by the executor (`tools/executor.py:816-817`), except half of a value that a cut left |
| `GET /oracle` | `routers/system.py:747-755`, content and metadata | no |
| `/search`, shared rows | `experience/commands/commands_knowledge.py:125` | no; the memories it adds itself are masked (`:74-79`) |
| Two agents' searches | `agents/introspect.py:846`, `agents/utility/organizer_agents.py:201` | not at the source |

`self_mod_manager.py:151`, `routers/chat.py:1627` and `startup/finalize.py:1992`, `:5813` hold the Oracle for other work and run no query. The HXI, `scripts/` and `config/` call none of these.

**What a result can hold.** `content`, `provenance`, `match_reason` and `metadata`. Free text that people and crew wrote, which can carry a stored value: memories (`:1107`), records and their frontmatter (`:1211-1215`, `:1268-1274`), operational episodes (`:1296`), archive entries (`:1324`), the semantic index, events included (`:1378-1383`), and graph nodes, which also stand in the metadata (`:1525-1535`, `:1694-1704`). Ship health holds names and numbers; it is masked with the rest.

**What the masker can catch** (`security/secret_masking.py:1-24`, `:139-166`). Values that ProbOS holds at that moment: the credential store, values registered for one session, environment variables with a secret's name, and the API keys in the running configuration. It finds them as written, JSON-escaped, URL-encoded and in base64.

**What it cannot catch**, and what no text of this change may promise:

- a password that ProbOS does not hold, such as one that somebody typed into a chat. There are no patterns for "looks like a key";
- an old value after it was changed or released;
- a value shorter than 8 characters, in another encoding, in another letter case, or with a line break inside it;
- a GitHub token that only the `gh` tool knows, after startup, until the masker has read it.

So the third "Done when" line reads, after this change: every password and key of 8 characters or more **that ProbOS holds**, in the forms the masker knows, is masked in every Oracle result. That is what "stay masked" means at every other seam.

**Before the masker exists (round 2, finding 1).** Startup builds the Oracle early (`runtime.py:3108`) and the masker late (`startup/finalize.py:6302`). A query can come in between. By reading:

- With JetStream, the Ward Room's consumer is there from `finalize.py:6092`, and each agent's from `:6272`. A notice reaches the agent's queue (`mesh/intent.py:811-818`, `cognitive/queue.py:365`), and the agent's recall asks the Oracle (`cognitive_agent.py:8061`, `:12575`, `:12607`). Without NATS the router is bound at `finalize.py:6075` and the same queue takes the notice.
- Nothing on that path asks whether startup has ended. What it does ask: is the bus shut, is it a duplicate, may the intent pass (`authorize_intent`), is the agent's circuit breaker open.
- What narrows it: startup deletes each stream and makes it anew (`startup/nats.py:58-75`, `mesh/nats_bus.py:1140-1187`), so the messages of an earlier run are gone where the stream was really deleted. A deletion that fails is only logged, and startup goes on to make the stream (`mesh/nats_bus.py:1180`, `:1212-1226`); whether messages of an earlier run are then delivered was not checked. Otherwise the post must be made during this start. The proactive loop, which runs its first cycle at once from `finalize.py:4874` (`proactive.py:1261-1263`), can make one. Its own turns do not reach the Oracle by recall (`cognitive_agent.py:12194`) or by a chain lookup (the chain's executor is given at `finalize.py:6504`, after the masker).

So the window is real. How long it lasts and how often a query falls into it were not measured, and the repair rests on neither. Choice 7 says what the Oracle does in it.

**Stores that cut before the Oracle sees the text.** A value that such a cut splits matches nothing.

| Store | Cut | Handled by |
|---|---|---|
| Records, keyword search | first 200 characters of the body (`knowledge/records_store.py:628`) | the cut rule (2.2, choice 2) |
| Records, semantic index | the same width, cut when the record is indexed (`knowledge/semantic.py:473`) | the same |
| A designed agent's index row | first 200 characters of its source, at the end of the row (`knowledge/semantic.py:282`, `:642`, `routers/chat.py:1636`) | the same |
| The record document at 4,000 characters (`knowledge/semantic.py:444`) | shown only when the body is empty (`oracle_service.py:1257`), so never cut | nothing needed |
| Frontmatter sidecar (`knowledge/semantic.py:448-454`) | dropped whole, not cut | nothing needed |
| Memories, operational episodes, archive | not cut by the store | nothing needed |

### 2.2 The repair

**Settled in the consult; the code agrees:** the pass stands at the end of `query()`, after graph expansion has read the stored text and after the access policy; the labels travel with the result; the masker comes through a getter, because it is built late (`startup/finalize.py:1039`).

**Choice 1: what is masked in a result.** Ranked:

1. **Chosen: everything it shows**, content, provenance, reason and metadata, with `SecretMasker.mask_text` and `mask_result`. `GET /oracle` and the direct-message lookup show the metadata.
2. The content alone. Smaller, and wrong for both of those.
3. Each caller masks what it renders. Nine places, and the next caller forgets.

**Choice 1a: how the pass knows that nothing is left (round 1, findings 1 and 2).** Three things can be left after one masking: a value that a placeholder and the text around it form, a value in a place that `mask_result` never rewrites (a dictionary's name for a field, a number, bytes, a set), and a value past its bounds of depth and count. Ranked:

1. **Chosen: one reading of all that the result shows, before masking and again after it** (`_known_values_in`): the content, the provenance, the reason, and every text in the metadata, names included, in one `mask_text` call. Nothing found before: the result goes on as the same object, and nothing else is run on it. Something found after: that result is withheld. The second reading is the settle step for every field at once, and it uses the same `cut` as the first.
2. `_mask_settled` made public, for each text field, and a separate check for the metadata. It is right for one text, but it returns early when the first pass found nothing, so it says nothing about names, numbers or bounds, and it would read the values up to seven times for each result. `mask_before_cut` keeps it as it is; no new public function of the masker is needed.
3. `residue_after_masking` (JSON). YAML may give a frontmatter a date as a name, JSON refuses that, and a record without any secret would be withheld.
4. `repr` of the metadata, as in round 1. It escapes quotes and backslashes, so it can hide a value; it can raise; and its length has no bound.

A value held in a name, a number, bytes or a set cannot be replaced in place (two names could become one), so that result is withheld.

**Choice 1a, second part: what stands between the texts of that one reading (round 2, finding 2).** A held value may contain a NUL (AD-1337 has a test for it). Texts joined with NUL could then spell a value that none of them holds, and a clean result was withheld. Ranked:

1. **Chosen: half a surrogate pair, `"\ud800"`** (`_BETWEEN_TEXTS`). It cannot be a part of any form of a held value: `secret_forms` encodes each value as UTF-8, which Python refuses for such a character, so a value that holds one fails the whole pass (every result is withheld), on the base as now. So a match lies within one text. The same holds for the beginning of a value at the end of the content (`cut`). One masker call for a clean result, as before, and one changed character. The join is only searched, never encoded or shown.
2. One `mask_text` call for each text. Right as well, but each call reads all the values again, so the cost would grow with the number of texts in the metadata, which a record can make thousands.
3. NUL as before, and after a hit one call for each text. Right, with a second loop and a second meaning of "found".
4. A character that no pattern holds, asked of the masker. A new public function that would expose something about its values.

A test pins the property that this rests on (`test_no_held_value_can_hold_half_a_surrogate_pair`).

**Choice 1b: how the metadata is walked (finding 3).** Ranked:

1. **Chosen: every object once, by identity, with a list and no recursion** (`_texts_in`). YAML's aliases make one object stand in many places, and a cycle stands in itself; read once, both cost only what the record holds. So the walk needs no bound that a harmless large record could hit, and it reaches what lies past `mask_result`'s bounds.
2. A walk with bounds of depth and count, and a result that hits one is withheld. A large record without a secret would be withheld, which the base shows.
3. Such a result shown unread. A held value could then pass.

Strings count as they are stored; numbers, dates and bytes count as the text they are shown as. An integer of more than 4,300 digits (YAML builds one from `0x...`) is passed over: Python refuses to write it, so no way out can show it in digits. A value of any other type withholds its result. No store gives one: records give what YAML and JSON build, the other tiers strings, numbers and lists of them.

**Cost.** A result without a held value costs one reading, linear in its text. `mask_result` runs only on a result in which a value was found. It visits at most 10,000 nodes, and a text that aliases repeat counts at each visit, as at the executor. That is a bound on nodes and not on characters, and it is left as it is, because it is that function's own contract.

**Choice 2: a value that a store had cut.** Ranked:

1. **Chosen: a second reading of the masker's own table.** `mask_text(text, cut=True)` also replaces the end of a text when it is the beginning, 8 characters or more, of a known value. The Oracle asks for it only where the text has the width of a store's cut (choice 2a). It covers rows indexed long ago, reads no file and uses the same table, placeholder and labels.
2. Mask inside each store before it cuts. Right for the keyword search, but the semantic index is cut when written: a value that becomes known later stays split in old rows, and placeholders would enter the index.
3. Read each record again, whole, and mask that. One more read for each keyword hit, and a stale row's text is not in the record any more.
4. Say it is a limit. Up to all but one character of a key would be shown, which the third line does not allow.

At most 7 characters of a cut value can stay.

**Choice 2a: which text counts as cut (finding 4).** Ranked:

1. **Chosen: the width that the cut leaves.** A records text of exactly 200 characters (both records searches have cut there since the index was built, section 13); an agent's index row in which a line break stands exactly before the last 200 characters, because `index_agent` ends the row with a line break and at most 200 characters of source. A shorter text was not cut and is not touched.
2. Evidence from each store, carried in a new field through both record searches and their merge. It would spare one case, a complete body of exactly 200 characters that the keyword search found, and it needs a field, three more places and the merge.
3. The record's length in the metadata (`content_chars`). It is the length now, and it is there for an index row too. A row can be older than its record, so a cut row of a record that has 200 characters today would pass for complete, and part of a key would be shown.
4. Every records text and every agent row, as in round 1. It touched agent rows with a short source for no reason.

**The guarantee, and its one exception.** A result that holds no value that ProbOS holds is the same object as before. The exception: a complete text of exactly the cut's width that ends in the first 8 characters or more of a held value. Nothing tells it from a cut one, so its end is masked. For a control the doubtful case is masked, and what is lost is the beginning of a real password or key.

**Choice 2b: the work of the match (finding 6).** The end of a text can be the beginning of a form at most as long as the form. Nothing bounds a form's length: a token has 20 to 200 characters; a 4,096-bit RSA key in PEM about 3,250, and about 4,400 in base64; URL encoding can treble a text, and JSON escapes can make it six times as long. Ranked:

1. **Chosen: Knuth, Morris and Pratt's table** (`_cut_length`), linear in the form's length whatever the form looks like. It runs only for a form whose first 8 characters stand in the last part of the text; for every other form the cost is one `find`.
2. A cap on the length that is compared. A longer beginning of a key would then be missed or half shown.
3. The loop of round 1. Quadratic for a form that repeats its own beginning.

**Choice 3: what a failed pass returns.** Ranked:

1. **Chosen: the same number of results, each with the text "tool output withheld: secret masking failed", its tier and its score, and nothing else.** The reader learns that something was found and withheld.
2. An empty list. The tool would then say that the stores returned nothing (`oracle_query_tool.py:111-114`), which is untrue.
3. An exception. Most callers would turn it into the empty answer of 2, and the route into an error 500.

**What is withheld, one rule (findings 3 and 5).** *The pass fails* (the values cannot be read at any of its steps, no worker thread can be had, or anything else raises): every result of the query is withheld, as `RouteTextMask.settle` does for a prompt. *The pass works and one result cannot be shown masked* (choice 1a, or a type it cannot read): that result only. So `_masked_results` raises when a masker's pass failed, and `_masked` is the one place that turns any `Exception` into withheld results. It logs the type of the error and not its message, which could hold stored text. A cancellation is no `Exception` and goes on to the caller.

**Choice 4: how the labels travel.** `OracleResult` and `ProvenanceEnvelope` get two fields, `masked_names` and `masking_failed`, as `records_reader` was added (AD-1302). They are **not printed by `repr()`**: the direct-message lookup prints results that way, and a new field would change its text for every result. The `oracle_query` tool hands them on in a `PreMaskedResult`; without that the executor would find nothing left to mask, and the stored `SECRET_MASKED` event would name nothing. Rejected: a second return value of `query()` (every caller changes), and labels inside `metadata` (any store may fill it, and it is shown).

**Choice 5: no setting.** Masking is a control. A switch for it could only turn it off, and no other seam has one. No generated document changes: not the config reference, the facade baseline or the profiles.

**Choice 6: the wiring.** A constructor argument of the Oracle, passed through `init_cognitive_services`. An `attach_` method, as for the stores that are built later, was rejected: a failed attach there is logged and startup goes on, which here would mean an unmasked Oracle.

**Choice 7: a query before the masker is built (round 2, finding 1).** Ranked:

1. **Chosen: the Oracle withholds.** A getter that was given and answers None withholds every result, through the one place that already does so (`_masked`); an Oracle built without a getter (a test rig) masks nothing, as before. The two getter seams beside it do the same: a peer's result (BF-1117, `federation/bridge.py:1300-1327`) and the issue lookup (`cognitive/issue_lookup.py:231-233`). It covers the whole of startup, also a consumer that is added later, and a query after the masker is built is masked as usual. The cost: an agent's turn in the window gets no Oracle text, and is told so.
2. Build the masker before the first consumer. It needs the credential store's final path, which is set at `finalize.py:5157`, and the proactive loop already runs from `:4874`. So either that block or the loop would have to move too, in a seventh source file, and the next consumer placed above it would open the window again.
3. A signal that tells "not built yet" from "never built", so that a runtime without a real store shows raw text. `ProbOSRuntime.__init__` always builds that store (`runtime.py:755`) and is the only one that gives the Oracle a getter, so there is no such ship: a second state for a case that cannot occur.
4. A stated limit. A stored password in a prompt is what this change is about.

The text is the one of choice 3, "tool output withheld: secret masking failed". It is true (nothing was masked, so the text is withheld), and a second constant would be one more text for each reader to know. The log tells the two apart: the ERROR line names `LookupError`. If a getter answers None for ever, every result is withheld for ever; only a test double can do that, and startup has then logged that it has no credential store (`finalize.py:1035`).

**The pass runs in a worker thread**, as at the other seams with texts of any length. It logs one WARNING per query that masked or withheld something: `route=oracle`, labels only; and one ERROR before it when the pass failed. Neither record is throttled, and during a boot each raises the count of boot warnings by one (`__main__.py:113-127`), so a query before the masker is built adds two.

### 2.3 Out of scope, recorded

- **A result kept for a later lookup by reference (round 2, finding 3).** `query_refs()` keeps a limited number of results, masked with the values known at that moment. The method that hands one out again (`oracle_service.py:976` on the base) returns it as it was kept, so a text that became a held credential since then would be shown. Reach: no code in `src/` calls that method (section 14), so only a caller from outside could meet it. It is not new: the base kept unmasked results. A later slice would keep `SecretMasker.values_revision()` beside each result and mask it again when that has changed, before it is handed out. Recorded on #2333 (section "From the Oracle's masking", first item).
- **A withheld notice can outlast the startup window (round 3).** The prompt text of a reply is made before the reply, so a crew member can quote the notice in a post, and the post stays as it was written after the masker is there. The notice holds no stored text.
- **Who may ask** (`GET /oracle`, `/recall`, `/search`) is #2322.
- **The same class outside the Oracle, recorded on #2333 (same section, second item):** the direct-message lookup reads memories and records without the Oracle in two of its other branches (`dm_targeted_lookup.py:225`, `:250`), the proactive loop reads a notebook (`proactive.py:3200`), and a crew member's own recall goes into the prompt; I saw no masking at the first three and did not read the fourth to its end, which that item has to settle. They are not Oracle results.
- **The question itself.** Debug lines of the Oracle write the first characters of the query and its words (`:1425`, `:1452`). A query is not a result.
- **The cut notice counts what is shown.** "200 of 1,251 characters" becomes, for a masked snippet, the masked length of the same 1,251. When the placeholder makes the snippet as long as the whole record, or the record's length is unknown, the notice is left out. Only a snippet that held a value is affected.
- **A masked path cannot be opened** with `read_record`. It held a password.
- **What a caller makes of the metadata.** `GET /oracle` writes it as JSON and the direct-message lookup prints it. A record with an integer that Python refuses to write, or with a vast alias graph, fails or grows there, on the base as after this change. The Oracle returns such a record as before.
- **A value that only a rendering makes.** The pass reads texts as they are stored. If the quotes or escapes that a caller adds were to spell a held value that no text holds, it would not be seen here.

### 2.4 Consumers and tests

No existing test has to change. Read for this: `test_ad677_context_provenance.py:185-190` has a result double without the new fields, so the envelope reads them with `getattr`, as it reads `records_reader`; `test_ad1390_call_turn_stages.py:123`, `:320` hold the exact list of timed stages, so the pass adds none (its time falls to the stage after it); `test_ad1302_s1_claim_currency.py:95-101` counts Oracle calls per file, and none is added; the masker doubles of `test_ad1332_s2_turn_net_diff.py` and `test_ad1333_ship_call.py` are never given to the Oracle; every test that builds an `OracleService`, or calls `init_cognitive_services`, without the new argument gets no masking and nothing withheld, as now. Only `ProbOSRuntime.start()` gives the getter, and a started runtime has its masker.

## 3. Implementation

`PY` is `d:/ProbOS/.venv/Scripts/python.exe`. The venv's editable install points at `D:\ProbOS\src`, so every run first sets `$env:PYTHONPATH` to the candidate's own `src`.

**Two commits.** C1: this contract, Q-1 to Q-6 and T-1, subject `BF-1175: passwords and keys are masked in every Oracle result (#2313)`. C2: `PROGRESS.md`, `DECISIONS.md`, `docs/development/open-ads-report.md`, `docs/development/ad-ledger-snapshot.json`. Bodies end `Refs #2313.`

No generated document changes in C1.

**Hard stops (to the Architect):** a SEARCH that does not match exactly once; a T-1 case that differs from section 5; any existing test that needs a change to pass; a seventh file under `src/`; an import cycle.

### Q-1: `src/probos/security/secret_masking.py` (three blocks, base `:183-189`, `:194`, `:558-564`)

SEARCH:
```python
def _substitute(text: str, patterns: tuple[tuple[str, str], ...], names: set[str]) -> str:
    """``text`` with every occurrence of every pattern replaced; ``text`` itself when none occurs."""
    present = _present(patterns, text)
    if not present:
        return text
    spans: list[tuple[int, int, str]] = []
    for form, label in present:
```
REPLACE:
```python
def _cut_length(form: str, tail: str) -> int:
    """BF-1175: how many characters at the end of ``tail`` are the beginning of ``form``, the most there are.

    Knuth, Morris and Pratt's table over both texts: the work is linear in their lengths, however often ``form``
    repeats its own beginning. The None between them equals no character, so no match runs from one into the other.
    """
    joined = [*form, None, *tail]
    table = [0] * len(joined)
    for index in range(1, len(joined)):
        length = table[index - 1]
        while length and joined[index] != joined[length]:
            length = table[length - 1]
        table[index] = length + (joined[index] == joined[length])
    return table[-1]


def _cut_span(text: str, patterns: tuple[tuple[str, str], ...], floor: int) -> list[tuple[int, int, str]]:
    """BF-1175: the end of ``text`` when it is the beginning, ``floor`` characters or more, of a known form that a cut
    split; the longest one, and an empty list when there is none."""
    longest, found = 0, ""
    for form, label in patterns:
        window = max(0, len(text) - len(form) + 1)
        if text.find(form[:floor], window) >= 0:  # one search in C for every form that cannot match
            length = _cut_length(form, text[window:])
            if length >= floor and length > longest:
                longest, found = length, label
    return [(len(text) - longest, len(text), found)] if longest else []


def _substitute(
    text: str, patterns: tuple[tuple[str, str], ...], names: set[str], *, cut_floor: int = 0,
) -> str:
    """``text`` with every occurrence of every pattern replaced; ``text`` itself when none occurs.

    With ``cut_floor`` (BF-1175) the beginning of a form at the end of ``text`` is an occurrence too (``_cut_span``).
    """
    spans = _cut_span(text, patterns, cut_floor) if cut_floor else []
    for form, label in _present(patterns, text):
```

SEARCH:
```python
    spans.sort(key=lambda span: (span[0], span[0] - span[1], span[2]))
```
REPLACE:
```python
    if not spans:
        return text
    spans.sort(key=lambda span: (span[0], span[0] - span[1], span[2]))
```

SEARCH:
```python
    def mask_text(self, text: str) -> MaskOutcome:
        """Replace every form of every known value in ``text``. ``TypeError`` for anything but a ``str``."""
        if not isinstance(text, str):
            raise TypeError("mask_text takes a str")
        try:
            names: set[str] = set()
            masked = _substitute(text, self._patterns(), names)
```
REPLACE:
```python
    def mask_text(self, text: str, *, cut: bool = False) -> MaskOutcome:
        """Replace every form of every known value in ``text``. ``TypeError`` for anything but a ``str``.

        ``cut`` (BF-1175): ``text`` is the head of a longer text that was cut before it was masked. A value that the cut
        split is then replaced too, when at least the floor's number of its characters are left at the end.
        """
        if not isinstance(text, str):
            raise TypeError("mask_text takes a str")
        try:
            names: set[str] = set()
            masked = _substitute(text, self._patterns(), names, cut_floor=self._floor if cut else 0)
```

### Q-2: `src/probos/cognitive/oracle_service.py` (eight blocks, base `:14`, `:24-25`, `:29`, `:57-58`, `:462`, `:480`, `:717`, `:835-837`)

SEARCH:
```python
import json
import logging
import time
from collections import OrderedDict
from dataclasses import dataclass, field, replace
```
REPLACE:
```python
import asyncio
import json
import logging
import time
from collections import OrderedDict
from dataclasses import dataclass, field, replace
from datetime import date
```

SEARCH:
```python
from probos.knowledge.records_store import (  # BF-1015 S2 (#1904)
    CONTENT_CHARS_KEY,
```
REPLACE:
```python
from probos.knowledge.records_store import (  # BF-1015 S2 (#1904)
    CONTENT_CHARS_KEY,
    SEARCH_SNIPPET_CHARS,  # BF-1175 (#2313)
```

SEARCH:
```python
from probos.tools.event_log_access import EventLogCaller, EventLogRead, EventLogReadResult  # AD-1400 slice A
```
REPLACE:
```python
from probos.security.secret_masking import MASKING_FAILED_TEXT, SecretMasker  # BF-1175 (#2313)
from probos.tools.event_log_access import EventLogCaller, EventLogRead, EventLogReadResult  # AD-1400 slice A
from probos.tools.protocol import ToolResult  # BF-1175: what the masker walks
```

SEARCH:
```python
    # AD-1302 S1: the (reader_id, reader_department) a records result was retrieved for, while a claim ledger is held.
    records_reader: tuple[str, str] | None = field(default=None, repr=False, compare=False)
```
REPLACE:
```python
    # AD-1302 S1: the (reader_id, reader_department) a records result was retrieved for, while a claim ledger is held.
    records_reader: tuple[str, str] | None = field(default=None, repr=False, compare=False)
    # BF-1175 (#2313): the labels of the values masked in this result, and whether its text was withheld instead. Never
    # printed: the direct-message lookup shows a result by its repr().
    masked_names: frozenset[str] = field(default=frozenset(), repr=False, compare=False)
    masking_failed: bool = field(default=False, repr=False, compare=False)


#: BF-1175: ``SemanticKnowledgeLayer.index_agent`` ends a row with a line break and at most this much of the source.
_AGENT_SAMPLE_CHARS = 200

#: BF-1175: stands between texts that are read as one. Half a surrogate pair has no UTF-8 form, and the masker encodes
#: every value it holds, so no held value can contain it and none is found across two texts. NUL could be in a value.
_BETWEEN_TEXTS = "\ud800"


def _content_is_cut(result: OracleResult) -> bool:
    """BF-1175: whether this content has the width that a store's cut leaves, so that its end may be half a value: a
    record's snippet, or the sample of its source that ends a designed agent's index row.

    A complete text of that width counts too, because nothing here tells the two apart: ``content_chars`` is the
    record's length now, and an index row can be older than its record.
    """
    text = result.content
    if result.source_tier == "records":
        return len(text) == SEARCH_SNIPPET_CHARS
    return (
        result.source_tier == "semantic"
        and result.metadata.get("type") == "agent"
        and text[-_AGENT_SAMPLE_CHARS - 1:-_AGENT_SAMPLE_CHARS] == "\n"
    )


def _texts_in(metadata: object) -> list[str] | None:
    """BF-1175: every text in a result's metadata, the names in its dictionaries included. None when it holds a value
    of a type that no store gives, whose text is not known here.

    Numbers, dates and bytes count as the text they are shown as. Each object is read once, and nothing recurses, so
    the aliases and cycles that YAML allows cost no more than what the record holds.
    """
    texts: list[str] = []
    waiting: list[object] = [metadata]
    seen: set[int] = set()
    while waiting:
        item = waiting.pop()
        if item is None or id(item) in seen:
            continue
        seen.add(id(item))
        if isinstance(item, str):
            texts.append(item)
        elif isinstance(item, dict):
            waiting += (*item, *item.values())
        elif isinstance(item, (list, tuple, set, frozenset)):
            waiting += item
        elif isinstance(item, bytes):
            texts.append(item.decode("utf-8", "replace"))
        elif isinstance(item, (int, float, date)):
            try:
                texts.append(str(item))
            except ValueError:  # an integer of more than 4,300 digits: Python writes it for no caller either
                continue
        else:
            return None  # BF-1175: an unknown type
    return texts


def _known_values_in(masker: SecretMasker, result: OracleResult, *, cut: bool) -> frozenset[str] | None:
    """BF-1175: the labels of the held values in all that ``result`` shows, read in one pass; None when its metadata
    cannot be read. The content stands last, so that ``cut`` is about its end. ``RuntimeError`` when the pass fails."""
    texts = _texts_in(result.metadata)
    if texts is None:
        return None
    shown = _BETWEEN_TEXTS.join((*texts, result.provenance, result.match_reason, result.content))
    outcome = masker.mask_text(shown, cut=cut)
    if outcome.failed:
        raise RuntimeError("a secret masking pass failed")
    return outcome.names


def _withheld(result: OracleResult, names: frozenset[str]) -> OracleResult:
    """BF-1175: what stands in for a result that cannot be shown masked: its tier, its score, and no stored text."""
    return replace(
        result, content=MASKING_FAILED_TEXT, metadata={}, provenance=f"[{result.source_tier}]", match_reason="",
        masked_names=names, masking_failed=True,
    )


def _masked_results(masker: SecretMasker, results: list[OracleResult]) -> list[OracleResult]:
    """BF-1175 (#2313): ``results`` with every known credential value replaced in all that they show.

    A result in which none is found is the same object. A masked one is read again, and withheld when a value is still
    found: one that a placeholder and the text around it form, or one where ``mask_result`` does not write (a name in a
    dictionary, a number, bytes, a set, or past its bounds). So is one whose metadata cannot be read. ``RuntimeError``
    when a pass of the masker fails: the held values are then not known, and the caller withholds every result.
    """
    shown: list[OracleResult] = []
    for result in results:
        cut = _content_is_cut(result)
        found = _known_values_in(masker, result, cut=cut)
        if found is None:
            shown.append(_withheld(result, frozenset()))
            continue
        if not found:
            shown.append(result)
            continue
        content = masker.mask_text(result.content, cut=cut)
        rest = masker.mask_result(ToolResult(output=(result.provenance, result.match_reason, result.metadata)))
        if content.failed or rest.failed:
            raise RuntimeError("a secret masking pass failed")
        provenance, match_reason, metadata = rest.result.output
        masked = replace(
            result, content=content.text,
            provenance=provenance, match_reason=match_reason, metadata=metadata, masked_names=content.names | rest.names,
        )
        left = _known_values_in(masker, masked, cut=cut)
        shown.append(masked if left == frozenset() else _withheld(result, found))
    return shown
```

SEARCH:
```python
        records_semantic_enabled: bool = False,  # AD-1138 (default-OFF)
```
REPLACE:
```python
        records_semantic_enabled: bool = False,  # AD-1138 (default-OFF)
        secret_masker_fn: "Callable[[], SecretMasker | None] | None" = None,  # BF-1175 (#2313)
```

SEARCH:
```python
        self._records_semantic_enabled = records_semantic_enabled
```
REPLACE:
```python
        self._records_semantic_enabled = records_semantic_enabled
        # BF-1175: asked at each query, because the runtime builds its masker after this service (``_masked``).
        self._secret_masker_fn = secret_masker_fn
```

SEARCH:
```python
            Merged, score-sorted list of OracleResult.
```
REPLACE:
```python
            Merged, score-sorted list of OracleResult, with every credential
            value that ProbOS holds masked (BF-1175, ``_masked``).
```

SEARCH:
```python
        return all_results[:max_results]

    async def query_formatted(
```
REPLACE:
```python
        # BF-1175 (#2313): last, so that graph expansion has read the stored text, and every later cut, preview and
        # kept reference is made of masked text.
        return await self._masked(all_results[:max_results])

    async def _masked(self, results: list[OracleResult]) -> list[OracleResult]:
        """BF-1175 (#2313): ``results`` as they may leave the Oracle, masked by the runtime's one masker (AD-1337).

        In a worker thread, because a stored text has no length bound. An Oracle built without a masker getter (a test
        rig) returns ``results`` itself. While the getter answers None, because startup has not built the masker yet,
        and when anything in the pass raises, every result is withheld; a cancellation goes on to the caller. One
        WARNING per query, with labels only.
        """
        if self._secret_masker_fn is None or not results:
            return results
        try:
            masker = self._secret_masker_fn()
            if masker is None:  # BF-1175: what to mask is not known yet, so nothing is shown (as BF-1117)
                raise LookupError("startup has not built the secret masker yet")
            shown = await asyncio.to_thread(_masked_results, masker, results)
        except Exception as exc:  # BF-1175: withhold; log the type only, a message can hold stored text
            logger.error(
                "BF-1175: route=oracle the masking pass failed (%s); every result is withheld", type(exc).__name__,
            )
            shown = [_withheld(result, frozenset()) for result in results]
        names = sorted(frozenset().union(*(result.masked_names for result in shown)))
        withheld = sum(result.masking_failed for result in shown)
        if names or withheld:
            logger.warning(
                "BF-1175: route=oracle masked names=%s; %d of %d results withheld", names, withheld, len(shown),
            )
        return shown

    async def query_formatted(
```

### Q-3: `src/probos/cognitive/provenance.py` (two blocks, base `:197`, `:221`)

SEARCH:
```python
    records_reader: tuple[str, str] | None = field(default=None, repr=False, compare=False)
```
REPLACE:
```python
    records_reader: tuple[str, str] | None = field(default=None, repr=False, compare=False)
    #: BF-1175 (#2313): the result's masking labels, and whether its text was withheld. Not rendered.
    masked_names: frozenset[str] = field(default=frozenset(), repr=False, compare=False)
    masking_failed: bool = field(default=False, repr=False, compare=False)
```

SEARCH:
```python
            records_reader=getattr(result, "records_reader", None),  # AD-1302 S1; a test double may have none
```
REPLACE:
```python
            records_reader=getattr(result, "records_reader", None),  # AD-1302 S1; a test double may have none
            masked_names=getattr(result, "masked_names", frozenset()),  # BF-1175; the same
            masking_failed=getattr(result, "masking_failed", False),
```

### Q-4: `src/probos/tools/oracle_query_tool.py` (two blocks, base `:49`, `:355-357`)

SEARCH:
```python
from probos.knowledge.records_store import CONTENT_CHARS_KEY, snippet_cut_text
```
REPLACE:
```python
from probos.knowledge.records_store import CONTENT_CHARS_KEY, snippet_cut_text
from probos.security.secret_masking import PreMaskedResult  # BF-1175 (#2313)
```

SEARCH:
```python
        return ToolResult(
            output=self._bounded(text),
            duration_ms=(time.monotonic() - started) * 1000.0,
```
REPLACE:
```python
        # BF-1175 (#2313): the Oracle masked these entries, so the executor finds nothing left in them. The labels go
        # on in the result, or its SECRET_MASKED event would name nothing.
        return PreMaskedResult(
            output=self._bounded(text),
            duration_ms=(time.monotonic() - started) * 1000.0,
            masked_names=frozenset().union(*(e.masked_names for e in envelopes)),
            masking_failed=any(e.masking_failed for e in envelopes),
```

### Q-5: `src/probos/startup/cognitive_services.py` (three blocks, base `:31`, `:240`, `:813-814`)

SEARCH:
```python
    from probos.mesh.routing import HebbianRouter
```
REPLACE:
```python
    from probos.mesh.routing import HebbianRouter
    from probos.security.secret_masking import SecretMasker
```

SEARCH:
```python
    vessel_clock: VesselClock | None = None,  # BF-1018: the runtime's clock, started below
```
REPLACE:
```python
    vessel_clock: VesselClock | None = None,  # BF-1018: the runtime's clock, started below
    secret_masker_fn: "Callable[[], SecretMasker | None] | None" = None,  # BF-1175 (#2313): for the Oracle's results
```

SEARCH:
```python
                config.records, "semantic_index_enabled", False,
            ),
```
REPLACE:
```python
                config.records, "semantic_index_enabled", False,
            ),
            secret_masker_fn=secret_masker_fn,  # BF-1175 (#2313)
```

### Q-6: `src/probos/runtime.py` (one block, base `:3134`)

SEARCH:
```python
            cycle_registry=self.cycle_registry,  # AD-1360 (#1828)
```
REPLACE:
```python
            cycle_registry=self.cycle_registry,  # AD-1360 (#1828)
            secret_masker_fn=lambda: secret_masker_of(self),  # BF-1175 (#2313): None until finalize builds the masker
```

`secret_masker_of` is imported in the same method at `:3059`.

### T-1: new file `tests/test_bf1175_oracle_results_are_masked.py`

```python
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
```

### 3.1 Trackers (C2)

#### Q-GK1: `PROGRESS.md` (base `:1-2`; above whatever entry is first)

SEARCH:
```markdown
# ProbOS Progress

```
REPLACE:
```markdown
# ProbOS Progress

**BF-1175 (YYYY-MM-DD), #2313 slice 2 -- passwords and keys are masked in every Oracle result.** Ends #2313.
- **Why.** The Oracle handed on what its stores hold. Only the `oracle_query` tool was covered, by the tool executor; the text put into a crew member's prompt, the chain lookups, the direct-message lookup, `GET /oracle` and the shared rows of `/search` were not.
- **Change.** The Oracle masks each result, metadata included, as its last step, with the ship's one masker (AD-1337). A masked result is read once more, and withheld when a held value is still in it. A value that a store's 200-character cut split is masked too. The labels go with the result, so the tool's audit event still names them. If the pass fails, or startup has not built the masker yet, each result says that it was withheld.
- **Reach.** Values of 8 characters or more that ProbOS holds (the credential store, session values, secret environment variables, configured API keys), as written, JSON-escaped, URL-encoded and in base64. A shorter one is not masked, and up to 7 characters of a cut one can stay. A password that ProbOS does not hold is not recognized. No setting. A result without a held value is unchanged, with one exception: a text of exactly the cut's width that ends in 8 or more first characters of a held value.
- **Limit.** A result kept for a later lookup by reference is not masked again when a value becomes known afterwards. No code uses that lookup today.
- **Shown by.** `tests/test_bf1175_oracle_results_are_masked.py`.

```

#### Q-GK2: `DECISIONS.md` (base `:11-12`, the top of Era V)

SEARCH (the ASCII tail of the heading at `:11`):
```markdown
Civilization (Phases 31-36)

```
REPLACE:
```markdown
Civilization (Phases 31-36)

### BF-1175 -- the Oracle masks its own results (YYYY-MM-DD, #2313)

**Decision.** The Oracle masks what it returns, once, as the last step of a query, and not in its stores or at its callers. Graph expansion still reads the stored text; every later cut, preview and kept reference is made of masked text. All that a result shows is masked, metadata included. The same texts are read once before and once after: a result in which nothing is found is returned as it is, and one in which a held value is still found (in a name, a number, bytes or a set, or formed by a placeholder and its neighbors) is withheld. The labels travel in typed fields that are never printed.

**When something fails.** A failure of the pass itself withholds every result of the query. A result that cannot be shown masked is withheld alone.

**During startup.** The masker is built late in startup, and a crew member can already be asked something before that. Until the masker is there, the Oracle withholds every result, as the federation bridge does (BF-1117). Building the masker earlier was rejected: it needs the credential store's final path, and the proactive loop starts before that is set.

**A cut value.** The masker can now be told that a text may be the head of a longer one. The end of such a text is masked when it is the beginning, 8 characters or more, of a held value. The Oracle says so for a text that has the width of a store's cut. A complete text of exactly that width looks the same and is treated the same: the doubtful case is masked.

**What it does not promise.** Only values of 8 characters or more that ProbOS holds are recognized, as written, JSON-escaped, URL-encoded and in base64 (AD-1337). There is no pattern for "looks like a password". A result that the Oracle keeps for a later lookup by reference keeps the masking of its moment.

**Rejected.** Masking at nine callers; masking inside the stores (an index row is written once, and a value can become known later); an empty answer when masking fails (it would say that nothing was found); a setting (it could only turn a control off).

```

**Ledger, after the tracker blocks:** `PY scripts/gen_ad_ledger.py`, then `PY scripts/gen_ad_ledger.py --check`.

## 4. The probe and the readings

| Run | Tree | Command | Expected |
|---|---|---|---|
| R1 (the probe) | F0: the base plus T-1's file | `PY -m pytest tests/test_bf1175_oracle_results_are_masked.py -n 0 -q -rf` | 39 failed, 8 passed (section 5) |
| R2 | C1 | the same | 47 passed |
| R3 | C1 | section 6, each mutant alone | the Red column |
| R4 | C1 | G1 to G3 of section 7 | all pass |

In R1 the five cases of `test_the_beginning_of_a_value_at_a_cut` and `test_the_work_at_a_cut_does_not_grow_with_its_square` fail with a `TypeError` for the argument `cut`, which the base does not have. Every other red case must fail on what is shown or read: the seven ways out at `assert SHOWN in shown`, the three store cuts on the unmasked end, the withheld cases on the stored text, the alias case at `assert 500 < masker.read` (0 on the base), the cancelled query because nothing is raised, the worker-thread case at `assert threads`, the booted runtime at the first of its two assertions. A failure on a line marked "premise" says nothing about the defect: stop, and bring the output to the Architect.

## 5. Tests

| T-1 function | Cases | On F0 |
|---|---|---|
| `test_no_way_out_shows_a_stored_value` (`query`, `query_formatted`, `query_refs`, `kept_references`, `route`, `dm_lookup`, `search`) | 7 | **red** |
| `test_an_agents_own_memory_is_masked` | 1 | **red** |
| `test_metadata_is_masked_and_the_store_keeps_its_own` | 1 | **red** |
| `test_a_graph_fact_is_masked` | 1 | **red** |
| `test_a_value_split_by_the_records_cut_is_masked` | 1 | **red** |
| `test_a_value_split_by_the_cut_of_an_agents_source_is_masked` | 1 | **red** |
| `test_a_text_narrower_than_the_cut_is_unchanged` (`records`, `semantic`) | 2 | green |
| `test_a_complete_record_of_the_cuts_width_loses_such_an_end` | 1 | **red** |
| `test_the_beginning_of_a_value_at_a_cut` (`eight_characters`, `seven_stay`, `whole_and_cut`, `over_a_shorter_value`, `a_value_that_repeats_itself`) | 5 | **red** |
| `test_the_work_at_a_cut_does_not_grow_with_its_square` | 1 | **red** |
| `test_results_without_a_stored_value_are_unchanged` | 1 | green |
| `test_a_value_that_only_two_texts_together_would_spell_changes_nothing` | 1 | green |
| `test_no_held_value_can_hold_half_a_surrogate_pair` | 1 | green |
| `test_a_value_that_is_a_metadata_name_withholds_that_result_only` | 1 | **red** |
| `test_a_value_that_yaml_puts_where_nothing_is_written_withholds_that_record_only` (`a_name_with_quotes`, `a_number`, `bytes`, `a_set`) | 4 | **red** |
| `test_odd_yaml_without_a_stored_value_is_shown` (`a_number_that_python_does_not_write`, `a_cycle`) | 2 | green |
| `test_what_yaml_repeats_by_alias_is_read_once` | 1 | **red** |
| `test_a_metadata_value_of_an_unknown_type_withholds_that_result_only` | 1 | **red** |
| `test_a_result_that_does_not_settle_is_withheld` (`in_the_text`, `in_the_metadata`) | 2 | **red** |
| `test_a_failed_pass_withholds_every_result` | 1 | **red** |
| `test_a_pass_that_fails_late_withholds_every_result` (`masking_the_text`, `masking_the_metadata`, `reading_what_is_left`, `reading_the_next_result`) | 4 | **red** |
| `test_without_a_worker_thread_every_result_is_withheld` | 1 | **red** |
| `test_a_cancelled_query_is_cancelled` | 1 | **red** |
| `test_the_masker_is_looked_up_at_each_query` | 1 | **red** |
| `test_while_there_is_no_masker_every_result_is_withheld` | 1 | **red** |
| `test_the_pass_runs_in_a_worker_thread_and_logs_labels_only` | 1 | **red** |
| `test_the_tool_call_still_names_what_was_masked` | 1 | green |
| `test_a_started_runtime_masks_its_oracles_results` | 1 | **red** |

Twenty-eight functions, 47 cases: 39 red, 8 green. Round 2 adds three cases and changes three of the 44: `test_the_masker_is_looked_up_at_each_query` now expects a withheld result before the masker is there; `test_a_started_runtime_masks_its_oracles_results` also asks during startup; `test_results_without_a_stored_value_are_unchanged` measures against an Oracle built without a getter, because one whose getter answers None now withholds. The 23 cases of round 1 are kept with the same names; the agent's row in one of them is now written by the real `index_agent`, so a change of its cut would turn it red. Round 3 adds no case and changes one: in `test_a_value_that_only_two_texts_together_would_spell_changes_nothing` the third note is now an equal string of its own, and the case checks that first.

**Which case shows which finding (red on round 1's candidate `4450d40b`, by reading).** 1: `in_the_text`. 2: `a_name_with_quotes`. 3: `a_number_that_python_does_not_write` (the query raised), `test_what_yaml_repeats_by_alias_is_read_once` (over 2 million characters read) and `test_without_a_worker_thread_every_result_is_withheld`. 4: `test_a_text_narrower_than_the_cut_is_unchanged` (`semantic`); the full-width record pins the stated exception and is green there. 5: `masking_the_metadata` (its third reading was the last one of the first result). 6: `test_the_work_at_a_cut_does_not_grow_with_its_square` (over a million characters copied). `test_a_metadata_value_of_an_unknown_type_withholds_that_result_only` is red there too. The other new cases pin what must hold.

**Red on round 2's candidate `6a64a962`, by reading: four cases, with T-1 as it stands now.** Finding 1: `test_the_masker_is_looked_up_at_each_query`, `test_while_there_is_no_masker_every_result_is_withheld` and `test_a_started_runtime_masks_its_oracles_results`, each on the raw text. Finding 2: `test_a_value_that_only_two_texts_together_would_spell_changes_nothing`, on the withheld text.

**What round 3 changed in that last case (its third finding, from the campaign: M30 turned nothing red).** As first written it did not show finding 2. Its two equal notes were one object, and `_texts_in` reads an object once, so the two halves stood in the join in one order only, which is not the order of the held value. With two objects the three notes stand next to each other in the join, as `value-123`, `nul`, `value-123`, so both orders are there. Round 2's candidate has the same walk and the NUL join, so the case as it is now must be red there; the orchestrator runs it against that tree.

**Traced by reading.** The record: 23 times "reactor " is 184 characters, so the cut at 200 leaves 16 of the value's 20. The agent's source: 31 times "x = 1 " is 186, so 14 are left. The narrow record has 199 characters, the full one 200. 4,000 hexadecimal digits are 4,817 decimal ones, over Python's limit of 4,300. The readings of the late cases: the first result before masking, its text, the rest of it, the same result after masking, the second result. In the repeated value the raw and the URL-encoded form begin like the text (JSON leaves it as it is), so two pieces of at most 3,201 characters are taken. The tool case is green on F0 because the executor masks the rendered text itself; the same event must come out after the change, now from the labels that travel. The two rows of the withheld cases have the same score, and the sort keeps their order.

**The rigs.** The route function is called directly; its `Depends` default is replaced by the argument. `_dispatch` is called and not `maybe_lookup`, whose 500 ms limit would make the case depend on the host. An Oracle that takes no masker is built without one, so F0 fails on what is shown (BF-1139's method).

**The clock.** Nothing sleeps and nothing polls. The cancelled query's worker thread is held by an event that the test sets at once; its limit of 5 seconds is met only when the pass runs on the event loop (M10). The last case boots a runtime, as `test_bf1139_mask_before_cut.py:453-474` does, and stops it in a `finally`. It wraps the last phase of startup, as `test_ad1377_crew_issue_lookup.py:349-357` does, to ask before that phase begins; an error of that early query is kept for the assertion, so that the boot goes on.

**Not covered here:** the archive, operational and health tiers one by one (the pass stands after all of them); `introspect.py`, `organizer_agents.py` and `crew_executor.py` (they read `query()`); the other encodings of a value (AD-1337's own tests); a value past `mask_result`'s bounds of depth and count (the same branch as the metadata name); a second value formed in the provenance or the reason (the stores put every such text in the metadata too, or give a constant); a real JetStream message that arrives in the startup window (the case asks the Oracle itself there); a kept reference after a value became known (2.3).

## 6. Mutation table (scratch worktree of C1; each mutant alone, then reverted)

Each Old text stands once in its file after the blocks. Each mutant runs T-1's file. In the Red column a test without a case list means all its cases.

| # | File | Old | New | Red |
|---|---|---|---|---|
| M1 | `src/probos/cognitive/oracle_service.py` | `return await self._masked(all_results[:max_results])` | `return all_results[:max_results]` | `test_no_way_out_shows_a_stored_value`, `test_an_agents_own_memory_is_masked`, `test_metadata_is_masked_and_the_store_keeps_its_own`, `test_a_graph_fact_is_masked`, `test_a_value_split_by_the_records_cut_is_masked`, `test_a_value_split_by_the_cut_of_an_agents_source_is_masked`, `test_a_complete_record_of_the_cuts_width_loses_such_an_end`, `test_a_value_that_is_a_metadata_name_withholds_that_result_only`, `test_a_value_that_yaml_puts_where_nothing_is_written_withholds_that_record_only`, `test_what_yaml_repeats_by_alias_is_read_once`, `test_a_metadata_value_of_an_unknown_type_withholds_that_result_only`, `test_a_result_that_does_not_settle_is_withheld`, `test_a_failed_pass_withholds_every_result`, `test_a_pass_that_fails_late_withholds_every_result`, `test_without_a_worker_thread_every_result_is_withheld`, `test_a_cancelled_query_is_cancelled`, `test_the_masker_is_looked_up_at_each_query`, `test_while_there_is_no_masker_every_result_is_withheld`, `test_the_pass_runs_in_a_worker_thread_and_logs_labels_only`, `test_a_started_runtime_masks_its_oracles_results` |
| M2 | `src/probos/cognitive/oracle_service.py` | `result, content=content.text,` | `result, content=result.content,` | `test_no_way_out_shows_a_stored_value`, `test_an_agents_own_memory_is_masked`, `test_a_graph_fact_is_masked`, `test_a_value_split_by_the_records_cut_is_masked`, `test_a_value_split_by_the_cut_of_an_agents_source_is_masked`, `test_a_complete_record_of_the_cuts_width_loses_such_an_end`, `test_the_masker_is_looked_up_at_each_query`, `test_the_pass_runs_in_a_worker_thread_and_logs_labels_only`, `test_the_tool_call_still_names_what_was_masked`, `test_a_started_runtime_masks_its_oracles_results` |
| M3 | `src/probos/cognitive/oracle_service.py` | `match_reason=match_reason, metadata=metadata,` | `match_reason=match_reason, metadata=result.metadata,` | `test_no_way_out_shows_a_stored_value`, `test_metadata_is_masked_and_the_store_keeps_its_own`, `test_a_graph_fact_is_masked` |
| M4 | `src/probos/cognitive/oracle_service.py` | `masked if left == frozenset() else _withheld(result, found)` | `masked` | `test_a_value_that_is_a_metadata_name_withholds_that_result_only`, `test_a_value_that_yaml_puts_where_nothing_is_written_withholds_that_record_only`, `test_a_result_that_does_not_settle_is_withheld` |
| M5 | `src/probos/cognitive/oracle_service.py` | `if content.failed or rest.failed:` | `if False:` | `test_a_pass_that_fails_late_withholds_every_result` (`masking_the_text`) |
| M6 | `src/probos/cognitive/oracle_service.py` | `content=MASKING_FAILED_TEXT, metadata={},` | `content=MASKING_FAILED_TEXT, metadata=result.metadata,` | `test_a_value_that_is_a_metadata_name_withholds_that_result_only`, `test_a_value_that_yaml_puts_where_nothing_is_written_withholds_that_record_only`, `test_a_failed_pass_withholds_every_result` |
| M7 | `src/probos/cognitive/oracle_service.py` | `return len(text) == SEARCH_SNIPPET_CHARS` | `return False` | `test_a_value_split_by_the_records_cut_is_masked`, `test_a_complete_record_of_the_cuts_width_loses_such_an_end` |
| M8 | `src/probos/cognitive/oracle_service.py` | `result.metadata.get("type") == "agent"` | `result.metadata.get("type") == "none"` | `test_a_value_split_by_the_cut_of_an_agents_source_is_masked` |
| M9 | `src/probos/cognitive/oracle_service.py` | `cut = _content_is_cut(result)` | `cut = True` | `test_results_without_a_stored_value_are_unchanged`, `test_a_text_narrower_than_the_cut_is_unchanged` |
| M10 | `src/probos/cognitive/oracle_service.py` | `await asyncio.to_thread(_masked_results, masker, results)` | `_masked_results(masker, results)` | `test_without_a_worker_thread_every_result_is_withheld`, `test_a_cancelled_query_is_cancelled`, `test_the_pass_runs_in_a_worker_thread_and_logs_labels_only` |
| M11 | `src/probos/cognitive/oracle_service.py` | `if names or withheld:` | `if withheld:` | `test_the_pass_runs_in_a_worker_thread_and_logs_labels_only` |
| M12 | `src/probos/cognitive/oracle_service.py` | `masked_names: frozenset[str] = field(default=frozenset(), repr=False, compare=False)` | `masked_names: frozenset[str] = field(default=frozenset(), compare=False)` | `test_results_without_a_stored_value_are_unchanged` |
| M13 | `src/probos/cognitive/provenance.py` | `masked_names=getattr(result, "masked_names", frozenset()),` | `masked_names=frozenset(),` | `test_the_tool_call_still_names_what_was_masked` |
| M14 | `src/probos/tools/oracle_query_tool.py` | `masked_names=frozenset().union(*(e.masked_names for e in envelopes)),` | `masked_names=frozenset(),` | `test_the_tool_call_still_names_what_was_masked` |
| M15 | `src/probos/tools/oracle_query_tool.py` | `masking_failed=any(e.masking_failed for e in envelopes),` | `masking_failed=False,` | `test_a_failed_pass_withholds_every_result` |
| M16 | `src/probos/security/secret_masking.py` | `cut_floor=self._floor if cut else 0` | `cut_floor=1 if cut else 0` | `test_the_beginning_of_a_value_at_a_cut` (`seven_stay`) |
| M17 | `src/probos/startup/cognitive_services.py` | `secret_masker_fn=secret_masker_fn,` | `secret_masker_fn=None,` | `test_a_started_runtime_masks_its_oracles_results` |
| M18 | `src/probos/runtime.py` | `secret_masker_fn=lambda: secret_masker_of(self),  # BF-1175 (#2313)` | `secret_masker_fn=None,  # BF-1175 (#2313)` | `test_a_started_runtime_masks_its_oracles_results` |
| M19 | `src/probos/cognitive/oracle_service.py` | `if outcome.failed:` | `if False:` | `test_a_failed_pass_withholds_every_result`, `test_a_pass_that_fails_late_withholds_every_result` (`reading_what_is_left`, `reading_the_next_result`) |
| M20 | `src/probos/cognitive/oracle_service.py` | `waiting += (*item, *item.values())` | `waiting += item.values()` | `test_a_value_that_is_a_metadata_name_withholds_that_result_only`, `test_a_value_that_yaml_puts_where_nothing_is_written_withholds_that_record_only` (`a_name_with_quotes`) |
| M21 | `src/probos/cognitive/oracle_service.py` | `except ValueError:  # an integer of more than` | `except KeyError:  # an integer of more than` | `test_odd_yaml_without_a_stored_value_is_shown` (`a_number_that_python_does_not_write`) |
| M22 | `src/probos/cognitive/oracle_service.py` | `return None  # BF-1175: an unknown type` | `continue  # BF-1175: an unknown type` | `test_a_metadata_value_of_an_unknown_type_withholds_that_result_only` |
| M23 | `src/probos/cognitive/oracle_service.py` | `if item is None or id(item) in seen:` | `if item is None or (id(item) in seen and not isinstance(item, str)):` | `test_what_yaml_repeats_by_alias_is_read_once` |
| M24 | `src/probos/cognitive/oracle_service.py` | `except Exception as exc:  # BF-1175: withhold` | `except TypeError as exc:  # BF-1175: withhold` | `test_a_failed_pass_withholds_every_result`, `test_a_pass_that_fails_late_withholds_every_result`, `test_without_a_worker_thread_every_result_is_withheld`, `test_the_masker_is_looked_up_at_each_query`, `test_while_there_is_no_masker_every_result_is_withheld`, `test_a_started_runtime_masks_its_oracles_results` |
| M25 | `src/probos/cognitive/oracle_service.py` | `except Exception as exc:  # BF-1175: withhold` | `except BaseException as exc:  # BF-1175: withhold` | `test_a_cancelled_query_is_cancelled` |
| M26 | `src/probos/cognitive/oracle_service.py` | `text[-_AGENT_SAMPLE_CHARS - 1:-_AGENT_SAMPLE_CHARS] == "\n"` | `len(text) >= _AGENT_SAMPLE_CHARS` | `test_a_text_narrower_than_the_cut_is_unchanged` (`semantic`) |
| M27 | `src/probos/security/secret_masking.py` | `length = table[length - 1]` | `length = 0` | `test_the_beginning_of_a_value_at_a_cut` (`a_value_that_repeats_itself`) |
| M28 | `src/probos/security/secret_masking.py` | `length = _cut_length(form, text[window:])` | `length = next((len(text) - at for at in range(window, len(text)) if form.startswith(text[at:])), 0)` | `test_the_work_at_a_cut_does_not_grow_with_its_square` |
| M29 | `src/probos/cognitive/oracle_service.py` | `raise LookupError("startup has not built the secret masker yet")` | `return results` | `test_the_masker_is_looked_up_at_each_query`, `test_while_there_is_no_masker_every_result_is_withheld`, `test_a_started_runtime_masks_its_oracles_results` |
| M30 | `src/probos/cognitive/oracle_service.py` | `_BETWEEN_TEXTS = "\ud800"` | `_BETWEEN_TEXTS = "\x00"` | `test_a_value_that_only_two_texts_together_would_spell_changes_nothing` |
| M31 | `src/probos/cognitive/oracle_service.py` | `if self._secret_masker_fn is None or not results:` | `if not results:` | `test_results_without_a_stored_value_are_unchanged` |
| control | `src/probos/cognitive/oracle_service.py` | `# BF-1175: what the masker walks` | `# BF-1175: what the masker reads` | `none` |

Under M1 `test_the_tool_call_still_names_what_was_masked` stays green, because the executor masks the text itself; under M2 it is red, because the second reading withholds the text. Under M5 the case `masking_the_metadata` stays green: the failed result has no output to unpack, and that error withholds everything too.

**No mutant drops the line of M23 as a whole:** the walk of `a_cycle` would not end.

Thirty-one mutants and the control. Round 2 adds M29 to M31 and lengthens the Red cells of M1 and M24. Every mutant boots the runtime once, because each runs the whole file; none is slow, though M1, M2, M17, M18, M24 and M29 also fail the case that boots a runtime, and M10 waits 5 seconds once.

**Campaign of record:** one run of the whole table and the control, on tree `33b74e151fbdab49ae18a849e45588b31761ebef`, with the sha256 of the six source files and T-1's file. It stays the record for a later tree in which those seven files are the same; a change to any of them needs the table again. Round 3's campaign is not the record: it ran on C1 tree `b379ae66e79905b829bc006bd1465a8c6d85c111`, before T-1 was changed, and met 30 of the 31 mutants and the control. M30 was not met: it turned no case red (section 5 says why).

## 7. Focused groups and checks

One process at a time (`-n 0`), each group a command.

| Group | Files |
|---|---|
| G1 the Oracle and its callers | `test_bf1175_oracle_results_are_masked`, `test_bf1169_oracle_needs_an_agent_id`, `test_ad677_context_provenance`, `test_ad1139_oracle_query_tool`, `test_ad1141_crew_loop_sigma`, `test_ad1294_read_provenance_rendering`, `test_ad1302_s1_claim_currency`, `test_ad1341_s2_inherited_label`, `test_ad1357_context_manifest`, `test_ad1390_call_turn_stages`, `test_ad1400_sa_the_oracle_reads_the_eventlog`, `test_ad462f_memory_refs`, `test_ad590_composite_score_floor`, `test_ad600_transactive_memory`, `test_ad607_memory_security`, `test_ad686_oracle_semantic_tier`, `test_ad688_oracle_graph_integration`, `test_ad692_classification_enforcement`, `test_ad695_ship_health_oracle`, `test_ad696_agentic_oracle_retrieval`, `test_ad725_dm_targeted_lookup`, `test_ad988_retrieval_reason`, `test_ad1138_records_semantic_index`, `test_bf1015_s2_cut_notices`, `test_bf675_oracle_tier5_sovereignty`, `test_bf679_oracle_records_reader_identity`, `test_bf684_records_index_coverage`, `test_bf950_oracle_result_age`, `test_memory_architecture` |
| G2 the masker and its seams | `test_ad1337_secret_masking`, `test_ad1337_executor_seam`, `test_ad1337_render_seam`, `test_ad1337_reflect_route`, `test_ad1337_per_run`, `test_ad1337_s6_guidance_evidence_and_inner_prompts`, `test_bf1139_mask_before_cut`, `test_bf1117_federation_ingress_masks_peer_results`, `test_ad1332_s2_turn_net_diff`, `test_ad1333_ship_call`, `test_ad1377_crew_issue_lookup` |
| G3 wiring and censuses | `test_ad1360_s1_cycle_trace`, `test_bf103_episode_id_mismatch`, `test_bf938_ad607_binding`, `test_bf1018_vessel_clock`, `test_ad1343_seam_registry`, `test_ad1270b_architecture_fitness`, `test_layer_boundaries`, `test_ad1179_tool_schema_golden` |
| G4 ledger (C2) | `test_ad1184_ad_ledger` |

**Census: what names the source files.** `test_ad1337_secret_masking.py:522` lists the modules that call the credential read: unchanged. `test_ad1302_s1_claim_currency.py:95-99` counts Oracle calls in `provenance.py` (2) and `oracle_query_tool.py` (1): unchanged. `test_ad590_composite_score_floor.py:295` reads `oracle_service.py` for one keyword that this change does not use. `test_ad1360_s1_cycle_trace.py:456-461` reads the one call of `init_cognitive_services`: still one, with one more keyword. `docs/development/architecture-baseline.yaml:613-621` lists `OracleService` for lines and methods already: the same triggers. Tests that read every file under `src/probos` were not opened one by one; the broad gate runs them.

**Repository checks:** `compileall`; `scripts/check_architecture_principles.py --check`; `scripts/check_seam_contracts.py --check`; `gen_ad_ledger.py --check` (C2). No configuration field changes.

**Reviewer's checklist (properties to verify).** (a) Every return of `query()` that can carry a result goes through `_masked`. (b) A result without a held value is the same object, except that a text of exactly a cut's width loses an end that is the beginning of one; and every failure of the pass, a getter that answers None included, withholds every result, while a cancellation goes on. No held value is found across two texts of a result. (c) `mask_text` without `cut`, and `mask_result`, give what they gave: `_substitute` returns the same text object when nothing occurs. (d) The two new fields are in no `repr()`, and in no text or answer that is shown. (e) No store object is changed by the pass. (f) No text claims that a password ProbOS does not hold is masked.

## 8. Pull request paragraph

> **Passwords and keys that ProbOS holds are masked in every Oracle result.** The Oracle handed on what its stores hold. The tool a crew member calls was covered by the tool executor, but the text put into a prompt before a reply, the lookups inside a reasoning chain, the direct-message lookup, `GET /oracle` and the shared rows of `/search` were not. The Oracle now masks each result as its last step, metadata included, with the ship's one masker. Record snippets are cut at 200 characters before the Oracle sees them, so the masker can also recognize a held value that such a cut split. A masked result is read once more; if a held value is still in it, for example in the name of a metadata field, that result is withheld. The labels travel with the result, so the tool call's audit event still names what was masked. If the pass itself fails, each result says that it was withheld, rather than that nothing was found. The same happens to a query that comes during startup, before the masker is built. The masker knows the values of 8 characters or more that ProbOS holds, as written, JSON-escaped, URL-encoded and in base64; a shorter one, or a password that ProbOS does not hold, is not recognized. Results without a held value are unchanged, with one exception: a complete text of exactly the cut's width (200 characters) that ends in the first 8 characters or more of a held value loses that end, because nothing tells it from a cut one. One limit is stated and not repaired: a result that the Oracle keeps for a later lookup by reference is not masked again if one of its texts becomes a held value afterwards; no code uses that lookup today. There is no new setting.
>
> **References:** BF-1175, the second and last slice of #2313. Recorded on #2333: the limit of the kept results, and three reads beside the Oracle that show stored text unmasked (two branches of the direct-message lookup and the proactive notebook read). Refs #2313.

## 9. The comment for the owning issue (after the merge; fill the brackets from the runs)

**For #2313, as its ending comment:**

> The second and last slice is merged. **All three "Done when" lines are met, the third with the reach stated below, and this issue ends here.**
>
> **Done:** the Oracle masks every result as its last step, metadata included, so the prompt text, the chain lookups, the direct-message lookup, `GET /oracle`, `/search` and the `oracle_query` tool all get masked text. [39] of the [47] new cases failed before the change, and each of [31] mutants turned the named tests red.
>
> **What "masked" means here:** every password and key of 8 characters or more that ProbOS holds, in the forms the masker knows (as written, JSON-escaped, URL-encoded and in base64). What ProbOS holds: the entries of the credential store, values handed to a tool for one session, environment variables with a secret's name, and the configured API keys. A shorter one is not masked. A password that ProbOS does not hold, for example one typed into a chat, is not recognized, and neither is an old one after it was changed. That is the rule at every place that masks.
>
> **Found on the way:** record snippets are cut at 200 characters before the Oracle sees them, so a key could have been shown in part. Such a part is now masked too; at most 7 characters of it can stay. A complete text of exactly that width that ends like the beginning of a held key is treated the same way, because the two look alike; every other result without a held value is unchanged.
>
> **What is withheld:** one result, when a held value cannot be masked in place (it stands in the name of a metadata field or is stored as a number, or masking itself would form another held value); every result of the query, when the masking pass fails, or when the query comes during startup, before the masker is built. Each says so.
>
> **Not here:** who may ask, for `GET /oracle`, `/recall` and `/search`, is #2322. Three reads beside the Oracle show stored text unmasked: two branches of the direct-message lookup (memories and records) and the proactive notebook read. They are recorded on #2333. And the Oracle can keep results for a later lookup by reference; such a result keeps the masking of its moment, so a text in it that becomes a held value afterwards would be shown. No code in the ship calls the method that hands out a kept result today. Whoever puts it to use should first let it mask a kept result again when the held values have changed; that is recorded on #2333 too.
>
> **References:** BF-1175, pull request [number], merge commit [commit].

The third "Done when" line is ticked. The orchestrator then ends #2313 and ticks the epic's checklist line `- [ ] #2313` on #2310.

## 10. Acceptance criteria

- [ ] **Issue line 3:** passwords and keys are masked in every result, for the values that ProbOS holds (T-1). Section 9 states that reach on the issue.
- [ ] **Issue lines 1 and 2** (met by the first slice) still hold: `test_bf1169_oracle_needs_an_agent_id` passes unchanged.
- [ ] R1 to R4 gave the named results; the mutation table held.
- [ ] `git diff --cached --stat` over C1 shows eight paths, and six under `src/`.
- [ ] The repository checks of section 7 and G4 pass.
- [ ] One full broad gate on the merged tree, then the pull request.
- [ ] #2313 is ended by the orchestrator after the merge, with the comment of section 9.
- [ ] Verify all changes comply with the Engineering Principles in `.github/copilot-instructions.md`.

**Counts for the build script:** 21 SEARCH/REPLACE blocks: 19 in `src/` (Q-1 three, Q-2 eight, Q-3 two, Q-4 two, Q-5 three, Q-6 one) and 2 trackers (Q-GK1, Q-GK2). One new file beside this contract (T-1). Generated files in C1: none. Date placeholders 2 in the tracker blocks. T-1 28 functions, 47 cases (39 red, 8 green); mutants 31 (M1 to M31), control 1, slow 0.

**Batching:** it can stand alone, one gate and one pull request. The batch AD-1438 + BF-1174 is in the base.

**What the Captain would notice:** where a stored password or key used to appear in `/search`, in a crew member's answer or in `GET /oracle`, it now reads `<secret:NAME>`, or the whole result reads "tool output withheld: secret masking failed" when the value cannot be masked in place. During a start a crew member may find Oracle text withheld, and can ask again. Everything else reads as before, but for the one exception of 2.2 (choice 2a), and there is nothing to set.

## 11. What this does not change

What the stores hold; how any tier is searched, scored and capped; graph expansion; who may ask; the memories that `/search` reads and masks itself; the executor's own pass; the masker's sources, forms and labels; `mask_text` for every caller that does not say `cut`; the timed stages of a direct message; any setting.

## 12. License posture

No dependency, lock file, model or vendored code moves. `THIRD_PARTY_LICENSES` is unaffected.

## 13. Verified Against Codebase (2026-12-30, tree `1aa24c1d23f04f9d14f9d1e707c310fb2cd6b63a`; `src/` and `tests/` as in `6b33df27`)

| Claim | Evidence |
|---|---|
| The one return that carries results; expansion and access policy before it | `cognitive/oracle_service.py:819`, `:831`, `:835`; `:720` returns an empty list |
| The later cuts and the cache | `cognitive/oracle_service.py:885`, `:952`, `:969` |
| A result's fields; `records_reader` as the pattern for a field that is not printed | `cognitive/oracle_service.py:44-58`; `cognitive/provenance.py:197`, `:221` |
| The direct-message lookup prints `repr()` | `cognitive/dm_targeted_lookup.py:214-217`, `:274` |
| The route shows metadata | `routers/system.py:747-755` |
| The executor masks, and adds a tool's own labels | `tools/executor.py:816-817`, `:1043-1076`, `:1660-1670` |
| `PreMaskedResult`, and `read_record` as its user with a getter | `security/secret_masking.py:103-113`; `tools/read_record_tool.py:178-183`, `:255-272` |
| `mask_result` leaves keys and bounds, and copies on change | `security/secret_masking.py:650-676` |
| The settle step for one text, and that it returns early without a hit | `security/secret_masking.py:285-296`; BF-1139's condition at `tests/test_bf1139_mask_before_cut.py:294-305` |
| What a form of a value can be; nothing limits its length | `security/secret_masking.py:139-166` |
| An integer that `str()` refuses, and alias graphs, reach a frontmatter | `knowledge/archive_promotion.py:109-126`; `utils/frontmatter.py:59-64` (an alias opens no level); PyYAML `constructor.py:249-250` (`0x`), `:294-300` (bytes), `:396-400` (sets), `composer.py:99-108` (a list may hold itself) |
| The keyword search returns the loaded frontmatter as it is | `knowledge/records_store.py:624-630` |
| What the other tiers put into metadata | `cognitive/oracle_service.py:1109-1115`, `:1298`, `:1326-1334`, `:1380-1384`, `:1524-1536`, `:1693-1705`, `:1763-1827`; `cognitive/observability/bridge.py:158-180` (event data, loaded JSON); `types.py:517` (`MemorySource` is a `str`) |
| The index's snippet has always been 200 wide | `git log -G"_RECORD_SNIPPET_CHARS = "` on `knowledge/semantic.py`: `200` from its first commit `ac7bbf542`, then the store's constant, `200` too |
| An agent's row ends with a line break and up to 200 characters of source | `knowledge/semantic.py:280-282`; its writers `:637-643`, `routers/chat.py:1630-1637` |
| `residue_after_masking` fails on a key that JSON refuses | `security/secret_masking.py:278-281` |
| The masker may run on any thread | `security/secret_masking.py:486-492` |
| The masker is built late; the getters beside it | `startup/finalize.py:1015-1055`, `:6302`; `runtime.py:3059`, `:3093`, `:3476`, `:3902` |
| The credential store's final path is set after the proactive loop starts and before the masker (round 2) | `startup/finalize.py:4874`, `:5157`, `:6300-6302` |
| The consumers before the masker, and that no step from a message to the Oracle asks for the end of startup (round 2) | `startup/finalize.py:6075`, `:6092`, `:6272`, `:4248-4257`; `mesh/intent.py:727`, `:749`, `:780`, `:811-818`, `:1979-2030`; `cognitive/queue.py:341-365`; `cognitive/cognitive_agent.py:8061`, `:12187-12215`, `:12566-12614` |
| What narrows the window (round 2), and that a failed deletion of a stream is only logged (round 3) | `startup/nats.py:58-75`; `mesh/nats_bus.py:1140-1187`, `:1180`, `:1212-1226`; `cognitive/cognitive_agent.py:6172`, `:12194`; `startup/finalize.py:6504` |
| The masker's floor of 8 characters (round 3) | `security/secret_masking.py:19-20`, `:48`, `:139-142`, `:501` |
| Oracle text goes into the prompt of a reply, which can quote it (round 3) | `cognitive/cognitive_agent.py:12584`, `:11777-11787` |
| Two getter seams withhold while the getter answers None (round 2) | `federation/bridge.py:1300-1327`; `cognitive/issue_lookup.py:225-233` |
| A production runtime always has a credential store and a registry (round 2) | `runtime.py:755`, `:763`; `startup/finalize.py:1029-1042` |
| A value that UTF-8 refuses fails the pass, so no pattern holds one (round 2) | `security/secret_masking.py:150-156` (`quote` and `encode`), `:639`, `:566-568` |
| A held value may contain a NUL (round 2) | `tests/test_ad1337_secret_masking.py:571-575` |
| The Oracle's one construction | `startup/cognitive_services.py:800-815`, called at `runtime.py:3108` |
| The stores' cuts | `knowledge/records_store.py:353`, `:628`; `knowledge/semantic.py:33`, `:282`, `:444`, `:473`, `:642`; `routers/chat.py:1636` |
| A row can be older than its record | `cognitive/oracle_service.py:290-300` |
| `cognitive` already imports the masker at module level | `cognitive/decomposer.py:18`, `cognitive/sub_tasks/query.py:17` |

## 14. Absence Verified (2026-12-30, same tree)

| Claim | Run | Found | Holds |
|---|---|---|---|
| The Oracle masks nothing | Grep `secret_masker_of`, `RouteTextMask(`, `secret_masker`, `mask_before_cut(` in `src/probos` | no line in `oracle_service.py`, `provenance.py` or `oracle_query_tool.py` | yes |
| No other caller | Grep `oracle_service`, `query_formatted`, `query_refs`, `/oracle`, `OracleResult`, `oracle.query` in `src/probos` | the callers of 2.1 and the four that run no query | yes |
| The HXI, scripts and configuration call none | Grep `OracleService`, `oracle_service`, `/oracle`, `oracle_query`, `query_formatted` in `ui/src`, `scripts`, `config` | `config/system.yaml:672`, `:676`: the switch of the tool | yes |
| The masker has no rule for the shape of a secret in free text | the whole of `secret_masking.py` | values from four sources; the name rules apply to environment variables | yes |
| The Oracle is constructed once in `src` | Grep `OracleService(` through the same search | `startup/cognitive_services.py:800` | yes |
| No test holds the signature of `mask_text` or of the Oracle | Grep `signature(` with those names in `tests` | `test_bf103_episode_id_mismatch.py:322` reads `init_cognitive_services` only | yes |
| No other writer of an agent's index row | Grep `index_agent(` and `source_snippet` in `src/probos` (round 1) | `knowledge/semantic.py:267`, `:637`; `routers/chat.py:1636` through `write_semantic` | yes |
| `date` and the new helpers' names are free in `oracle_service.py` | Grep `\bdate\b`, `outcome`, `except ValueError`, `except Exception as exc`, `waiting` in it (round 1); `_BETWEEN_TEXTS`, `LookupError` (round 2) | no line | yes |
| Nothing in `src` looks a kept reference up again (round 2) | Grep for calls of the method at `oracle_service.py:976` in `src/probos` | its definition, one comment (`:490`) and one docstring (`types.py:662`) | yes |
| Only the runtime gives the Oracle a getter, and no test builds one that answers None (round 2) | Grep `init_cognitive_services(`, `secret_masker = None`, `finalize_startup"` in `tests` | seven direct calls, none with the new argument; the tests that wrap `finalize_startup` call the real one; the doubles without a masker are not started runtimes | yes, for `T-1`'s neighbors that I read |

**Not verified:** nothing was run; the venv's exact Python version was not read (the project asks for 3.12 or later, which has the integer limit). I did not open every test that boots a runtime or scans `src/probos`. I did not follow the commons text of `crew_executor.py` or the results of the two agents' searches to every place that may mask them later. Round 2: I did not follow the tools that a proactive turn may call during startup, or the agent-work and continue-permit recovery (`finalize.py:6242`, `:6264`), to an Oracle query; choice 7 covers them whether they reach one or not.

## 15. Prior Art and Blind Spots

No outside search: this places an existing control of this repository (AD-1337) at one more seam. Used from inside: AD-1337 (the masker, and "withhold when a pass fails"), BF-1139 (mask before a cut; labels that travel in typed fields), BF-1015 (a snippet is a cut, and an index row can be stale), AD-1302 (a result field that is not printed), BF-294 (an empty answer must be true).

- **A correct result that is lost.** Two were found while drafting and are held by tests: the tool's audit event would have named nothing, and a new printed field would have changed the direct-message lookup for every result.
- **A weak password.** If a held value is an ordinary word of 8 letters or more, that word is masked wherever it stands, as at the other seams. If it were also the name of a metadata field, each result with that field would be withheld. The same holds for a held value of 8 digits or more that stands inside a time stamp or another number of the metadata. A better password is the cure.
- **A new kind of metadata.** A store that one day puts another type of object there gets its results withheld, which is seen at once, and not shown unread. The type then belongs in `_texts_in`.
- **A value that changes during a query.** Each reading takes the values of that moment. One that becomes known between the two readings of a result withholds it; one that becomes known after a result was read is masked from the next query on.
- **A lookup by a secret's words.** Graph expansion lower-cases the words of a stored text. A graph node that held a lower-case copy of a key would be shown, because the masker compares letters exactly. No writer of such a node is known.
- **Considered, deferred:** masking the text when it is stored; a rule for the shape of a key in free text. Both belong to AD-1337 and need the Captain's view of false hits.
