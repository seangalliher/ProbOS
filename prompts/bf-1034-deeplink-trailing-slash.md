# BF-1034: the tray host accepts a deep link with one trailing slash, the form Windows hands it (`probos://chat/`) (#1992)

**Drafted by:** claude-architect (Claude Code, Opus 5.5, bridge), 2026-12-13
**Revised by:** claude-architect (Claude Code, Opus 5.5, bridge), 2026-12-13 (review round 1: F2 consumer premise, F3 reason claim, T8; see "Revision 2026-12-13" at the end)
**Number:** BF-1034
**Status:** Built on main `0fb7324149e6521d9b999f6199aa8abef0bbfe5a` (after BF-1052 merged); amended after review rounds 1 and 2 (see "Revision 2026-12-13" at the end)
**Base read:** main `1522552a9e686427b982b4fd5c6334279a5a9da4` (holds #2116 N2's merge). The merged head after BF-1052 will differ; BF-1052 touches no file under `desktop/` (its contract, section 6: `src/probos/acm.py` and one new Python test), so the two blocks below should apply unchanged. The build re-runs section 12 first.
**Number source:** allocated by the orchestrator (issue #1992 title). `scripts/ad_ceiling.py` was not run for it, by instruction. Code and test comments cite `BF-1034 (#1992)`.
**Dependencies:** none for the code and the test. BF-1052 shares only the tracker files (`PROGRESS.md`, `DECISIONS.md`, the generated ledger pair) with this change, so the tracker commit is built on BF-1052's merged head.
**Estimated tests:** 8 new vitest cases in the existing `desktop/src/main/deepLink.test.ts` (12 -> 20 in the file; the `desktop` suite 85 -> 93 by a static count of `it(` calls, not by a run). No existing test changes. No Python test changes.
**Scope:** one PR, three commits: this prompt; the code and test (section 6); the trackers (section 14). One production block in one file (`desktop/src/main/deepLink.ts`), one edit block in one test file. No config field, IPC channel, route, event, `ui/` file, `package.json` or lock change.
**Line endings:** `git ls-files --eol` shows `i/lf w/crlf` for `desktop/src/main/deepLink.ts` and `desktop/src/main/deepLink.test.ts`. The blocks below are LF; match after normalising line endings. Every line of both SEARCH texts is ASCII. This contract is ASCII and LF.
**Design verdict:** `Design: holds`. One `if` that pops a single trailing empty segment, placed after the split and before the existing per-segment check; every other rule of the parser runs unchanged, and every route it can newly return is a route it already returns for the same link without the slash.

## 1. Problem

`parseDeepLink` (`desktop/src/main/deepLink.ts:44-109`) does not use `new URL()`. It strips the literal prefix `probos://` (`:62`, `raw.slice("probos://".length)`), splits the remainder at the first `?` into `pathPart` and `queryPart` (`:67-69`), and then (`:80-85`):

```ts
  const segments = pathPart.split("/");
  for (const seg of segments) {
    if (!SEGMENT_RE.test(seg)) {
      return { ok: false, reason: "bad-path-segment" };
    }
  }
```

`SEGMENT_RE` is `/^[a-zA-Z0-9_-]+$/` (`:19`): one or more characters, so an empty segment fails. For `probos://chat/`, `pathPart` is `"chat/"`, its split is `["chat", ""]`, and the empty last segment rejects the whole link as `bad-path-segment`. For `probos://chat`, `pathPart` is `"chat"`, the split is `["chat"]`, and the route is `/chat` (`:107`). The "host" of a host-only link is simply the first path segment: the parser has no notion of host.

All three delivery paths reach the same function through `handleDeepLinkArg` (`desktop/src/main/index.ts:411-419`):

| Path | Where | What reaches `parseDeepLink` |
|---|---|---|
| Windows protocol launch while the tray host runs (second instance) | `index.ts:438-448`: `decideSecondInstanceAction(argv)` (`singleInstance.ts:22-30`) -> `findDeepLinkInArgv` (`deepLink.ts:115-122`) returns the first `probos://` argv token unchanged -> `handleDeepLinkArg` | the raw token, as Windows wrote it |
| Cold start from a URL (first instance) | `index.ts:650-655`: every `process.argv.slice(1)` token starting `probos://` -> `handleDeepLinkArg` | the raw token |
| macOS `open-url` | `index.ts:451-454` | the URL string |

On rejection, `index.ts:414` logs `deep-link rejected; no-op` with `{ raw, reason }`, which is the issue's line (`raw=probos://chat/ reason=bad-path-segment`). Note that in the second-instance path the window is shown and focused before the parse (`index.ts:440-444`), so a rejected link raises the tray host's window but does not route it; on cold start the host starts on its default URL.

Which layer adds the slash is not settled here and does not need to be: the issue observed `raw=probos://chat/` from `Start-Process "probos://chat"`, and an independent report (section 13) shows browsers insert a slash before `?` in a custom-scheme link (`capture/?x=y`). The parser must accept the one-slash form whichever layer writes it.

**Severity P3.** Every `probos://` link opened from Windows (browser, shortcut, `Start-Process`) does not route, which is the main way a link arrives (issue body). No data, security or audit effect: the link is refused, the window still opens, and nothing wrong is routed. Pre-existing since AD-759 v1 (`git log` on both files shows only `67c97b19f`).

**The issue text is right** on cause and location; its `:80-85` matches this base.

## 2. Solution

After the split (`:80`) and before the per-segment loop (`:81`), drop the last segment if, and only if, it is empty:

```ts
  if (segments[segments.length - 1] === "") {
    segments.pop();
  }
```

Every other check stays where it is and runs on the same input as today: length, control characters, shell metacharacters, scheme (`:45-59`), the empty-path checks (`:63-65`, `:71-73`), the traversal check on the unmodified `pathPart` (`:76-78`), the per-segment check (now on the segments left after the drop), the query check (`:88-105`), and the route builder (`:107`). Because the drop happens after `queryIdx` has split off the query, `probos://chat/?x=y` drops the slash before the query and keeps the query.

Rejected, one line each:
- Strip one trailing `/` from the `pathPart` or `rest` string: if placed before the empty-path check (`:71`) it turns `probos:///` from `bad-path-segment` into `empty-path`, a changed audit reason (mutants M4, M9 pin the reason); the segment form needs no ordering argument.
- `segments.filter((s) => s !== "")`: accepts `probos://chat//x`, which the Captain's direction keeps refused.
- Re-implement on WHATWG `new URL()`: changes what is accepted in ways the issue does not ask (percent-decoding, host handling for a non-special scheme), a rewrite of a security filter for a one-line bug.
- Loosen `SEGMENT_RE` to `*`: accepts every empty segment (M11).
- Normalise in `findDeepLinkInArgv` or `handleDeepLinkArg`: would miss the other entry paths, or split the rule across two files; the parser is the single filter.

## 3. Decisions

- **D1. Exactly one trailing empty segment is dropped**, after the query is split off: `probos://chat/` -> `/chat`; `probos://chat/agent_1/` -> `/chat/agent_1`; `probos://chat/?x=y` -> `/chat?x=y`. `probos://chat/?` -> `/chat` follows (an empty query is dropped today: `probos://chat?` -> `/chat`, `:89`), not tested.
- **D2. Everything refused today stays refused unless it is one of the newly accepted links. Its reason is unchanged, except for a link that the base refused as `bad-path-segment`, whose path is valid once its last empty segment is dropped and whose query is malformed: it is now refused as `bad-query-pair`, the reason its slash-less form gets.** Every check before the segment loop sees the input it saw before, and the only refusal after the loop is the query check (`:89-105`), so `bad-query-pair` is the only reason that can change.

| Input | Base | After | Why |
|---|---|---|---|
| `probos://briefing/?date`, `probos://chat/?x=y/` | `bad-path-segment` | `bad-query-pair` | the drop lets the query check run, as it runs for `probos://briefing?date` and `probos://chat?x=y/` (both `bad-query-pair` at the base); T8 pins it. The orchestrator's differential probes found no other reason change (section 10) |
| `probos://chat//x` | `bad-path-segment` | `bad-path-segment` | last segment `x` is not empty: no drop; the middle `""` fails |
| `probos:///` (a path of only `/`) | `bad-path-segment` | `bad-path-segment` | split `["", ""]`, drop -> `[""]`, fails |
| `probos://chat//` | `bad-path-segment` | `bad-path-segment` | split `["chat", "", ""]`, drop -> `["chat", ""]`, fails |
| `probos:///?x=y` | `bad-path-segment` | `bad-path-segment` | as `probos:///` |
| `probos://` , `probos://?x=y` | `empty-path` | `empty-path` | `:63`, `:71`, before the drop |
| `probos://chat/#top` | `bad-path-segment` | `bad-path-segment` | last segment `#top` is not empty; fragments are not parsed today and stay refused |
| `probos://../`, `probos://chat/../` | `traversal` | `traversal` | `:76` runs on the unmodified `pathPart`, before the drop |
| control, shell, over-length, `http://` | as today | as today | `:45-59`, before the drop, on the raw string |

- **D3. The route is built as today** (`:107`) from the segments left after the drop and the validated query; no new format.
- **D4. Logs and reasons do not change.** `index.ts:414` and `:417` are untouched; the rejected line still logs the raw string; no new reason value. A link accepted after the fix logs `deep-link accepted; routing` with the dropped-slash route, the issue's smoke line. The window then loads `${runtimeUrl}/chat#compact` (`index.ts:111-117`, `:204-205`), which the runtime answers with 404 `{"detail":"Not Found"}`: its HXI mount (`src/probos/api.py:461`, `html=True`) has no fallback for a path that is not a file. That is a separate, pre-existing defect (#2138, section 13 blind spot 4), outside this fix.
- **D5. Fragments are not part of this fix.** The request mentions "before the query and the fragment": the parser has no fragment handling and refuses `#` in any segment or query value (`SEGMENT_RE`, `QUERY_KEY_VALUE_RE`, `:19-20`). T7 pins that the trailing-slash form does not change it.
- **D6. Invariant.** For every link L, the fixed parser gives the base's answer, except where L's path part ends in `/` and the base refused L as `bad-path-segment`. That link is parsed again without its last (empty) segment and gets the answer of the rest: accepted, with the route its slash-less form gives; or refused as `bad-query-pair`, as its slash-less form is; or still refused as `bad-path-segment`, because the rest of the path is empty, as in `probos:///` (its slash-less form `probos://` is `empty-path`, so there the answer is not the slash-less form's), or holds another empty or invalid segment. No route string can be produced that the base could not already produce, so no consumer can see a new route (section 4). That does not make every route usable: the HXI routes the tray host names (`/chat`, `/briefing`, `/capture`, `/settings`) answer 404 at the runtime today (D4).

## 4. Consumers

Enumerated (section 10):

| Reader | What it does with the result | Can it now behave differently? |
|---|---|---|
| `handleDeepLinkArg` (`index.ts:411-419`) | logs rejection with `raw` and `reason`, or logs acceptance and calls `showAndRoute(route)` | yes, intended: a trailing-slash link now logs acceptance and routes |
| `showAndRoute` (`index.ts:186-211`) | `urlForViewMode(viewMode, route)` (`:111-117`) -> `${runtimeUrl}${route}${hash}` -> `mainWindow.loadURL` | only for the newly accepted links, and only with a route the base already produces for the slash-less form (D6) |
| runtime HXI mount (`src/probos/api.py:461`, `CacheAwareStaticFiles(..., html=True)`) | answers the GET for `${runtimeUrl}${route}` | no change in its behaviour, but it answers 404 for `/chat`, `/chat/agent_1`, `/chat?x=y`, `/briefing`, `/briefing?date=today`, `/capture` and `/settings` (probes, section 10), while a route that is also a runtime endpoint (`/docs`, `/redoc`, `/openapi.json`) is answered. This premise was false in the first draft ("the runtime serves the same `index.html` on every path", `index.ts:112-113`); it is pre-existing and filed as #2138 |
| renderer (`ui/`, the HXI) | would read only `location.hash` (`#compact`, `#view=<id>`); `ui/src` holds no `probos://` string and no path routing (Grep, section 11) | no |
| preload / IPC | `desktop/src/preload/index.ts:50-55` names a `route` for notifications only; no IPC carries the parsed deep-link route | no |
| `findDeepLinkInArgv`, `decideSecondInstanceAction` | return the raw token; do not parse | no |
| Python tests and scripts | none read `deepLink.ts` or its test (section 11) | no |

## 5. Tests

Edits to the existing `desktop/src/main/deepLink.test.ts` (P-T-1): eight `it` cases appended inside `describe("parseDeepLink", ...)`, after the last case (`:64-68`). Each asserts the whole result with `toEqual` and the expected value written out (stricter than the file's existing `if (r.ok) expect(...)` form, which passes silently on the wrong branch after its first `expect`).

| # | Name | Asserts | Cases |
|---|---|---|---|
| T1 | `BF-1034: accepts probos://chat/ (one trailing slash) as route /chat` | `{ ok: true, route: "/chat" }` | 1 |
| T2 | `BF-1034: accepts probos://chat/agent_1/ as route /chat/agent_1` | `{ ok: true, route: "/chat/agent_1" }` | 1 |
| T3 | `BF-1034: accepts probos://chat/?x=y as route /chat?x=y` | `{ ok: true, route: "/chat?x=y" }` | 1 |
| T4 | `BF-1034: still rejects an empty middle segment: probos://chat//x` | `{ ok: false, reason: "bad-path-segment" }` | 1 |
| T5 | `BF-1034: still rejects a path of only a slash: probos:///` | `{ ok: false, reason: "bad-path-segment" }` | 1 |
| T6 | `BF-1034: drops only one trailing slash: probos://chat// is rejected` | `{ ok: false, reason: "bad-path-segment" }` | 1 |
| T7 | `BF-1034: still rejects a fragment after the trailing slash: probos://chat/#top` | `{ ok: false, reason: "bad-path-segment" }` | 1 |
| T8 | `BF-1034: the query check still runs after the drop: probos://briefing/?date` | `{ ok: false, reason: "bad-query-pair" }` (the answer the existing case gives `probos://briefing?date`) | 1 |

Expected: **8 new cases; 20 in the file** (18 under `parseDeepLink`, 2 under `findDeepLinkInArgv`); the `desktop` suite 85 -> 93 (static count, section 10).

**Red on the base** (only P-T-1 applied): T1, T2, T3 and T8 fail (each receives `{ ok: false, reason: "bad-path-segment" }`), 16 pass. T4, T5, T6 and T7 pass on the base: they are guards for D2 (T4 the middle empty segment, T5 the path of only `/` and its reason, T6 the one-not-two rule, T7 fragments). T8 is the D2 reason change, pinned as a whole result. Run by the orchestrator (2026-12-13, a scratch worktree): the amended test file over the unchanged base, 20 tests, 4 failed (T1, T2, T3, T8) and 16 passed; over the code change, 20 passed, and the `desktop` suite 93 passed in 10 files. The first candidate (head `594b640b`) had T1 to T7 (3 failed and 16 passed at the base, 19 passed at the head); T8 is added in a repair.

**Why a test that stops at a boundary would not do.** The defect is the parser's answer to the exact string Windows writes; the tests feed that string to the real function. The parse-to-route seam is a direct call (`index.ts:412-418`), with no transformation between the parser's route and `showAndRoute`; the Electron side is not unit-testable here (`index.ts` imports `electron`), which is why the live check (section 14) exists.

**Verification commands** (Windows PowerShell, from the build worktree's root; this worktree has no `desktop\node_modules`, the main checkout's `D:\ProbOS\desktop\node_modules` exists):

```
cmd /c mklink /J desktop\node_modules D:\ProbOS\desktop\node_modules
cd desktop
npx vitest run src/main/deepLink.test.ts
npx vitest run
npx tsc --noEmit -p tsconfig.json
npm run build
cd ..
cmd /c rmdir desktop\node_modules
```

- The junction needs no administrator rights and no second install; `node_modules/` is ignored (`.gitignore:60`), so it cannot be committed. Remove it with `cmd /c rmdir` (removes the link only). Never `Remove-Item -Recurse` on it: that can delete the main checkout's packages through the link.
- The main checkout's packages were installed from its own lock. Confirm the two locks match first: `git diff --stat <main checkout HEAD> HEAD -- desktop/package-lock.json` (empty = same). If they differ, a local result is advisory and CI is the authority.
- `package.json:12-18` has no typecheck script. `npx tsc --noEmit -p tsconfig.json` is the type check (`tsconfig.json:2-19`, `strict`, `noUnusedLocals`); run it on the base first and compare: only new errors in the two touched files count. `npm run build` (`electron-vite build`) transpiles without type checking; CI runs it.
- **CI** (`.github/workflows/ci.yml:159-185`, job `desktop-tests`, ubuntu, Node 22): `npm ci --ignore-scripts`, `npm run test` (`vitest run`, `include: ["src/**/*.test.ts"]`, `vitest.config.ts:6`), `npm run build`. It is the authoritative run for this change.
- **The canonical Python gate** (`scripts/run_test_gate.py`): code under `desktop/` cannot affect it (no Python test or script reads `desktop/src`, section 11). It is still required once, before push, by the standing order (no exemption for non-Python changes in `.github/agents/orchestrator.agent.md`, Grep in section 11), and it is not vacuous here: commit 3 edits `PROGRESS.md`, `DECISIONS.md` and the generated ledger pair, which Python tests read (`tests/test_bf1049_progress_entry_sections.py:305-327` indexes the repository's own `PROGRESS.md` and requires its newest bold column-0 entry to be read by its headline; `tests/test_ad1184_ad_ledger.py`). Run it per **Gate, Batch and Push**, with `--receipt`, after `scripts/gen_ad_ledger.py --check` is green.

**None of these commands was run by this draft** (the bridge permits neither `npx`, `npm` nor `node`); no output is claimed.

**Diff Reviewer properties:**
1. `parseDeepLink` drops at most one segment, only when the last segment of `pathPart.split("/")` is the empty string, and only after the split; no other segment is removed or altered.
2. Every check that existed runs on the same input as at the base: the raw-string checks, both `empty-path` checks, the traversal check on the unmodified `pathPart`, and the query check; `probos:///` still returns `bad-path-segment`, not `empty-path`.
3. The route is still `/${segments.join("/")}${renderedQuery}`; the query is kept for the trailing-slash form.
4. No reason string, log line, export, signature, `SEGMENT_RE` or `QUERY_KEY_VALUE_RE` changes; `index.ts`, `singleInstance.ts`, `preload/` and `ui/` are untouched.
5. The comment at the drop cites `BF-1034 (#1992)` and names what stays refused.
6. The eight tests assert whole results with written-out values; T4 to T7 pass on the base (guards), T1 to T3 and T8 fail on it.
7. No Captain-facing text (PROGRESS entry, PR body, live check) promises that the window shows the HXI after an accepted link; each says that the HXI route a link names (`/chat`) answers 404 until #2138 is fixed.

## 6. Implementation

Commit plan: commit 1 is this prompt; commit 2 is P-DL-1 and P-T-1; commit 3 is the trackers (section 14).

### Section 1 (commit 2): `desktop/src/main/deepLink.ts`

**P-DL-1** (`desktop/src/main/deepLink.ts`)

SEARCH:
```ts
  const segments = pathPart.split("/");
  for (const seg of segments) {
    if (!SEGMENT_RE.test(seg)) {
      return { ok: false, reason: "bad-path-segment" };
    }
  }
```
REPLACE:
```ts
  const segments = pathPart.split("/");
  // BF-1034 (#1992): Windows' protocol launch hands over `probos://chat/` for a link opened as
  // `probos://chat`, and browsers write `probos://chat/?x=y`. Drop ONE trailing empty segment, after
  // the query was split off, so both route as their slash-less form. Every other empty segment is
  // still refused below: `probos://chat//x`, `probos://chat//`, and a path of only `/` (`probos:///`
  // splits to ["", ""] and keeps [""]). pathPart is non-empty here (checked above), so segments is
  // never left empty, and the traversal check above has already seen the unmodified pathPart.
  if (segments[segments.length - 1] === "") {
    segments.pop();
  }
  for (const seg of segments) {
    if (!SEGMENT_RE.test(seg)) {
      return { ok: false, reason: "bad-path-segment" };
    }
  }
```

### Section 2 (commit 2): `desktop/src/main/deepLink.test.ts`

**P-T-1** (`desktop/src/main/deepLink.test.ts`)

SEARCH:
```ts
  it("rejects malformed query without =", () => {
    const r = parseDeepLink("probos://briefing?date");
    expect(r.ok).toBe(false);
    if (!r.ok) expect(r.reason).toBe("bad-query-pair");
  });
});
```
REPLACE:
```ts
  it("rejects malformed query without =", () => {
    const r = parseDeepLink("probos://briefing?date");
    expect(r.ok).toBe(false);
    if (!r.ok) expect(r.reason).toBe("bad-query-pair");
  });

  // BF-1034 (#1992): Windows hands the tray host `probos://chat/`. One trailing empty segment is
  // dropped; every other empty segment stays refused, and so does a link refused for another reason.
  it("BF-1034: accepts probos://chat/ (one trailing slash) as route /chat", () => {
    expect(parseDeepLink("probos://chat/")).toEqual({ ok: true, route: "/chat" });
  });

  it("BF-1034: accepts probos://chat/agent_1/ as route /chat/agent_1", () => {
    expect(parseDeepLink("probos://chat/agent_1/")).toEqual({
      ok: true,
      route: "/chat/agent_1",
    });
  });

  it("BF-1034: accepts probos://chat/?x=y as route /chat?x=y", () => {
    expect(parseDeepLink("probos://chat/?x=y")).toEqual({
      ok: true,
      route: "/chat?x=y",
    });
  });

  it("BF-1034: still rejects an empty middle segment: probos://chat//x", () => {
    expect(parseDeepLink("probos://chat//x")).toEqual({
      ok: false,
      reason: "bad-path-segment",
    });
  });

  it("BF-1034: still rejects a path of only a slash: probos:///", () => {
    expect(parseDeepLink("probos:///")).toEqual({
      ok: false,
      reason: "bad-path-segment",
    });
  });

  it("BF-1034: drops only one trailing slash: probos://chat// is rejected", () => {
    expect(parseDeepLink("probos://chat//")).toEqual({
      ok: false,
      reason: "bad-path-segment",
    });
  });

  it("BF-1034: still rejects a fragment after the trailing slash: probos://chat/#top", () => {
    expect(parseDeepLink("probos://chat/#top")).toEqual({
      ok: false,
      reason: "bad-path-segment",
    });
  });

  // A malformed query after the dropped slash is still refused, as it is without the slash:
  // `probos://briefing?date` is `bad-query-pair` (the case above), and so is the slash form.
  it("BF-1034: the query check still runs after the drop: probos://briefing/?date", () => {
    expect(parseDeepLink("probos://briefing/?date")).toEqual({
      ok: false,
      reason: "bad-query-pair",
    });
  });
});
```

**Core and scaffolding.** Core: the eight inputs, the expected results, and `toEqual` on the whole result. Scaffolding a Builder may adapt without a contract change: the comment wording and line wrapping.

## 7. Mutation table (to execute; not run)

Standards (`docs/development/engineering-principles.md:41-47`): run the unmutated baseline first (`npx vitest run src/main/deepLink.test.ts` in `desktop`) and abort if it is red; mutate in place with a `.mutbak` sibling and restore in `finally`; each anchor is one line (a CRLF working tree); an anchor not found is INERT, not killed; a timeout is INVALID. **Campaign of record:** none yet. Whoever runs this table first records the base tree and the sha256 of `desktop/src/main/deepLink.ts` and `desktop/src/main/deepLink.test.ts`; a Builder whose files match does not repeat it. The "killed by" column is a hand trace of the assertions, to be confirmed by the run.

M1 to M3, M6 to M8 and M10 are in P-DL-1's REPLACE text; M4, M5, M9 and M11 to M14 are on unchanged lines of `deepLink.ts` (`:68`, `:107`, `:62`, `:19`, `:94`, `:69`); they show the boundaries are pinned. M13 and M14 (revision 2026-12-13) pin T8: M13 is the mutant only T8 kills (query pairs without `=` tolerated when a segment was dropped); M14 drops the query of a slash form, which T3 also kills.

| # | Mutant | Killed by |
|---|---|---|
| M1 | drop removed: `    segments.pop();` -> `    // segments.pop();` | T1, T2, T3 |
| M2 | two segments dropped: `if (segments[segments.length - 1] === "") {` -> `while (segments[segments.length - 1] === "") {` | T5 (`[]` -> accepted as route `/`), T6 (accepted as `/chat`) |
| M3 | the empty segment tolerated everywhere: `const segments = pathPart.split("/");` -> `const segments = pathPart.split("/").filter((seg) => seg !== "");` | T4 (accepted `/chat/x`), T5 (accepted `/`), T6 (accepted `/chat`) |
| M4 | the drop applied before the check that refuses `probos:///` (`:68`): `const pathPart = queryIdx === -1 ? rest : rest.slice(0, queryIdx);` -> `const pathPart = (queryIdx === -1 ? rest : rest.slice(0, queryIdx)).replace(/\/$/, "");` | T5 (reason `empty-path`, not `bad-path-segment`), T6 (accepted `/chat`) |
| M5 | the query lost (`:107`): `` const route = `/${segments.join("/")}${renderedQuery}`; `` -> `` const route = `/${segments.join("/")}`; `` | T3; existing `accepts a probos://briefing?date=today link` |
| M6 | the query form forgotten: `if (segments[segments.length - 1] === "") {` -> `if (queryPart.length === 0 && segments[segments.length - 1] === "") {` | T3 |
| M7 | any last segment dropped: `if (segments[segments.length - 1] === "") {` -> `if (segments.length > 0) {` | existing `accepts a simple probos://chat link` (route `/`), existing `accepts multi-segment paths like probos://chat/agent_1` (route `/chat`) |
| M8 | the first segment dropped: `    segments.pop();` -> `    segments.shift();` | T1 (`["chat", ""]` -> `[""]`, refused), T2 (`["agent_1", ""]`, refused), T3 |
| M9 | the drop applied to the raw remainder before the empty-path check (`:62`): `const rest = raw.slice("probos://".length);` -> `const rest = raw.slice("probos://".length).replace(/\/$/, "");` | T5 (reason `empty-path`) |
| M10 | a length guard added: `if (segments[segments.length - 1] === "") {` -> `if (segments.length > 1 && segments[segments.length - 1] === "") {` | **survivor by design**: equivalent; `pathPart` is non-empty at `:71`, so an empty last segment implies at least two |
| M11 | the empty segment tolerated by the pattern (`:19`): `const SEGMENT_RE = /^[a-zA-Z0-9_-]+$/;` -> `const SEGMENT_RE = /^[a-zA-Z0-9_-]*$/;` | T4, T6; T5 (`[""]` accepted as `/`) |
| M12 | a fragment character admitted (`:19`): `const SEGMENT_RE = /^[a-zA-Z0-9_-]+$/;` -> `const SEGMENT_RE = /^[a-zA-Z0-9_#-]+$/;` | T7 |
| M13 | a pair without `=` tolerated after the drop (`:94`): `      if (eqIdx === -1) {` -> `      if (eqIdx === -1 && segments.length === pathPart.split("/").length) {` | T8 only (`date` -> key `dat`, value `date`: accepted `/briefing?dat=date`); the existing `rejects malformed query without =` has no drop and still passes |
| M14 | the query ignored after a trailing slash (`:69`): `const queryPart = queryIdx === -1 ? "" : rest.slice(queryIdx + 1);` -> `const queryPart = queryIdx === -1 \|\| rest[queryIdx - 1] === "/" ? "" : rest.slice(queryIdx + 1);` | T8 (accepted `/briefing`), T3 (route `/chat`, not `/chat?x=y`). The table escapes the pipe: the edit's operator is a plain `\|\|` (logical or), with no backslash |

Also survivors by design: the wording of the comments.

## 8. What This Does NOT Change

- Every other rule of `parseDeepLink` (length, control, shell, scheme, empty path, traversal, query), `SEGMENT_RE`, `QUERY_KEY_VALUE_RE`, `MAX_DEEP_LINK_LENGTH`, the reason strings, the `DeepLinkResult` types; `findDeepLinkInArgv`.
- `desktop/src/main/index.ts` (the log lines at `:414`, `:417`, `showAndRoute`, `urlForViewMode`, protocol registration), `singleInstance.ts`, `preload/`, every other `desktop` module and test, `package.json`, `package-lock.json`, `tsconfig.json`, `vitest.config.ts`, the CI workflow.
- Everything under `ui/` (HXI lane), every Python module, config model, route, event and test. Fragment support (D5). Which layer writes the trailing slash. The runtime's 404 for the HXI routes the tray host names and the macOS `open-url`-before-ready path (#2138): `src/probos/api.py`, `index.ts` and `ui/` stay untouched. The live data directory is not read or written.

## 9. Acceptance Criteria

- Red first: with only P-T-1 applied, T1, T2, T3 and T8 fail and T4 to T7 pass; then P-DL-1 is applied and the file's 20 cases pass.
- The issue's acceptance: `probos://chat/` -> `/chat`, `probos://chat/agent_1/` -> `/chat/agent_1`, `probos://chat/?x=y` -> `/chat?x=y` (T1 to T3); `probos://chat//x` and a path of only `/` refused (T4, T5); everything refused today still refused unless it is one of the newly accepted links (the existing ten `parseDeepLink` cases unchanged and green, T6, T7), with its reason unchanged except the D2 class (T8).
- `npx vitest run` in `desktop` is green (93 cases expected); `npx tsc --noEmit -p tsconfig.json` shows no new error in the two touched files; `npm run build` succeeds; CI's `desktop-tests` job is green.
- M1 to M9 and M11 to M14 are killed; M10 survives by design.
- #2138 is filed before the PR is opened, and every `#2138` in this contract and its tracker text is replaced with its number.
- The tracker commit leaves `scripts/gen_ad_ledger.py --check` green; the broad gate (`scripts/run_test_gate.py --label <issue> --receipt logs/gates/<issue>.receipt.json`) is green on the committed tree.
- Verify all changes comply with the Engineering Principles in `.github/copilot-instructions.md`.
- **License posture:** no new dependency; the test imports only `vitest` and `./deepLink`, as today.

## 10. Verified Against Codebase (2026-12-13, base `1522552a9e686427b982b4fd5c6334279a5a9da4`)

`git rev-parse HEAD` = `1522552a9e686427b982b4fd5c6334279a5a9da4`. Line numbers are this base's.

```
Read desktop/src/main/deepLink.ts (123 lines)
  19:  const SEGMENT_RE = /^[a-zA-Z0-9_-]+$/;
  20:  const QUERY_KEY_VALUE_RE = /^[a-zA-Z0-9_-]+$/;
  22:  const CONTROL_CHAR_RE = /[\u0000-\u001f\u007f]/;
  26:  const SHELL_METACHAR_RE = /[`$|<>;\\'"*\s]/;      (no `#`, `?`, `=`, `/`)
  44:  export function parseDeepLink(raw: string): DeepLinkResult {
  62:  const rest = raw.slice("probos://".length);
  63-65: if (rest.length === 0) -> "empty-path"
  67-69: queryIdx / pathPart / queryPart
  71-73: if (pathPart.length === 0) -> "empty-path"
  76-78: pathPart.split("/").some((seg) => seg === "..") -> "traversal"
  80-85: segments loop -> "bad-path-segment"           (the issue's :80-85)
  89:  if (queryPart.length > 0) {
  107: const route = `/${segments.join("/")}${renderedQuery}`;
  115-122: findDeepLinkInArgv returns the raw token

Read desktop/src/main/deepLink.test.ts (82 lines)
  9-13:  probos://chat -> /chat
  15-19: probos://briefing?date=today -> /briefing?date=today
  21-25: probos://chat/agent_1 -> /chat/agent_1
  27-68: traversal, over-length, http, control, shell, probos://, query without =
  64-69: the last parseDeepLink case and the describe's closing "});"  (P-T-1 SEARCH)
  71-81: findDeepLinkInArgv, 2 cases
  No case with a trailing slash.

Grep "parseDeepLink|findDeepLinkInArgv|deep-link" desktop (not node_modules)
  index.ts:33   import { parseDeepLink } from "./deepLink.js";
  index.ts:412  const parsed = parseDeepLink(raw);
  index.ts:414  logWarn("deep-link rejected; no-op", { raw, reason: parsed.reason });
  index.ts:417  logInfo("deep-link accepted; routing", { route: parsed.route });
  singleInstance.ts:9, :25  findDeepLinkInArgv(argv)
  (plus the test file and doc comments)

Read desktop/src/main/index.ts
  111-117  urlForViewMode(mode, route = "/") -> `${getRuntimeUrl()}${route}${hash}`
  186-211  showAndRoute(route) -> mainWindow.loadURL(urlForViewMode(viewMode, route))
  411-419  handleDeepLinkArg
  438-448  second-instance: show/focus, then handleDeepLinkArg(action.forwardedDeepLink)
  451-454  open-url -> handleDeepLinkArg(url)
  650-655  cold start: process.argv.slice(1) tokens starting probos:// -> handleDeepLinkArg

Read desktop/src/main/singleInstance.ts:22-30   decideSecondInstanceAction -> findDeepLinkInArgv(argv)
Grep "route" desktop/src/preload/index.ts       50-55: notification `route?` only
Grep "new URL\(" desktop/src
  index.ts:339, index.ts:557, runtimeConfig.ts:42   (none in deepLink.ts)

git ls-files --eol desktop/src/main/deepLink.ts desktop/src/main/deepLink.test.ts desktop/tsconfig.json desktop/vitest.config.ts
  i/lf w/crlf  (all four)

git log --oneline -3 -- desktop/src/main/deepLink.ts desktop/src/main/deepLink.test.ts
  67c97b19f AD-759 v1: Electron desktop tray host wrapping the HXI (Wave 186, closes #705)

Read desktop/package.json:12-18   scripts: dev, build, package, test ("vitest run"), test:watch; no typecheck
Read desktop/vitest.config.ts:4-8  environment node, include ["src/**/*.test.ts"], globals true
Read desktop/tsconfig.json:2-20    strict, noUnusedLocals, noUnusedParameters; no noUncheckedIndexedAccess
Read .github/workflows/ci.yml:159-185  desktop-tests: npm ci --ignore-scripts; npm run test; npm run build
Grep "node_modules" .gitignore      60: node_modules/
Glob D:\ProbOS\desktop\node_modules\.bin\{vitest,vitest.cmd,tsc,tsc.cmd}   all four exist

Grep -c "^\s*(it|test)(\.each|\.skip|\.only|\.todo)?\s*[\(\[]" desktop/src
  chatWithAgent 11, connectionStateMachine 6, deepLink 12, firstRun 9, diagnosticsHtml 4,
  osActivityWatcher 9, runtimeConfig 7, trayMenu 14, notifications 9, singleInstance 4 = 85
Grep "\.each|\.skip|\.only|\.todo" desktop/src     0   (so 85 is the static case count)

Grep "^# ProbOS Progress|^## Era" PROGRESS.md DECISIONS.md
  PROGRESS.md:1  # ProbOS Progress
  DECISIONS.md:11  ## Era V -- Civilization (Phases 31-36)
Grep "BF-1034" PROGRESS.md DECISIONS.md   no match (no entry yet)
Glob scripts/{gen_ad_ledger,run_test_gate}.py   both exist
Read tests/test_bf1049_progress_entry_sections.py:305-327   the newest bold column-0 PROGRESS line is an indexed entry, read by its headline
```

**Added by the revision (2026-12-13, consult worktree at main `0fb7324149e6521d9b999f6199aa8abef0bbfe5a`; the files cited are unchanged on `desktop/` since the base above).** The two probes were run by the orchestrator, not by this revision; their scripts and outputs are in `logs/architect/inputs/` (gitignored), read here.

```
Differential probe (orchestrator): node b11-diff_probe.mjs   (esbuild 0.25.12, node v24.14.0; base vs head deepLink.ts)
  4,396,745 inputs: every string of length <= 7 over ["a","-","/","?","=","&","#","."] after "probos://", plus 2,000,000 sampled
  accepted: base 4062, head 5506; differing inputs 34,717
     33,273  bad-path-segment -> bad-query-pair   (e.g. probos://aaaa/?a)
      1,444  bad-path-segment -> accepted         (e.g. probos://aaaaaa/)
  no input the base accepts is refused by the head; violations of this probe's own property (it compares only the inputs where the two functions differ): 0
  named: probos://chat/?x=y/  base bad-path-segment | head bad-query-pair
         probos://chat/?      base bad-path-segment | head {ok:true, route:"/chat"}
  (the probe's "e.g." column prints "probos://" twice; a display artifact: the alphabet has no ":")

Static-mount probe (orchestrator): python b11-probe_f2.py   (production create_app(runtime, ui_dist=dist), as tests/test_bf1014_hxi_cache_policy.py:51;
  a synthetic dist: index.html + assets/index-abc.js, shaped like the Vite build)
  GET / 200, /index.html 200, /assets/index-abc.js 200
  GET /chat, /chat/, /chat/agent_1, /chat?x=y, /briefing?date=today, /nosuchroute   all 404 {"detail":"Not Found"}

Read desktop/src/main/index.ts:111-117   comment "the runtime serves the same `index.html` on every path" (false, above); returns `${getRuntimeUrl()}${route}${hash}`
Read desktop/src/main/index.ts:186-211   showAndRoute: createMainWindow() if no window (:190-191), show/focus, loadURL(urlForViewMode(viewMode, route)) (:204-205)
Read desktop/src/main/index.ts:421-456   bootstrap(): app.on("open-url") at :451-454, registered before app.whenReady() at :456
Grep "whenReady|new BrowserWindow" desktop/src/main/index.ts   :342 new BrowserWindow (in createMainWindow, :336); :456 whenReady; :488 createMainWindow() inside it
Grep "StaticFiles|ui_dist|app\.mount" src/probos/api.py   :150 class CacheAwareStaticFiles(StaticFiles); :461 app.mount("/", CacheAwareStaticFiles(directory=str(_ui_dist), html=True), name="hxi")
Grep "router = |prefix=" src/probos/routers/chat.py   :33 APIRouter(prefix="/api", ...)   (no runtime route at /chat)
Read desktop/src/main/trayMenu.ts:92-136   "Open chat" -> onOpenRoute("/") (:95); "Daily briefing" -> "/briefing" (:106); "Quick capture" -> "/capture" (:111); "Settings" -> "/settings" (:135)
Grep "showAndRoute\(" desktop/src   index.ts:300 (tray onOpenRoute), index.ts:418 (deep link), notifications.ts:36 (notification click)
Glob ui/{public,dist}/{chat,briefing,capture,settings}*   none
```

**Added by the orchestrator while testing this revision (2026-12-13, base `0fb73241`, head `594b640b`; the scripts are in the orchestrator's scratch folder).**

```
Exact-statement probe: node diff_probe3.mjs   (4,396,745 inputs: every string of length <= 7 over ["a","-","/","?","=","&","#","."] after "probos://", plus
  2,000,000 sampled over a wider alphabet that adds "_", "%", ";", a control character and a space, so its counts differ from the first probe's)
  class C: the base answers bad-path-segment and the path part (before the first "?") ends in "/"
  W3  outside C: head == base on 4,052,492 inputs
  W1  in C, the path valid once its last empty segment is dropped: 730 accepted (route == the slash-less link's route) and 15,095 bad-query-pair (the slash-less
      link is bad-query-pair too); none other
  W2  in C, the rest of the path empty or invalid (a path of only "/", another empty segment, an invalid character): head == base on 328,428 inputs
  W4  the 2,130 inputs the base accepts: none is refused by the head.   0 violations
  named, base | head: probos://briefing/?date bad-path-segment | bad-query-pair; probos://briefing/?date; shell-metachar | shell-metachar;
      probos://briefing/?date plus a control character: control-char | control-char; probos:/// bad-path-segment | bad-path-segment;
      probos://docs/ bad-path-segment | accepted, route /docs

Static-mount probe, second run (production create_app, the same synthetic dist): GET /briefing, /capture, /settings, /chat, /chat/agent_1, /api/nosuchroute
  all 404; GET / 200
Static-mount probe, third run (the same app and dist): GET /docs, /redoc and /openapi.json answer 200; GET /docs/ answers 404 (the runtime's own endpoints are
  answered, so a link to probos://docs/ loads the API documentation)
Tests: the amended test file over the base: 20 tests, 4 failed (T1, T2, T3, T8), 16 passed; at the head: 20 passed, the desktop suite 93 passed in 10 files
Mutants (a scratch worktree at the head with T8): control 20 of 20; M1 to M9 and M11 to M14 killed; M10 survives; M13 is killed by T8 only
Grep "probos://" repo, excluding *.md, prompts, docs, logs and the lock: desktop/src/main/{deepLink.ts,deepLink.test.ts,singleInstance.test.ts,index.ts} only
```

## 11. Absence Verified (2026-12-13)

```
CLAIM: no Python test reads desktop/src or the deep-link files
RUN:   Grep "deepLink|desktop/src|desktop[\\/]src" tests ; Grep "probos://" tests
FOUND: none ; none
HOLDS: yes (tests/test_bf1008_dependabot_config.py:33 names desktop/package-lock.json only, untouched)

CLAIM: no script, doc scan or test anywhere reads deepLink.ts or its test
RUN:   Grep "deepLink\.(test\.)?ts" repo (excluding node_modules)
FOUND: prompts/bf-1008-batch-h-desktop.md, prompts/archive/ad-817-desktop-url-config.md, prompts/ad-1308-s3b-one-way-in-on-every-shell.md (prose only)
HOLDS: yes

CLAIM: the renderer does not parse probos:// links
RUN:   Grep "probos://" ui/src
FOUND: none
HOLDS: yes (ui/src/deepLinkView.ts reads `#view=`, the AD-841 management hash, a separate path: index.ts:125-127)

CLAIM: parseDeepLink has one production caller
RUN:   Grep "parseDeepLink" desktop/src
FOUND: index.ts:33 (import), index.ts:412 (call); the rest are the test file and the definition
HOLDS: yes

CLAIM: the parser does not use new URL()
RUN:   Grep "new URL\(" desktop/src
FOUND: index.ts:339, index.ts:557, runtimeConfig.ts:42
HOLDS: yes (none in deepLink.ts)

CLAIM: the orchestrator procedure has no broad-gate exemption for non-Python changes
RUN:   Grep "desktop" and ".{0,200}(not required|exempt|docs-only|only touches|non-Python|no Python).{0,200}" .github/agents/orchestrator.agent.md
FOUND: no "desktop"; one "exempt" match (:48), about review-round repairs, not the gate
HOLDS: yes

CLAIM (revision): no production code emits a probos:// link; a link reaches the tray host only from outside (a typed command, a shortcut, a browser)
RUN:   Grep "probos://" repo, excluding node_modules, prompts, logs, docs and *.md
FOUND: desktop/src/main/deepLink.ts (parser, doc comments), deepLink.test.ts, singleInstance.test.ts, index.ts:5-6 (comment), index.ts:652 (cold-start reader)
HOLDS: yes

CLAIM (revision): the HXI does no path routing, so a runtime fallback alone would not give /chat, /briefing, /capture or /settings a distinct surface
RUN:   Grep "location\.pathname|pushState|replaceState|BrowserRouter|react-router" ui/src
FOUND: tests, and ui/src/navigation/roomUrl.ts:131 (keeps location.pathname + location.search and writes only the hash); no router, no pathname switch
HOLDS: yes (a narrower reading; the route semantics are #2138's design question)

CLAIM (revision): no renderer code asks for a notification with a route today
RUN:   Grep "notifyTaskDone" ui/src
FOUND: none
HOLDS: yes (notifications.ts:32-36 can route, but nothing in ui/src calls it)
```

## 12. Check again at build time

On BF-1052's merged head: `git log --oneline 1522552a..HEAD -- desktop/` (expected empty); `git ls-files --eol desktop/src/main/deepLink.ts desktop/src/main/deepLink.test.ts`; confirm each SEARCH text occurs exactly once after normalising line endings (P-DL-1 at `deepLink.ts:80-85`, P-T-1 at `deepLink.test.ts:64-69`); re-run `Grep "parseDeepLink" desktop/src` for a caller added since this base; confirm the two lock files match before trusting a junctioned local run (section 5).

## 13. Prior Art and Blind Spots

- **Internal prior art.** AD-759's build prompt (`prompts/ad-759-yeo-native-desktop-tray-app.md`, cited at `deepLink.ts:5`) set the allow-list rules; this fix keeps them and adds one normalisation before the segment check. BF-1008 (#1881) added the `desktop-tests` CI job that runs the new cases. Absorbed both.
- **External prior art (2 searches, 2026-12-13).** Electron's deep-link tutorial routes Windows links through `second-instance` argv and does not normalise the URL ([Electron: Deep Links](https://electronjs.org/docs/latest/tutorial/launch-app-from-url-in-another-app)): the handler must. An Emacs org-protocol report found Firefox and Chromium insert a slash before `?` in a custom-scheme link ([org-mode list](https://list.orgmode.org/87zhbq7zin.fsf@pie.tf/)), which is the `probos://chat/?x=y` form: absorbed as T3 and D1's "before the query". Microsoft's URI-scheme registration notes the handler receives the string as the shell passes it and must not rely on its encoding ([Registering an Application to a URI Scheme](https://learn.microsoft.com/en-us/previous-versions/windows/internet-explorer/ie-developer/platform-apis/aa767914(v=vs.85))): adopted, the parser keeps refusing `%` and other characters outside the allow-list. No source found that pins which Windows layer appends the slash; not needed (section 1). `docs/research/reference-projects.md` was not consulted: no listed project is a custom-URI-scheme handler; considered, deferred.
- **Blind spot 1, the WHATWG reading.** For a non-special scheme, `new URL("probos://chat/")` has host `chat` and pathname `/`, and `new URL("probos://chat")` has pathname `""` (spec reading; not run in Node here). The parser never sees that split: it treats `chat` as the first path segment, so the empty segment comes from the string split at `:80`. A future move to `new URL()` would have to re-derive every rule (rejected, section 2).
- **Blind spot 2, a raised window without a route.** In the second-instance path the window is shown before the parse (`index.ts:440-444`), so before this fix a Windows link looked half-working (the app came forward on its last page). After the fix the window comes forward and loads the route; for `probos://chat/` that is `/chat`, which answers 404 (blind spot 4). The visible result changes from "the last page" to "a 404 page" for such a link. The Captain gets back to the HXI with the tray's **Open chat** (`trayMenu.ts:95`, route `/`, which answers 200). The live check therefore looks for the log line, not for the HXI in the window.
- **Blind spot 4, the consumer answers 404 (found in review round 1, pre-existing).** The first draft trusted the comment at `index.ts:112-113` that the runtime serves `index.html` on every path. It does not: the HXI mount (`api.py:461`, Starlette `StaticFiles(html=True)`) serves `index.html` only for a directory and answers 404 for any other path that is not a file (probe, section 10). A `showAndRoute` with an HXI route that is not a file of the bundle loads a 404: the deep-link routes the issue names (`/chat`, `/chat/agent_1`; already true for `electron . probos://chat`) and the tray's Daily briefing, Quick capture and Settings items (`trayMenu.ts:106`, `:111`, `:135`). These were probed on the production mount over a synthetic dist: `/chat`, `/chat/agent_1`, `/briefing`, `/briefing?date=today`, `/capture`, `/settings` and `/nosuchroute` answer 404, while the runtime's own endpoints `/docs`, `/redoc` and `/openapi.json` answer 200 (a link to `probos://docs/` loads the API documentation), so the defect is not every accepted link (section 10). The HXI does no path routing (section 11), so the repair is a route-semantics design (a runtime SPA fallback, or a desktop route-to-hash map), not a parser change. Filed as #2138; not folded in.
- **Blind spot 5, macOS `open-url` before `ready` (found in review round 1, pre-existing).** `app.on("open-url")` is registered in `bootstrap()` (`index.ts:451-454`) before `app.whenReady()` (`:456`). On a macOS cold launch from a URL, an accepted link reaches `createMainWindow()` -> `new BrowserWindow` (`:190-191`, `:342`) before `ready`, which Electron does not allow (reviewer's reading of the Electron docs; Electron not run). The slash-less form already takes this path; this fix adds the slash forms to it. Windows is not affected: the cold-start argv loop runs inside `whenReady` (`:650-655`), and `second-instance` fires on a running primary. The repository declares no macOS build target. Recorded as a checklist item of #2138.
- **Blind spot 3, length.** The over-length check counts the raw string with its slash; a 2049-character link whose slash-less form is 2048 is refused. Kept: the limit applies to what arrives.
- **Considered, deferred.** Fragment support (`#...`) and percent-decoding: neither is asked; both would widen a security filter.

## 14. Rollout

**Tracking**, in a separate tracker commit built on BF-1052's merged head (the precedent is BF-1052's section 14: `PROGRESS.md`, `DECISIONS.md` and the generated ledger pair; no roadmap row). Put each entry at the top of its log (PROGRESS.md directly under `# ProbOS Progress`; DECISIONS.md directly under the `## Era V` heading at `DECISIONS.md:11`), then run `d:/ProbOS/.venv/Scripts/python.exe scripts/gen_ad_ledger.py` and `... --check`; commit whatever the generator writes.

PROGRESS.md entry:
```
**BF-1034 (2026-12-13), #1992 -- the tray host accepts a deep link with one trailing slash, the form Windows hands it (probos://chat/).**
- **Cause.** `parseDeepLink` (`desktop/src/main/deepLink.ts`) split the path on `/` and required every segment to match `[a-zA-Z0-9_-]+`. Windows' protocol launch hands the tray host `probos://chat/` for `probos://chat` (the issue's observed log line), so the empty last segment rejected the link as `bad-path-segment`; the issue reports that every link opened from a browser, a shortcut or `Start-Process` failed that way. The tests covered `probos://chat` only.
- **Change.** After the split, one trailing empty segment is dropped, after the query is split off: `probos://chat/` routes to `/chat`, `probos://chat/agent_1/` to `/chat/agent_1`, `probos://chat/?x=y` to `/chat?x=y`. A link with another empty segment is refused as before (`probos://chat//x`, `probos://chat//`, `probos:///`). The rest is checked as before, so one reason changes: a link that the base refused as `bad-path-segment`, whose path is valid once its last empty segment is dropped and whose query is malformed, is now refused as `bad-query-pair` (`probos://briefing/?date`). No log line, reason value, IPC, `ui/` or Python file changes; every route the parser can now return is one it already returned for the slash-less link.
- **The Captain sees.** After the next restart of the tray host, `Start-Process "probos://chat"` logs `deep-link accepted; routing route=/chat`, and the window comes forward and loads `/chat`. The runtime answers that address with a 404 page (`{"detail":"Not Found"}`) until #2138 is fixed: the runtime has no fallback for HXI paths, which already affected `electron . probos://chat` and the tray's Daily briefing, Quick capture and Settings items. The tray's Open chat returns to the HXI.
- **Recorded, not done.** The 404 for the HXI routes the tray host names and the macOS `open-url`-before-ready path (#2138); which Windows layer appends the slash; fragment and percent-encoding support.
- Tests `desktop/src/main/deepLink.test.ts` (8 new vitest cases, 20 in the file). Contract `prompts/bf-1034-deeplink-trailing-slash.md`.
```

DECISIONS.md entry:
```
### BF-1034 -- the deep-link parser drops one trailing empty path segment (2026-12-13, #1992)

- **The rule.** `parseDeepLink` drops the last segment of the path only when it is empty, once, after the query is split off and before the per-segment allow-list check. The rest is checked as before: no other empty segment is accepted, and a link with another empty segment is refused as before. The one reason that changes is `bad-query-pair`: a link that the base refused as `bad-path-segment`, whose path is valid once its last empty segment is dropped and whose query is malformed, now gets it.
- **Why one, and why there.** Windows hands `probos://chat/` for `probos://chat` (the issue's observed log line), and an outside report says that browsers write a slash before `?`. Dropping more, or tolerating empty segments anywhere, would accept `probos://chat//x` and `probos:///`, which stay refused. The drop works on the split segments, not on the string, so `probos:///` keeps its `bad-path-segment` reason and every earlier check sees the input it saw before.
- **Rejected.** Re-parsing with `new URL()` (changes what the filter accepts); loosening the segment pattern; normalising in the argv helpers (misses an entry path).
```

**The PR:** title `#1992 BF-1034: the tray host accepts a deep link with one trailing slash`; body `Refs #1992` (no closing keyword: the orchestrator closes the issue with a note), the "proves" and "does not prove" paragraphs below, the local vitest result, the CI `desktop-tests` result and the gate receipt.

**After the merge** (the orchestrator): close #1992 as **completed**: its fix, tests and acceptance line (`deep-link accepted; routing route=/chat`) are all met. The note names the PR, the merge commit, the tests (8 new cases, 20 in the file) and the live check below as the Captain's after the restart. It says plainly that the window then shows a 404 page, tracked in #2138, and that #1992 did not cause it. Comment on #2138 with the merge commit, since a Windows link to `/chat` now reaches that defect. No parent issue and no checklist to tick.

**What the PR proves:** that the real `parseDeepLink` returns `/chat`, `/chat/agent_1` and `/chat?x=y` for `probos://chat/`, `probos://chat/agent_1/` and `probos://chat/?x=y`; that `probos://chat//x`, `probos:///`, `probos://chat//` and `probos://chat/#top` are still refused as `bad-path-segment`; that `probos://briefing/?date` is refused as `bad-query-pair`, as `probos://briefing?date` is (T8); that the ten earlier parser cases (traversal, length, scheme, control, shell, empty path, query) still hold; and, through CI, that the `desktop` suite and build pass. **What it does not prove, and does not fix:** that the window shows the HXI. It does not: the runtime answers `/chat` with 404 (#2138, pre-existing, measured by an in-memory probe of the production mount). It also does not prove that Windows hands exactly `probos://chat/` on every launch path (taken from the issue's observed log line); that the macOS cold-launch path is safe (#2138); anything about a running tray host before the Captain's restart; or which layer adds the slash.

**Live check, after the Captain's next restart of the tray host.** Not verified here. With the tray host running, in PowerShell: `Start-Process "probos://chat"`. Expected in the tray host's log: `AD-759: deep-link accepted; routing route=/chat`, not `deep-link rejected; no-op raw=probos://chat/ reason=bad-path-segment`. Expected in the window until #2138 is fixed: it comes forward and shows `{"detail":"Not Found"}`. That is the known 404, not a failure of this fix; the tray's **Open chat** returns to the HXI. Optionally, with the tray host closed, the same command (the cold-start path, `index.ts:650-655`) logs the same acceptance line. A rejection line with `raw=probos://chat/` means the running build predates this change.

**What could go wrong.** (1) A link with two trailing slashes from some other launcher stays refused: by design (D2, T6). (2) A browser that appends a slash after a query value (`probos://chat?x=y/`) is refused at the query check (`bad-query-pair`), as today: not observed, not in scope. (3) A Windows link to an HXI route such as `probos://chat/` was a harmless no-op (the window raised on its last page) and now replaces the page with a 404 until #2138 lands. No production code emits a `probos://` link (section 11), so this happens only when the Captain opens one.

**What this contract must not claim about the vessel:** that any deep link routes on the Captain's machine today; that the window shows the HXI after a link; which Windows component writes the slash; anything about the live data directory, which was not read.

## Revision 2026-12-13 (review rounds 1 and 2)

What changed, and why:

- **F3, the reason claim (fixed in text, pinned by a test).** D2 said everything refused stays refused "with the same reason". The orchestrator's differential probe (section 10) found inputs refused before and after whose reason changes from `bad-path-segment` to `bad-query-pair`, and no other reason change. The code is right: the trailing slash is dropped and the other checks run as before. D2's heading and table, D6 and section 14's PROGRESS and DECISIONS entries now say so. New test T8 (`probos://briefing/?date` -> `bad-query-pair`) and mutants M13 and M14. Counts: 8 new cases, 20 in the file, `desktop` suite 85 -> 93. The commits are laid again on main after each review round with the corrected wording (the first stack, head `594b640b`, and the second, head `a988911f`, stay as local refs for the delta reviews); nothing is pushed.
- **F2, the consumer premise (corrected; the defect filed separately as #2138).** Section 4 trusted `index.ts:112-113`. The production mount answers 404 for the HXI routes the issue and the tray menu name (section 10). D4, section 4, blind spots 2 and 4, the PROGRESS "The Captain sees", the live check, "proves / does not prove", "could go wrong" and the closure note now say so. The parser change and P-DL-1 are unchanged: the defect is in a different layer, pre-existing, and already reached by the slash-less form and three tray menu items.
- **F1, macOS `open-url` before `ready` (recorded; filed as a checklist item of #2138).** Blind spot 5. Pre-existing, macOS cold launch only; the repository has no macOS build target.
- **Unchanged:** P-DL-1, T1 to T7, M1 to M12, the scope (one production file), the base, the commit plan. The repair adds T8 (test file only, P-T-1's last case and its comment) and rewrites the tracker text of section 14. No line of `deepLink.ts` changes. The orchestrator laid the commits again rather than appending repair commits (see F3).
- **Not verified by this revision, verified afterwards by the orchestrator (2026-12-13):** the vitest run of T8, M13 and M14 (section 5 and section 10); `/capture` and `/settings` answering 404 (probed: section 10). **Still not verified:** Electron's refusal of `new BrowserWindow` before `ready` (the reviewer's reading of the docs). The probes were run by the orchestrator; this revision read their outputs.
- **Corrected by the orchestrator before the build (2026-12-13).** The revision's statements that a link with one trailing slash "gets exactly the slash-less form's answer" (D2's heading, D6, section 14's PROGRESS "Change" and DECISIONS "The rule") were false for a path of only `/` (`probos:///` is `bad-path-segment`; its slash-less form `probos://` is `empty-path`) and, at the length limit, for a link of 2049 characters (over-length; its slash-less form is accepted). They are rewritten in terms of the drop rule. The evidence line "violations of D6: 0" measured a narrower property than D6 and is replaced by the exact-statement probe (section 10). T8's code comment no longer says the slash form answers as the slash-less form in general, and the comment above T1 to T8 no longer says that everything refused before stays refused (the newly accepted links were refused before); both are scaffolding (section 6).
- **Verification deviation (orchestrator).** The main checkout `D:\ProbOS` is 887 commits behind main (`0fb73241`; 883 behind the draft base `1522552a`) and its `desktop/package-lock.json` differs from main's, so section 5's junction would run vitest on other dependency versions. `npm ci --ignore-scripts` was run in the build worktree (what CI's `desktop-tests` job runs); the mutation campaign used a junction to that worktree's own `node_modules`.
- **Corrected again after review round 2 (2026-12-13).** (F4) The statements that every accepted link, or every routed address, loads a 404 were false: the runtime's own endpoints answer (`/docs`, `/redoc` and `/openapi.json` answer 200 on the production app; `/docs/` answers 404), so `probos://docs/` loads the API documentation. They now name the HXI routes the issue and the tray menu name (`/chat`, `/chat/agent_1`, `/briefing`, `/capture`, `/settings`): D6, section 4, section 8, blind spots 2 and 4, the PROGRESS entry, the closure note, "proves", "could go wrong" and this Revision. (F3) Section 9 now says "unless it is one of the newly accepted links"; the PROGRESS and DECISIONS entries anchor the `bad-query-pair` change in the base's reason as D2 states it; "proves" names the tested case (T8). The exact-statement probe of section 10 was rerun on these statements. (F5) The main checkout is 887 commits behind main `0fb73241` (883 behind the draft base `1522552a`). (F6) The tracker commit message no longer says that the roadmap's Bug Tracker lists only open bugs (it lists BF-682, closed by AD-1154). The DECISIONS entry now gives the browsers' slash as an outside report, not as a fact observed here.
