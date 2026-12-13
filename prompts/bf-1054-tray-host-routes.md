# BF-1054: the tray host loads every route as a hash on the runtime's root document, and holds macOS links that arrive before `ready` (#2138)

**Drafted by:** `claude-architect` (Claude Code, Opus 5.5), 2026-12-13
**Number:** BF-1054 (allocated by the orchestrator in the title of #2138; `scripts/ad_ceiling.py` not run for it, by instruction). Code and test comments cite `BF-1054 (#2138)`.
**Status:** Ready to build. **The build starts on main after #1992 (BF-1034) has merged**, not on the base read here; the orchestrator re-verifies every anchor (section 12) on that head.
**Base read:** main `0fb7324149e6521d9b999f6199aa8abef0bbfe5a`. BF-1034 (merged as #2139) changed under `desktop/` only `desktop/src/main/deepLink.ts` (one 9-line block) and `desktop/src/main/deepLink.test.ts` (57 lines appended); this contract cites no line of either file and edits neither. Every `index.ts` anchor below is outside BF-1034's change.
**Dependencies:** #1992 merged (X2 below feeds `probos://chat/` through the merged parser).
**Revised by:** `claude-architect` (Claude Code, Opus 5.5), 2026-12-13 (review round 1: F1 to F4; see the Revision section)
**Estimated tests:** 26 new vitest cases in 3 new files: slice A 22 (`routeUrl.test.ts` 18, `routeUrl.seam.test.ts` 4), slice B 4 (`deepLinkInbox.test.ts`). The `desktop` suite 93 -> 115 -> 119 by a static count of `it(` calls (85 at the base read, 93 after #1992 per its contract); not by a run. No existing test changes. No Python test changes.
**Scope:** one PR for #2138 (the orchestrator completes the issue with a note after the merge), built as two slices, each its own commit with its own acceptance (section 9):
- **Slice A (P2, the 404):** new `desktop/src/main/routeUrl.ts`; five edit blocks in `desktop/src/main/index.ts`; one line of `docs/getting-started/desktop.md`; two new test files.
- **Slice B (P3, macOS early `open-url`):** new `desktop/src/main/deepLinkInbox.ts`; three edit blocks in `index.ts`; one new test file.
Slice A does not wait for slice B. If slice B is not ready when slice A is, slice A ships alone with `Refs #2138` and #2138 stays open for its P3 item.
No config field, IPC channel, runtime route, event, `ui/` file, `package.json` or lock change.
**Line endings:** `git ls-files --eol` shows `i/lf w/crlf` for `desktop/src/main/index.ts` and `docs/getting-started/desktop.md`. The blocks are LF; match after normalising line endings. The `index.ts` SEARCH text of P-IX-2 holds two em dashes copied from the file (`:112`, `:122`); everything else in this contract is ASCII.
**Design verdict:** `Design: holds`. The runtime's HXI mount answers 404 for the routes the host loads (section 1), and the HXI reads its shell and surface only from the hash (section 11). So the host loads `/` and puts the route in the hash, which every HXI reader already reads, and changes nothing under `ui/` or `src/`.

## 1. Problem

`showAndRoute(route)` (`desktop/src/main/index.ts:186-211`) builds `${runtimeUrl}${route}${hash}` (`urlForViewMode`, `:111-117`) and loads it (`:204-205`). The comment at `:112-114` says the runtime serves `index.html` on every path. It does not: the HXI mount is `CacheAwareStaticFiles(directory=str(_ui_dist), html=True)` (`src/probos/api.py:461`), and the issue's probe of the production `create_app(runtime, ui_dist=dist)` over a Vite-shaped dist (the call at `tests/test_bf1014_hxi_cache_policy.py:51`) found `GET /`, `/index.html` and a hashed asset answer 200, while `/chat`, `/chat/`, `/chat/agent_1`, `/chat?x=y`, `/briefing`, `/briefing?date=today`, `/capture`, `/settings` and `/nosuchroute` answer 404 `{"detail":"Not Found"}`. Those routes reach `showAndRoute` from three callers: the tray items Daily briefing, Quick capture and Settings (`trayMenu.ts:106`, `:111`, `:135`, wired at `index.ts:300`), an accepted deep link (`index.ts:411-419`), and a routed notification click (`notifications.ts:32-36`, called with `{ showAndRoute }` at `index.ts:375` and `:520`).

Second item: `app.on("open-url")` is registered in `bootstrap()` (`index.ts:451-454`) before `app.whenReady()` (`:456`). On a macOS cold launch from a URL, an accepted link runs `showAndRoute` -> `createMainWindow()` -> `new BrowserWindow` (`:190-191`, `:342`) before `ready`. Electron's BrowserWindow documentation says the module cannot be used before `ready`, and on the locked Electron 45.5.0 `new BrowserWindow` before `ready` throws `Cannot create BrowserWindow before app is ready` (measured by the orchestrator, round 1).

## 2. Solution

Slice A: a pure module `routeUrl.ts` turns a route into an address on `/` with a hash (D1), and decides when a load must be followed by a reload because it gives the current address a different, non-empty fragment (D2). `index.ts` calls it from `showAndRoute`, and routes its three loads of a runtime address (`showAndRoute`, `showManagementView`, `applyViewMode`) through one helper that applies D2. Slice B: a pure inbox holds links delivered before `ready` and hands them over in arrival order where the cold-start argv loop runs (D3).

Rejected heavier designs, one line each:
- A runtime fallback that serves `index.html` for unknown paths: shows the same root page for every route (the HXI reads no path, section 11), so it removes the 404 but opens no surface, and it must be kept from shadowing the JSON 404s of `/api/...`, the websocket, assets and the data mounts. The orchestrator recorded this ranking on #2138.
- Path routing in the HXI: an HXI-lane change under `ui/src` (AD-1308 owns navigation); not needed, the hash readers exist.
- Hiding the tray's Daily briefing and Quick capture items until surfaces exist: changes the tray contract `trayMenu.test.ts:191` pins, for no gain over D1's fallback.

## 3. Decisions

**D1 -- the route-to-address rule.** This is the only statement of the rule; every other place in this contract, the code comments, the trackers and the PR point here. The implementation is `hxiTargetForRoute` in `desktop/src/main/routeUrl.ts` (P-RU-1).

The route's path is its text before the first `?` or `#`; its query and fragment are ignored. Its segments are the path split on `/` with empty segments removed. The route's name is the first segment compared case-insensitively; an agent id is kept exactly and passed through `encodeURIComponent`. `<rt>` is the origin of the configured runtime URL, `new URL(runtimeUrl).origin` (`originOf`, P-RU-1), or the configured string when it does not parse. The origin is derived, not assumed: the validator accepts more than an origin (a trailing `?` or `#`, surrounding spaces, credentials, upper case; `runtimeConfig.ts:39-51`) and the normaliser strips only trailing slashes (`:54-56`); every writer of the runtime URL validates it (section 11), so `originOf` parses each value that reaches it (R11). Every address the host loads from the runtime is `<rt>/`, followed by a hash or by nothing, never another path and never a query.

| Route | Address, compact mode | Address, full mode | What the HXI shows | Fallback flag |
|---|---|---|---|---|
| no segment (`/`, `""`) | `<rt>/#compact` | `<rt>/` | the main surface: the compact chat (Yeo), or the full HXI | no |
| `chat` | as `/` | as `/` | as `/` | no |
| `chat/<id>` | `<rt>/#compact&view=crew&agent=<id>` | `<rt>/#view=crew&agent=<id>` | that crew member's conversation (compact) or room (full); an id the HXI's crew reader refuses (over 128 characters, padded with whitespace, or holding a control character: `destinations.ts:41`, `:96-99`) leaves the main surface | no |
| `settings` | `<rt>/#desktop&view=settings` | `<rt>/#desktop&view=settings` | the full HXI with Settings open, the same address as the tray's Management > Settings (`index.ts:125-127`, through `managementViewUrl` after P-IX-2) | no |
| `chat/<id>` whose id `encodeURIComponent` cannot encode (a lone surrogate) | as `/` | as `/` | the main surface | yes |
| any other route: `briefing`, `capture` (with or without a query such as `?date=today`), `docs`, `redoc`, `api/...`, `chat/a/b`, `settings/x`, unknown | as `/` | as `/` | the main surface | yes |

A route with the fallback flag is logged at info level (`route names no HXI surface; loading the main surface`, with the route) and loads the main surface.

Why these rows:
- `/settings` opens the full HXI in either mode because the compact shell has no Settings reader: CompactApp installs only the crew and room readers (`CompactApp.tsx:164` -> `conversationShell.ts:123-151`), while the full App applies `#view=settings` at boot (`App.tsx:93`) and on `hashchange` (`roomUrl.ts:255-256`). This is AD-841d's choice for every management surface (`index.ts:119-127`). The `desktop` key selects the full HXI over the device gate: a hash with neither shell key routes to `mobile` when `isPadDevice()` holds (`entryRoute.ts:13-15`), that is a coarse primary pointer and a width of 768 px or less (`usePadDevice.ts:43-45`, `useBreakpoint.ts:12-13`), which the 480 px compact window (`index.ts:79`) meets on a touch-primary device; the mobile shell has no Settings reader (section 11). `parseViewTarget` reads `view` whatever other keys the hash holds (`deepLinkView.ts:50-58`). Management > Settings shares the address and the fix.
- `/briefing` and `/capture` have no HXI surface: no `#view=` target names them (`deepLinkView.ts:28-38`), and `DailyBriefingPanel` is rendered nowhere (section 11). The main surface is the fallback because it is where the Captain can ask Yeo for a briefing or type a capture. It is reversible: when the HXI lane adds a surface, its row here changes to that surface's hash, a one-line change in `hxiTargetForRoute` and its test.
- The query is dropped because no HXI surface reads one; the only `location.search` readers in `ui/src` read `token` (section 11), and the host carries no token (it loads the origin, D1's `<rt>`). Credentials in a configured value are not carried either: the runtime sends no Basic challenge (section 11).
- `/docs` and `/redoc` fall back although the runtime answers them 200: they are API documentation, not an HXI surface, and no producer emits a `probos://docs` link (section 11). Considered: passing unknown routes through unchanged, which keeps `probos://docs` but keeps the 404 for every unknown route; rejected, the issue's acceptance asks for no 404 on any route the parser returns.
- The id is encoded so a notification route (renderer-supplied, `notifications.ts:51-65`) cannot add hash keys: `/chat/a&view=settings` gives `agent=a%26view%3Dsettings` (R10, X4).

**D2 -- a reload after a load that gives the current address a different, non-empty fragment.** The HXI picks its shell once, when the document loads (`ui/src/main.tsx:31`, `resolveEntryTarget`), and applies the hash's surface at boot (`App.tsx:93`, `:100-102`; `CompactApp.tsx:164`). Measured by the orchestrator on the locked Electron 45.5.0 (round 1; the probes are listed in the Revision section): a `loadURL` whose target has a non-empty fragment and equals the current address once fragments are removed is an in-page navigation: the document stays, no request is made, the promise resolves, and only the HXI's `hashchange` readers see the new hash (`roomUrl.ts:251-259`, `conversationShell.ts:146-151`); loading the identical address again makes no request either, and an unchanged fragment fires no `hashchange` (the HTML specification's reading, not run). Those readers apply what the new hash names, and nothing when it names no crew or room link: `applyCrewDeepLink` returns `NO_CLEANUP` for a hash with no crew reference (`destinations.ts:171-172`), so a conversation on screen stays on screen (round 1, F1). The compact shell also writes no hash (`conversationShell.ts:119-120`; `installRoomUrlSync` runs from `App.tsx:108` only, section 11), so its current fragment need not name the conversation on screen. So `needsDocumentReload(current, target)` (P-RU-1) is true exactly when: both addresses parse as URLs; the target has a non-empty fragment; the two fragments differ; and the two addresses are equal once their fragments are removed. The same address, when it has a fragment, loaded again keeps the document, as it did before this change (45.5.0, the helper's shape: no request, 18 of 18 loads; round 2; an address with no fragment, the full view's main address, makes a request and a new document on every load, 6 of 6, before and after this change, and D2 does not reach it): a reload would discard what the HXI holds only in memory, the unsent composer drafts (`ui/src/store/useStore.ts:1948`, no persisting middleware in `ui/src`) and the unsaved Settings edits (`ui/src/store/useSettingsStore.ts:46-47`), on every compact-mode Open chat used to bring the window forward (the tray has a menu and no click handler, so that item is the way to raise the window) and every Settings click while Settings is open. What that gives up is blind spot 8. When it is true, `loadRuntimeAddress` (P-IX-2) calls `webContents.reload()` after `loadURL` resolves, and the document boots from the address the window then holds: the target, or the target as the full App's own address rules rewrote it before the reload (`roomUrl.ts:146-158`, `:197-220`; read, not run). Measured on 45.5.0 with the helper's exact shape: after the in-page `loadURL` resolves, `reload()` loads a new document with one request, and that document boots with the target's hash. Any other load needs no reload: it is a full load, or it leaves the document as it is. The cost: a load that gives the current address a different, non-empty fragment becomes two loads, and discards those in-memory drafts, even where the readers alone would have applied it (crew to crew; deferred, section 13). The reload applies to the three loads that may replace a runtime document already in the window: `showAndRoute`, `showManagementView` and `applyViewMode`. The other loads (`index.ts:323`, `:389`, `:401`, `:407`, `:500`, `:627`, `:636`) start from a `data:` page or a fresh window and are unchanged. The rule has one measured exception: two calls in the same tick (blind spot 7). Electron PR #39597, which the round-1 review cited, changed when a `loadURL` promise resolves for a browser-initiated in-page navigation; the behaviour above is measured, not taken from it.

**D3 -- macOS links that arrive before `ready`.** `createDeepLinkInbox(handle)` (P-IN-1) returns `deliver(raw)` and `open()`. Before `open()`, `deliver` queues the link; `open()` hands the queued links to `handle` once, in arrival order; after it, `deliver` hands each link over at once. `bootstrap()` creates the inbox with `handleDeepLinkArg`, the `open-url` listener delivers to it, and `open()` runs right after the cold-start argv loop (`index.ts:650-655`), after the runtime URL is resolved (`:457`) and the window created (`:488`). The listener stays registered in `bootstrap()`: Electron's `app` documentation says to register `open-url` early because a listener registered in response to `ready` misses the URL that launched the app (fetched 2026-12-13). The queue has no cap: entries exist only between `bootstrap()` and the `whenReady` callback of one launch, each from an OS activation. `second-instance` is not changed: the same documentation says it is guaranteed to be emitted after `ready`.

**D4 -- boundaries.** No change under `ui/` (HXI lane; the seam test imports three `ui/src` modules read-only) or `src/` (the runtime mount stays as is). The tray's routes stay as `trayMenu.test.ts:191` pins them. The parser (`deepLink.ts`) is unchanged.

## 4. Consumers

| Consumer | What it must accept | Evidence |
|---|---|---|
| The runtime's HXI mount | `GET <rt>/` (no query) answers the HXI document, 200 | `api.py:461`; `tests/test_bf1014_hxi_cache_policy.py:54-58` asserts 200 and the root document for `/` |
| The HXI entry reader | the hash selects `compact` (a `compact` key) or `desktop` | `ui/src/entryRoute.ts:9-16`, called at `ui/src/main.tsx:31` |
| The full App | `#desktop&view=settings` at boot and on `hashchange`; `#view=crew&agent=<id>` at boot and on `hashchange` | `App.tsx:92-94`, `:100-102`; `roomUrl.ts:227-259`; `deepLinkView.ts:50-58`; `destinations.ts:123-129` |
| CompactApp | `#compact&view=crew&agent=<id>` at boot and on `hashchange` | `CompactApp.tsx:164`; `conversationShell.ts:123-151` |
| `showAndRoute`'s callers | unchanged signatures | tray `index.ts:300`; deep link `:418`; notifications `:375`, `:520`, `notifications.ts:32-36` |
| Electron | `loadURL` (promise), `webContents.getURL()`, `webContents.reload()`, `isDestroyed()`; `app.on("open-url")` before `ready` | Electron 45 (`desktop/package.json:24`); D2 and blind spots 1, 2 and 7 measured on 45.5.0 (Revision section), D3 attributed |

## 5. Tests

All vitest, `environment: "node"`, `globals: true` (`desktop/vitest.config.ts:4-8`); new files match `src/**/*.test.ts`.

**`desktop/src/main/routeUrl.test.ts`** (slice A, 18 cases), against D1 and D2 with `RT = "http://127.0.0.1:18900"`:
- R1 `/` in each mode gives the main address, not a fallback.
- R2 `/chat`, `/CHAT`, `/Chat` give the main address, not a fallback.
- R3 `/chat/agent_1` gives the crew address in each mode.
- R4 `/settings` gives `managementViewUrl(RT, "settings")`, which is `${RT}/#desktop&view=settings`, in each mode.
- R5 `/briefing`, `/capture`, `/briefing?date=today`, `/docs`, `/redoc`, `/api/health`, `/nosuchroute`, `/chat/a/b`, `/settings/x` give the main address with the fallback flag, in each mode.
- R6 the query and fragment are ignored: `/chat?x=y` (main, no fallback), `/chat/agent_1?x=y` (crew, no `x`), `/settings#top` (settings).
- R7 `/chat/\uD800` gives the main address with the fallback flag and does not throw.
- R8 empty segments are ignored: `//chat//agent_1/` gives the crew address; `""` gives the main address, no fallback.
- R9 another runtime origin is kept: `http://127.0.0.1:8765` + `/settings`.
- R10 `/chat/a&view=settings` gives `agent=a%26view%3Dsettings`.
- R11 a configured value the validator accepts in a form other than an origin (`?`, `#` or `/?` after the port, surrounding spaces, credentials, upper-case scheme) gives the same addresses as `RT` for `/`, `/chat/agent_1` and `managementViewUrl`.
- S1 `${RT}/#compact&view=crew&agent=a` -> `${RT}/#compact`: reload (F1: a conversation, then the main surface).
- S2 `${RT}/#compact` -> `${RT}/#compact`: no reload (the same address with a fragment, loaded again, keeps the document, round 2).
- S3 `${RT}/#compact` -> `${RT}/`: no reload (no fragment, a full load).
- S4 `${RT}/#compact` -> `${RT}/#desktop&view=settings`: reload.
- S5 `${RT}/` -> `${RT}/#compact`: reload.
- S6 no reload when the current address does not parse (`""`), is a `data:` page, or has another origin (`http://127.0.0.1:8765/#compact` -> `${RT}/#desktop&view=settings`), or when the target does not parse.
- S7 `${RT}/?x=1#compact&view=crew&agent=a` -> `${RT}/#compact`: no reload (the fragments differ, and the addresses differ outside the fragment).

**`desktop/src/main/routeUrl.seam.test.ts`** (slice A, 4 cases): the seam test. It drives the real tray builder and the real parser, maps with the real `hxiTargetForRoute`, and reads the address with the HXI's own readers, imported read-only from `ui/src` (`entryRoute.ts`, `deepLinkView.ts`, `navigation/destinations.ts`; their runtime import graph is `destinations.ts:13` -> `chatFilters.ts`, whose imports are type-only, section 10). The runtime leg is the pathname: every address has pathname `/` and an empty query, the one address `tests/test_bf1014_hxi_cache_policy.py:54-58` proves the production mount answers 200.
- X1 the routes the tray's items open are exactly `["/", "/briefing", "/capture", "/settings"]`; for each, in each mode, pathname `/`, empty query, and the HXI reads: shell `compact` in compact mode except `/settings` (`desktop`); `parseViewTarget` gives `settings` for `/settings` only; no crew link. The device gate is read with `isPad` false and true for every compact-mode address and for `/settings` in either mode (the 480 px compact window can meet the mobile breakpoint, D1's `settings` row); full mode's other addresses with `isPad` false only (the full window, 1200 px at its set size, `index.ts:80`, is above it).
- X2 links through the merged parser: `probos://chat/agent_1` reads as crew `agent_1` (shell `compact` or `desktop` by mode); `probos://chat` and `probos://chat/` read as the main surface with no crew link; `probos://briefing?date=today` reads as the main surface with an empty query.
- X3 `needsDocumentReload(a, b)` equals "b has a fragment and it differs from a's" over every pair (a = b included) of the addresses `hxiTargetForRoute` gives for `/`, `/chat/agent_1`, `/chat/agent_2`, `/settings`, `/briefing` in both modes (all share origin and pathname, so the rule reduces to the fragments: a load that gives the address a different, non-empty fragment reloads and the HXI applies it at boot, a load that leaves the fragment as it is gets no reload, and a load to an address without a fragment is a full load and gets none, D2); and from the compact crew address to the compact address of `/`, `/chat`, `/briefing` and `/capture` the load reloads and the real `parseCrewDeepLink` reads no crew link from the target (F1: the boot shows the main surface).
- X4 the HXI's defined fallbacks: a 129-character id through the parser, an id padded with a space and one holding a control character give a crew address the real `parseCrewDeepLink` refuses (`null`, so the main surface stays); `/chat/a&view=settings` reads as crew `a&view=settings` and `parseViewTarget` gives `null`.

**`desktop/src/main/deepLinkInbox.test.ts`** (slice B, 4 cases), against D3:
- B1 a link delivered before `open()` is not handed over until `open()`.
- B2 three early links are handed over in arrival order.
- B3 a second `open()` hands nothing over again and does not throw.
- B4 after `open()`, a delivered link is handed over at once.

Not unit-testable, and why: `index.ts` imports Electron and calls `bootstrap()` at import (`:675`); no desktop test imports it (section 11). Its wiring (W1 to W4, section 7) is checked by the Diff Reviewer and by the live check.

## 6. Implementation

### Slice A, Section 1: new file `desktop/src/main/routeUrl.ts` (P-RU-1)

```ts
/**
 * BF-1054 (#2138): the HXI address the tray host loads for a route, and when a
 * load must be followed by a reload. The rules are D1 and D2 of
 * `prompts/bf-1054-tray-host-routes.md`.
 *
 * The runtime's HXI mount (`src/probos/api.py`, a `StaticFiles(html=True)`
 * mount) answers 404 for a path that names no file, such as `/chat` or
 * `/settings`, and the HXI picks its shell and surface from the hash
 * (`ui/src/entryRoute.ts`, `ui/src/deepLinkView.ts`,
 * `ui/src/navigation/destinations.ts`). So every route loads `/` of the
 * runtime's origin, with a hash where its surface or its shell needs one. Pure:
 * no Electron dependency.
 */

import type { ViewMode, ViewTarget } from "./trayMenu.js";

export type HxiSurface = "main" | "crew" | "settings";

export interface HxiTarget {
  /** The address to load: the runtime's origin and `/`, followed by a hash or by nothing (D1). */
  url: string;
  surface: HxiSurface;
  /** True when the route names no HXI surface and the main surface is loaded instead. */
  fallback: boolean;
}

/** D1's `<rt>`: the origin of the configured runtime URL, or the string itself when it does not parse. */
function originOf(runtimeUrl: string): string {
  try {
    return new URL(runtimeUrl).origin;
  } catch {
    return runtimeUrl;
  }
}

/**
 * AD-841d: a management surface opens in the full HXI. The `desktop` key
 * selects that shell over the HXI's device gate, and `view` names the surface (D1).
 */
export function managementViewUrl(runtimeUrl: string, id: ViewTarget): string {
  return `${originOf(runtimeUrl)}/#desktop&view=${id}`;
}

function mainHash(mode: ViewMode): string {
  return mode === "compact" ? "#compact" : "";
}

/** D1: the address for a route. */
export function hxiTargetForRoute(runtimeUrl: string, mode: ViewMode, route: string): HxiTarget {
  const cut = route.search(/[?#]/);
  const path = cut === -1 ? route : route.slice(0, cut);
  const segments = path.split("/").filter((segment) => segment !== "");
  const name = segments.length > 0 ? segments[0].toLowerCase() : "";
  const origin = originOf(runtimeUrl);
  const main = `${origin}/${mainHash(mode)}`;
  const fallback: HxiTarget = { url: main, surface: "main", fallback: true };
  if (segments.length === 0 || (name === "chat" && segments.length === 1)) {
    return { url: main, surface: "main", fallback: false };
  }
  if (name === "chat" && segments.length === 2) {
    let agent: string;
    try {
      agent = encodeURIComponent(segments[1]);
    } catch {
      return fallback;
    }
    const lead = mode === "compact" ? "#compact&" : "#";
    return { url: `${origin}/${lead}view=crew&agent=${agent}`, surface: "crew", fallback: false };
  }
  if (name === "settings" && segments.length === 1) {
    return { url: managementViewUrl(origin, "settings"), surface: "settings", fallback: false };
  }
  return fallback;
}

/** D2: whether loading `targetUrl` over `currentUrl` must be followed by a reload. */
export function needsDocumentReload(currentUrl: string, targetUrl: string): boolean {
  let current: URL;
  let target: URL;
  try {
    current = new URL(currentUrl);
    target = new URL(targetUrl);
  } catch {
    return false; // an address that does not parse (a window that has loaded nothing)
  }
  if (target.hash === "") return false; // no fragment: a full load
  if (current.hash === target.hash) return false; // the same fragment: nothing for a reload to apply
  current.hash = "";
  target.hash = "";
  return current.href === target.href;
}
```

### Slice A, Section 2: `desktop/src/main/index.ts`

**P-IX-1** (import, `:33-37`):

SEARCH:
```ts
import { parseDeepLink } from "./deepLink.js";
import {
  acquireSingleInstanceLock,
```
REPLACE:
```ts
import { parseDeepLink } from "./deepLink.js";
import { hxiTargetForRoute, managementViewUrl, needsDocumentReload } from "./routeUrl.js";
import {
  acquireSingleInstanceLock,
```

**P-IX-2** (`urlForViewMode`, `urlForManagementView`, `:111-127`; the comment at `:112-114` that the result disproves is replaced, and the one at `:119-124` now names the `desktop` key (D1's `settings` row); two em dashes in the SEARCH text):

SEARCH:
```ts
function urlForViewMode(mode: ViewMode, route = "/"): string {
  // Hash routing keeps the FastAPI SPA mount intact — the runtime serves the
  // same `index.html` on every path; the renderer reads `location.hash` to
  // switch between full HXI and the chat-only Yeo surface.
  const hash = mode === "compact" ? "#compact" : "";
  return `${getRuntimeUrl()}${route}${hash}`;
}

/**
 * AD-841d: FULL-mode deep link to a management surface. The AD-841c reader
 * (`ui/src/deepLinkView.ts`) maps `#view=<id>` to a surface that exists ONLY in
 * `<App>` (not `<CompactApp>`) — so we MUST NOT append `#compact`. The
 * `#view=<id>` hash IS the entire hash.
 */
function urlForManagementView(id: ViewTarget): string {
  return `${getRuntimeUrl()}/#view=${id}`;
}
```
REPLACE:
```ts
/**
 * BF-1054 (#2138): the main surface of a view mode. Every address the host
 * loads from the runtime is `/` of the runtime's origin, followed by a hash or
 * by nothing (D1 of prompts/bf-1054-tray-host-routes.md, routeUrl.ts): the
 * runtime's HXI mount answers 404 for a path that names no file, and the HXI
 * picks its shell and surface from the hash (`#compact` selects the chat-only
 * Yeo surface).
 */
function urlForViewMode(mode: ViewMode): string {
  return hxiTargetForRoute(getRuntimeUrl(), mode, "/").url;
}

/**
 * AD-841d: FULL-mode deep link to a management surface. The AD-841c reader
 * (`ui/src/deepLinkView.ts`) maps `view=<id>` to a surface that exists ONLY in
 * `<App>` (not `<CompactApp>` or `<MobileShell>`), so the hash must select the
 * full HXI: BF-1054 (#2138) gives it the `desktop` key, `#desktop&view=<id>`
 * (managementViewUrl, routeUrl.ts; D1 of prompts/bf-1054-tray-host-routes.md).
 */
function urlForManagementView(id: ViewTarget): string {
  return managementViewUrl(getRuntimeUrl(), id);
}

/**
 * BF-1054 (#2138) D2: load a runtime address into the window. A load that
 * gives the current address a different, non-empty fragment is an in-page
 * navigation, which keeps the document and hands the new hash to the HXI's
 * hashchange readers alone; they apply only what the hash names. So it is
 * followed by a reload, and the HXI applies the address at boot. The same
 * address with a fragment, loaded again, keeps the document and the drafts it
 * holds in memory (needsDocumentReload, routeUrl.ts).
 */
function loadRuntimeAddress(
  win: BrowserWindow,
  target: string,
  onError: (err: unknown) => void,
): void {
  const reload = needsDocumentReload(win.webContents.getURL(), target);
  win
    .loadURL(target)
    .then(() => {
      if (reload && !win.isDestroyed()) win.webContents.reload();
    })
    .catch(onError);
}
```

**P-IX-3** (`showAndRoute`, `:202-211`):

SEARCH:
```ts
  // Route by appending the path; if the renderer is currently on the
  // disconnected fallback this will trigger a fresh runtime load.
  const target = urlForViewMode(viewMode, route);
  mainWindow.loadURL(target).catch((err: unknown) => {
    logWarn("route load failed; renderer may show disconnected state", {
      target,
      err: String(err),
    });
  });
}
```
REPLACE:
```ts
  // BF-1054 (#2138): the route becomes a hash on `/` (D1); if the renderer is
  // currently on the disconnected fallback this triggers a fresh runtime load.
  const routed = hxiTargetForRoute(getRuntimeUrl(), viewMode, route);
  if (routed.fallback) {
    logInfo("route names no HXI surface; loading the main surface", { route });
  }
  const target = routed.url;
  loadRuntimeAddress(mainWindow, target, (err: unknown) => {
    logWarn("route load failed; renderer may show disconnected state", {
      target,
      err: String(err),
    });
  });
}
```

**P-IX-4** (`showManagementView`, `:229-232`):

SEARCH:
```ts
  const target = urlForManagementView(id);
  mainWindow.loadURL(target).catch((err: unknown) => {
    logWarn("management deep-link load failed", { target, err: String(err) });
  });
```
REPLACE:
```ts
  const target = urlForManagementView(id);
  loadRuntimeAddress(mainWindow, target, (err: unknown) => {
    logWarn("management deep-link load failed", { target, err: String(err) });
  });
```

**P-IX-5** (`applyViewMode`, `:270-273`):

SEARCH:
```ts
    mainWindow.setSize(width, height);
    mainWindow.loadURL(urlForViewMode(mode)).catch((err: unknown) => {
      logWarn("view-mode reload failed", { mode, err: String(err) });
    });
```
REPLACE:
```ts
    mainWindow.setSize(width, height);
    loadRuntimeAddress(mainWindow, urlForViewMode(mode), (err: unknown) => {
      logWarn("view-mode reload failed", { mode, err: String(err) });
    });
```

After P-IX-2, `urlForViewMode` takes one argument; its other callers (`:271` via P-IX-5, `:407`, `:500`, `:627`) already pass one.

### Slice A, Section 3: `docs/getting-started/desktop.md` (P-DOC-1, `:16-17`)

SEARCH:
```
- `probos://` deep-link scheme (e.g. `probos://briefing?date=today`) with
  strict input sanitization.
```
REPLACE:
```
- `probos://` deep-link scheme (e.g. `probos://chat/<agent-id>`) with
  strict input sanitization. Each route opens a surface of the HXI; the
  routes and the surface each opens are in `desktop/src/main/routeUrl.ts`.
```

### Slice A, Section 4: new file `desktop/src/main/routeUrl.test.ts` (P-RU-T)

```ts
import { describe, it, expect } from "vitest";
import { hxiTargetForRoute, managementViewUrl, needsDocumentReload } from "./routeUrl";

// BF-1054 (#2138): D1 and D2 of prompts/bf-1054-tray-host-routes.md.
const RT = "http://127.0.0.1:18900";
const MAIN_COMPACT = { url: `${RT}/#compact`, surface: "main", fallback: false };
const MAIN_FULL = { url: `${RT}/`, surface: "main", fallback: false };

describe("hxiTargetForRoute (BF-1054 D1)", () => {
  it("R1 loads the main surface for / in each mode", () => {
    expect(hxiTargetForRoute(RT, "compact", "/")).toEqual(MAIN_COMPACT);
    expect(hxiTargetForRoute(RT, "full", "/")).toEqual(MAIN_FULL);
  });

  it("R2 treats /chat in any case as the main surface, not a fallback", () => {
    for (const route of ["/chat", "/CHAT", "/Chat"]) {
      expect(hxiTargetForRoute(RT, "compact", route)).toEqual(MAIN_COMPACT);
      expect(hxiTargetForRoute(RT, "full", route)).toEqual(MAIN_FULL);
    }
  });

  it("R3 opens a crew member's conversation for /chat/<agent>", () => {
    expect(hxiTargetForRoute(RT, "compact", "/chat/agent_1")).toEqual({
      url: `${RT}/#compact&view=crew&agent=agent_1`, surface: "crew", fallback: false,
    });
    expect(hxiTargetForRoute(RT, "full", "/chat/agent_1")).toEqual({
      url: `${RT}/#view=crew&agent=agent_1`, surface: "crew", fallback: false,
    });
  });

  it("R4 opens Settings in the full HXI from either mode, as Management > Settings does", () => {
    expect(managementViewUrl(RT, "settings")).toBe(`${RT}/#desktop&view=settings`);
    for (const mode of ["compact", "full"] as const) {
      expect(hxiTargetForRoute(RT, mode, "/settings")).toEqual({
        url: managementViewUrl(RT, "settings"), surface: "settings", fallback: false,
      });
    }
  });

  it("R5 loads the main surface, flagged as a fallback, for a route with no HXI surface", () => {
    const routes = [
      "/briefing", "/capture", "/briefing?date=today", "/docs", "/redoc",
      "/api/health", "/nosuchroute", "/chat/a/b", "/settings/x",
    ];
    for (const route of routes) {
      expect(hxiTargetForRoute(RT, "compact", route)).toEqual({ ...MAIN_COMPACT, fallback: true });
      expect(hxiTargetForRoute(RT, "full", route)).toEqual({ ...MAIN_FULL, fallback: true });
    }
  });

  it("R6 ignores the query and the fragment of the route", () => {
    expect(hxiTargetForRoute(RT, "compact", "/chat?x=y")).toEqual(MAIN_COMPACT);
    expect(hxiTargetForRoute(RT, "compact", "/chat/agent_1?x=y").url).toBe(
      `${RT}/#compact&view=crew&agent=agent_1`,
    );
    expect(hxiTargetForRoute(RT, "full", "/settings#top").url).toBe(`${RT}/#desktop&view=settings`);
  });

  it("R7 falls back instead of throwing for an agent id that cannot be encoded", () => {
    expect(hxiTargetForRoute(RT, "compact", "/chat/\uD800")).toEqual({ ...MAIN_COMPACT, fallback: true });
  });

  it("R8 ignores empty path segments", () => {
    expect(hxiTargetForRoute(RT, "full", "//chat//agent_1/").url).toBe(`${RT}/#view=crew&agent=agent_1`);
    expect(hxiTargetForRoute(RT, "full", "")).toEqual(MAIN_FULL);
  });

  it("R9 keeps the configured runtime origin", () => {
    expect(hxiTargetForRoute("http://127.0.0.1:8765", "full", "/settings").url).toBe(
      "http://127.0.0.1:8765/#desktop&view=settings",
    );
  });

  it("R10 encodes the agent id so a route cannot add hash keys", () => {
    expect(hxiTargetForRoute(RT, "full", "/chat/a&view=settings").url).toBe(
      `${RT}/#view=crew&agent=a%26view%3Dsettings`,
    );
  });

  it("R11 loads from the origin of any runtime URL form the validator accepts", () => {
    const accepted = [
      "http://127.0.0.1:18900?", "http://127.0.0.1:18900#", "http://127.0.0.1:18900/?",
      " http://127.0.0.1:18900 ", "http://u:p@127.0.0.1:18900", "HTTP://127.0.0.1:18900",
    ];
    for (const configured of accepted) {
      expect(hxiTargetForRoute(configured, "compact", "/"), configured).toEqual(MAIN_COMPACT);
      expect(hxiTargetForRoute(configured, "full", "/chat/agent_1").url, configured).toBe(
        `${RT}/#view=crew&agent=agent_1`,
      );
      expect(managementViewUrl(configured, "settings"), configured).toBe(`${RT}/#desktop&view=settings`);
    }
  });
});

describe("needsDocumentReload (BF-1054 D2)", () => {
  it("S1 reloads when a hash-only load leaves a crew conversation for the main surface", () => {
    expect(needsDocumentReload(`${RT}/#compact&view=crew&agent=a`, `${RT}/#compact`)).toBe(true);
  });

  it("S2 does not reload when the same address is loaded again", () => {
    expect(needsDocumentReload(`${RT}/#compact`, `${RT}/#compact`)).toBe(false);
  });

  it("S3 does not reload when the target has no fragment", () => {
    expect(needsDocumentReload(`${RT}/#compact`, `${RT}/`)).toBe(false);
  });

  it("S4 reloads when a hash-only load moves from the compact shell to the full one", () => {
    expect(needsDocumentReload(`${RT}/#compact`, `${RT}/#desktop&view=settings`)).toBe(true);
  });

  it("S5 reloads when a hash-only load moves from the full shell to the compact one", () => {
    expect(needsDocumentReload(`${RT}/`, `${RT}/#compact`)).toBe(true);
  });

  it("S6 does not reload from an unparsable, data: or other-origin address, or to an unparsable one", () => {
    expect(needsDocumentReload("", `${RT}/#compact`)).toBe(false);
    expect(needsDocumentReload("data:text/html;charset=utf-8,x", `${RT}/#compact`)).toBe(false);
    expect(needsDocumentReload("http://127.0.0.1:8765/#compact", `${RT}/#desktop&view=settings`)).toBe(false);
    expect(needsDocumentReload(`${RT}/#compact`, "")).toBe(false);
  });

  it("S7 does not reload when the addresses differ outside the fragment", () => {
    expect(needsDocumentReload(`${RT}/?x=1#compact&view=crew&agent=a`, `${RT}/#compact`)).toBe(false);
  });
});
```

### Slice A, Section 5: new file `desktop/src/main/routeUrl.seam.test.ts` (P-RU-S)

```ts
import { describe, it, expect } from "vitest";
import { buildTrayMenu } from "./trayMenu";
import { parseDeepLink } from "./deepLink";
import { hxiTargetForRoute, needsDocumentReload } from "./routeUrl";
// BF-1054 (#2138): the HXI's own readers, read-only. No file under ui/ changes.
import { resolveEntryTarget } from "../../../ui/src/entryRoute";
import { parseViewTarget } from "../../../ui/src/deepLinkView";
import { parseCrewDeepLink } from "../../../ui/src/navigation/destinations";

// The seam: route -> the address the host loads -> what the HXI reads from it.
// The runtime leg is the pathname: `/` with no query is the address
// tests/test_bf1014_hxi_cache_policy.py proves the production mount answers 200.
const RT = "http://127.0.0.1:18900";

// isPad is the HXI's device gate (isPadDevice): a coarse primary pointer and a mobile-width window.
function hxiReads(url: string, isPad = false) {
  const u = new URL(url);
  return {
    pathname: u.pathname,
    search: u.search,
    shell: resolveEntryTarget(u.hash, isPad),
    view: parseViewTarget(u.hash),
    crew: parseCrewDeepLink(u.hash),
  };
}

function routeOf(link: string): string {
  const parsed = parseDeepLink(link);
  if (!parsed.ok) throw new Error(`refused: ${link} (${parsed.reason})`);
  return parsed.route;
}

describe("BF-1054 seam: route -> address -> HXI", () => {
  it("X1 opens a surface the HXI reads for every route of the tray", () => {
    const routes: string[] = [];
    const noop = (): void => undefined;
    const items = buildTrayMenu({
      status: "connected", proactivePaused: false, viewMode: "compact",
      onOpenRoute: (r) => routes.push(r), onToggleProactive: noop, onToggleViewMode: noop,
      onCheckForUpdates: noop, onResetSetup: noop, onQuit: noop,
    });
    for (const item of items) item.click?.();
    expect(routes).toEqual(["/", "/briefing", "/capture", "/settings"]);
    for (const mode of ["compact", "full"] as const) {
      for (const route of routes) {
        const settings = route === "/settings";
        // The compact window (480 px) can meet the mobile breakpoint on a touch device; the full window (1200 px) does not.
        for (const isPad of mode === "compact" || settings ? [false, true] : [false]) {
          expect(hxiReads(hxiTargetForRoute(RT, mode, route).url, isPad), `${mode} ${route} isPad=${isPad}`).toEqual({
            pathname: "/",
            search: "",
            shell: mode === "compact" && !settings ? "compact" : "desktop",
            view: settings ? "settings" : null,
            crew: null,
          });
        }
      }
    }
  });

  it("X2 opens the crew member a parsed link names, and the main surface otherwise", () => {
    for (const mode of ["compact", "full"] as const) {
      const shell = mode === "compact" ? "compact" : "desktop";
      expect(hxiReads(hxiTargetForRoute(RT, mode, routeOf("probos://chat/agent_1")).url)).toEqual({
        pathname: "/", search: "", shell, view: null, crew: { kind: "crew", agentId: "agent_1" },
      });
      for (const link of ["probos://chat", "probos://chat/", "probos://briefing?date=today"]) {
        expect(hxiReads(hxiTargetForRoute(RT, mode, routeOf(link)).url)).toEqual({
          pathname: "/", search: "", shell, view: null, crew: null,
        });
      }
    }
  });

  it("X3 over the host's addresses (one origin and path) reloads exactly when the target has a fragment that differs from the current one", () => {
    const urls: string[] = [];
    for (const mode of ["compact", "full"] as const) {
      for (const route of ["/", "/chat/agent_1", "/chat/agent_2", "/settings", "/briefing"]) {
        urls.push(hxiTargetForRoute(RT, mode, route).url);
      }
    }
    // Every address shares the origin and pathname `/`, so the rule reduces to the fragments: reload exactly when the target has one that differs from the current one.
    for (const a of urls) {
      for (const b of urls) {
        const hash = new URL(b).hash;
        expect(needsDocumentReload(a, b), `${a} -> ${b}`).toBe(hash !== "" && hash !== new URL(a).hash);
      }
    }
    // Round 1, F1: after a crew conversation, the main surface and each fallback boot with no crew link.
    const crew = hxiTargetForRoute(RT, "compact", "/chat/agent_1").url;
    for (const route of ["/", "/chat", "/briefing", "/capture"]) {
      const target = hxiTargetForRoute(RT, "compact", route).url;
      expect(needsDocumentReload(crew, target), route).toBe(true);
      expect(hxiReads(target).crew, route).toBeNull();
    }
  });

  it("X4 leaves the main surface when the HXI refuses the id, and never reads an injected key", () => {
    const long = hxiReads(hxiTargetForRoute(RT, "compact", routeOf(`probos://chat/${"a".repeat(129)}`)).url);
    expect(long.shell).toBe("compact");
    expect(long.crew).toBeNull();
    // The crew reader's other refusals (validCrewLinkId): an id padded with whitespace, and one holding a control character.
    for (const route of ["/chat/ a", "/chat/a\u0001"]) {
      expect(hxiReads(hxiTargetForRoute(RT, "compact", route).url).crew, JSON.stringify(route)).toBeNull();
    }
    const injected = hxiReads(hxiTargetForRoute(RT, "full", "/chat/a&view=settings").url);
    expect(injected.view).toBeNull();
    expect(injected.crew).toEqual({ kind: "crew", agentId: "a&view=settings" });
  });
});
```

If vitest cannot resolve the three `../../../ui/src/...` imports, or one of them pulls a package `desktop/` does not install, **hard stop to the Architect**. Do not copy the readers into `desktop/`: a copy would not cross the seam.

### Slice B, Section 6: new file `desktop/src/main/deepLinkInbox.ts` (P-IN-1)

```ts
/**
 * BF-1054 (#2138): holds deep links that arrive before the app is ready (D3 of
 * `prompts/bf-1054-tray-host-routes.md`). macOS can deliver `open-url` before
 * `app.whenReady()`, when no window can be built. Links delivered before
 * `open()` wait in arrival order; `open()` hands them over once, in that
 * order; after it, each link is handed over at once. Pure: no Electron
 * dependency.
 */

export interface DeepLinkInbox {
  deliver(raw: string): void;
  open(): void;
}

export function createDeepLinkInbox(handle: (raw: string) => void): DeepLinkInbox {
  let pending: string[] | null = [];
  return {
    deliver(raw: string): void {
      if (pending === null) {
        handle(raw);
        return;
      }
      pending.push(raw);
    },
    open(): void {
      if (pending === null) return;
      const queued = pending;
      pending = null;
      for (const raw of queued) handle(raw);
    },
  };
}
```

### Slice B, Section 7: `desktop/src/main/index.ts`

**P-IX-6** (import, `:61-63`):

SEARCH:
```ts
import { startOsActivityWatcher } from "./osActivityWatcher.js";

/**
 * AD-817: runtime URL is now operator-configurable via the wizard and
```
REPLACE:
```ts
import { startOsActivityWatcher } from "./osActivityWatcher.js";
import { createDeepLinkInbox } from "./deepLinkInbox.js";

/**
 * AD-817: runtime URL is now operator-configurable via the wizard and
```

**P-IX-7** (the `open-url` listener, `:450-456`):

SEARCH:
```ts
  // macOS deep-link delivery path (no-op on Windows; harmless to register).
  app.on("open-url", (event, url) => {
    event.preventDefault();
    handleDeepLinkArg(url);
  });

  app.whenReady().then(() => {
```
REPLACE:
```ts
  // macOS deep-link delivery path (no-op on Windows; harmless to register).
  // BF-1054 (#2138) D3: macOS can deliver a link before `ready`, when no window
  // can be built; the inbox holds such links until the drain below.
  const earlyLinks = createDeepLinkInbox(handleDeepLinkArg);
  app.on("open-url", (event, url) => {
    event.preventDefault();
    earlyLinks.deliver(url);
  });

  app.whenReady().then(() => {
```

**P-IX-8** (the drain, after the cold-start argv loop, `:650-657`):

SEARCH:
```ts
    // Any deep-link in initial argv (cold-start launch from URL).
    for (const arg of process.argv.slice(1)) {
      if (arg.toLowerCase().startsWith("probos://")) {
        handleDeepLinkArg(arg);
      }
    }

    logInfo("tray initialized", { status: connection.state });
```
REPLACE:
```ts
    // Any deep-link in initial argv (cold-start launch from URL).
    for (const arg of process.argv.slice(1)) {
      if (arg.toLowerCase().startsWith("probos://")) {
        handleDeepLinkArg(arg);
      }
    }
    // BF-1054 (#2138) D3: links macOS delivered before `ready`, in arrival
    // order; from here on the inbox hands each link over at once.
    earlyLinks.open();

    logInfo("tray initialized", { status: connection.state });
```

### Slice B, Section 8: new file `desktop/src/main/deepLinkInbox.test.ts` (P-IN-T)

```ts
import { describe, it, expect } from "vitest";
import { createDeepLinkInbox } from "./deepLinkInbox";

// BF-1054 (#2138): D3 of prompts/bf-1054-tray-host-routes.md.
describe("createDeepLinkInbox (BF-1054 D3)", () => {
  it("B1 hands over nothing before open", () => {
    const handled: string[] = [];
    const inbox = createDeepLinkInbox((raw) => handled.push(raw));
    inbox.deliver("probos://chat");
    expect(handled).toEqual([]);
    inbox.open();
    expect(handled).toEqual(["probos://chat"]);
  });

  it("B2 hands over early links in arrival order", () => {
    const handled: string[] = [];
    const inbox = createDeepLinkInbox((raw) => handled.push(raw));
    inbox.deliver("probos://a");
    inbox.deliver("probos://b");
    inbox.deliver("probos://c");
    inbox.open();
    expect(handled).toEqual(["probos://a", "probos://b", "probos://c"]);
  });

  it("B3 hands each early link over once, however often open runs", () => {
    const handled: string[] = [];
    const inbox = createDeepLinkInbox((raw) => handled.push(raw));
    inbox.deliver("probos://a");
    inbox.open();
    expect(() => inbox.open()).not.toThrow();
    expect(handled).toEqual(["probos://a"]);
  });

  it("B4 hands a link over at once after open", () => {
    const handled: string[] = [];
    const inbox = createDeepLinkInbox((raw) => handled.push(raw));
    inbox.open();
    inbox.deliver("probos://chat");
    expect(handled).toEqual(["probos://chat"]);
  });
});
```

**Focused command** (in `desktop`, after each slice):
```
npx vitest run src/main/routeUrl.test.ts src/main/routeUrl.seam.test.ts src/main/deepLinkInbox.test.ts src/main/trayMenu.test.ts src/main/deepLink.test.ts src/main/notifications.test.ts
npx vitest run
npm run build
```
and, from the repository root, the runtime leg of the seam on the build base:
```
d:/ProbOS/.venv/Scripts/pytest.exe tests/test_bf1014_hxi_cache_policy.py -q -n 0 -k "root_document or index_html"
```

## 7. Mutation table (to execute; not run)

Standards (`docs/development/engineering-principles.md`): run the unmutated baseline first (the focused vitest line above) and abort if it is red; mutate in place with a `.mutbak` sibling and restore in `finally`; each anchor is one line; an anchor not found is INERT, not killed; a timeout is INVALID. **Campaign of record:** none yet. Whoever runs this table first records the base tree and the sha256 of `routeUrl.ts`, `deepLinkInbox.ts` and the three test files; a Builder whose files match does not repeat it. "Killed by" is a hand trace, to be confirmed by the run. M1 to M17, M22 and M23 are in `routeUrl.ts` (slice A), M18 to M21 in `deepLinkInbox.ts` (slice B). Round 1 replaced M12 to M17 (the old D2 anchors are gone) and added M22; round 2 added M23.

| # | Mutant (anchor -> replacement) | Killed by |
|---|---|---|
| M1 | `  return mode === "compact" ? "#compact" : "";` -> `  return "";` | R1, R2, R5, X1 |
| M2 | `  const name = segments.length > 0 ? segments[0].toLowerCase() : "";` -> `  const name = segments.length > 0 ? segments[0] : "";` | R2 |
| M3 | `  const segments = path.split("/").filter((segment) => segment !== "");` -> `  const segments = path.split("/");` | R1 (`/` gives two empty segments: fallback), R8 |
| M4 | `  const cut = route.search(/[?#]/);` -> `  const cut = route.search(/#/);` | R6 |
| M5 | `    const lead = mode === "compact" ? "#compact&" : "#";` -> `    const lead = "#compact&";` | R3, X2 |
| M6 | `  if (name === "chat" && segments.length === 2) {` -> `  if (name === "chat" && segments.length === 3) {` | R3, X2 |
| M7 | `  if (name === "settings" && segments.length === 1) {` -> `  if (name === "setting" && segments.length === 1) {` | R4, X1 |
| M8 | `  if (name === "settings" && segments.length === 1) {` -> `  if (name === "settings") {` | R5 (`/settings/x`) |
| M9 | `  const fallback: HxiTarget = { url: main, surface: "main", fallback: true };` -> `  const fallback: HxiTarget = { url: main, surface: "main", fallback: false };` | R5, R7 |
| M10 | `      agent = encodeURIComponent(segments[1]);` -> `      agent = segments[1];` | R7, R10, X4 |
| M11 | `  if (segments.length === 0 \|\| (name === "chat" && segments.length === 1)) {` -> `  if (segments.length === 0) {` | R2 |
| M12 | ``  return `${originOf(runtimeUrl)}/#desktop&view=${id}`; `` -> ``  return `${originOf(runtimeUrl)}/#view=${id}`; `` | R4, R6, R9, R11, X1 (`isPad` true: shell `mobile`) |
| M13 | `  if (target.hash === "") return false; // no fragment: a full load` -> `  // removed` | S3, X3 |
| M14 | `  return current.href === target.href;` -> `  return true;` | S6 (other origin), S7 |
| M15 | `  current.hash = "";` -> `  // removed` | S1, S4, X3 |
| M16 | `  target.hash = "";` -> `  // removed` | S1, S4, S5, X3 |
| M17 | `    return false; // an address that does not parse (a window that has loaded nothing)` -> `    return true; // ...` | S6 (`""`) |
| M18 | `      if (pending === null) {` -> `      if (pending === null \|\| true) {` | B1 |
| M19 | `      pending.push(raw);` -> `      pending.unshift(raw);` | B2 |
| M20 | `      if (pending === null) return;` -> `      if (false) return;` | B3 (iterating `null` throws) |
| M21 | `      pending = null;` -> `      pending = [];` | B4 |
| M22 | `    return new URL(runtimeUrl).origin;` -> `    return runtimeUrl;` | R11 |
| M23 | `  if (current.hash === target.hash) return false; // the same fragment: nothing for a reload to apply` -> `  // removed` | S2, X3 |

The table escapes the pipes of M11 and M18: their operator is a plain `||`.

**Survivors by design (not unit-killable; `index.ts` cannot be imported by a test, section 5):** W1 `showAndRoute` builds its address some other way than `hxiTargetForRoute`; W2 `loadRuntimeAddress` drops the reload; W3 the `open-url` listener calls `handleDeepLinkArg` directly; W4 `earlyLinks.open()` is removed. The Diff Reviewer checks each against P-IX-2, P-IX-3, P-IX-7 and P-IX-8; W1 and W2 are also covered by the live check (section 14). Also survivors: the wording of comments and log messages, and the `catch` of `originOf` (every writer of the runtime URL validates it, section 11, so no value that reaches `originOf` fails to parse; no test feeds it one).

## 8. What This Does NOT Change

- Everything under `ui/` and `src/`: the runtime's static mount (`api.py:461`), its 404s, and every HXI reader. The seam test imports three `ui/src` modules read-only.
- `deepLink.ts` and its tests (BF-1034's), `trayMenu.ts` and its routes, `notifications.ts`, `singleInstance.ts`, `preload/`, `connectionStateMachine.ts`, `runtimeConfig.ts`, `package.json`, the lock, `tsconfig.json`, `vitest.config.ts`, the CI workflow.
- In `index.ts`: the `second-instance` listener (`:438-448`), the `did-fail-load` handler (`:380-393`, blind spot 1), the loads from `data:` pages and fresh windows (D2), first-run handling, the IPC handlers.
- No config field, IPC channel, event, route or log line removed. The live data directory is not read or written.

## 9. Acceptance Criteria

**Slice A (P2):**
- Red first: with the two test files added and P-RU-1 not yet applied, both fail to import `./routeUrl`; with P-RU-1 applied, all 22 cases pass.
- The issue's acceptance: for every route the tray host can load (the four tray routes, X1; the parser's routes, X2 and R5), the address has pathname `/` and no query (the address the runtime answers 200, `tests/test_bf1014_hxi_cache_policy.py:54-58`) and the HXI's own readers read the D1 surface or the main surface; never a 404 path. An unknown `/api/...` path still answers the API's JSON 404: nothing under `src/` changes. The comment at `index.ts:112-114` is replaced by P-IX-2's, which matches the result.
- `trayMenu.test.ts:191` unchanged and green.
- M1 to M17, M22 and M23 killed.
- Round 1 and round 2: a load that gives the current address of a runtime document a different, non-empty fragment is followed by a reload, and a load that leaves the fragment as it is is not (D2; S1, S2, X3); Settings selects the desktop shell under the device gate (D1; X1); the configured runtime URL's origin is loaded whatever accepted form it has (D1; R11).

**Slice B (P3):**
- B1 to B4 pass; M18 to M21 killed.
- A link delivered before `ready` is queued and handed to `handleDeepLinkArg` after the window and the runtime URL exist, in arrival order (D3; B1, B2; wiring W3, W4 by review).

**Both:**
- `npx vitest run` in `desktop` green (115 cases after slice A, 119 after slice B, on a base with #1992's 93); `npm run build` succeeds; CI's `desktop-tests` job green.
- `npx tsc --noEmit -p tsconfig.json` in `desktop` reports no new error in a file under `desktop/src`. Errors it reports in `ui/src` files reached through the seam test's type graph (the desktop project installs no React or store types) are expected and recorded in the PR, not fixed.
- The tracker commit leaves `scripts/gen_ad_ledger.py --check` green; the broad gate (`scripts/run_test_gate.py --label <issue> --receipt logs/gates/<issue>.receipt.json`) is green on the committed tree.
- Verify all changes comply with the Engineering Principles in `.github/copilot-instructions.md`.
- **License posture:** no new dependency.

## 10. Verified Against Codebase (2026-12-13, base `0fb7324149e6521d9b999f6199aa8abef0bbfe5a`)

Each line was opened in this worktree.

```
desktop/src/main/index.ts
  33: import { parseDeepLink } from "./deepLink.js";
  44: import { logInfo, logWarn } from "./logger.js";
  61: import { startOsActivityWatcher } from "./osActivityWatcher.js";
  111: function urlForViewMode(mode: ViewMode, route = "/"): string {
  112-114: the comment "the runtime serves the same `index.html` on every path"
  125-127: function urlForManagementView(id: ViewTarget): string { return `${getRuntimeUrl()}/#view=${id}`; }
  186: function showAndRoute(route: string): void {
  190-191: if (!mainWindow || mainWindow.isDestroyed()) { createMainWindow();
  204-205: const target = urlForViewMode(viewMode, route); mainWindow.loadURL(target).catch(
  229-230: const target = urlForManagementView(id); mainWindow.loadURL(target).catch(
  270-271: mainWindow.setSize(width, height); mainWindow.loadURL(urlForViewMode(mode)).catch(
  300: onOpenRoute: (route) => showAndRoute(route),
  342: mainWindow = new BrowserWindow({
  375: { showAndRoute },        (reconnect notice, no route)
  380-393: did-fail-load handler loads disconnectedHtml on any failure
  407, 500, 627: loadURL(urlForViewMode(viewMode))  (one argument)
  411-419: handleDeepLinkArg -> parseDeepLink -> showAndRoute(parsed.route)
  438-448: app.on("second-instance", ...)
  451-454: app.on("open-url", ... handleDeepLinkArg(url))
  456: app.whenReady().then(() => {
  457: runtimeUrl = resolveRuntimeUrl(...)
  488: createMainWindow();
  520: notify(coerced, { showAndRoute });
  650-655: cold-start argv loop
  657: logInfo("tray initialized", ...)
  675: bootstrap();
desktop/src/main/trayMenu.ts
  10: export type ViewMode = "compact" | "full";
  18-19: export type ViewTarget = "agents" | "skills" | "settings" | "wardroom" | "work" | "system";
  95, 106, 111, 135: onOpenRoute("/"), ("/briefing"), ("/capture"), ("/settings")
desktop/src/main/trayMenu.test.ts
  191: expect(routes).toEqual(["/", "/briefing", "/capture", "/settings"]);
desktop/src/main/notifications.ts
  32-36: if (args.route) { ... activator.showAndRoute(route); }
  51-65: coerceTaskDonePayload accepts any non-empty string route
desktop/src/main/runtimeConfig.ts
  23: export const DEFAULT_RUNTIME_URL = "http://127.0.0.1:18900";
  39-51: isValidRuntimeUrl: new URL(value); http/https only; pathname "/" or ""; rejects a non-empty search or hash
         (an empty `?` or `#` gives u.search/u.hash "" and passes: b12-probe_f3-out.txt, round 1)
  44-46: reject paths/search/hash -- runtime URL is an origin only
  54-56: normaliseRuntimeUrl strips trailing slashes
  64-65, 75-79, 103-104: each loaded value passes isValidRuntimeUrl before normaliseRuntimeUrl
desktop/src/main/index.ts (round 1)
  70: let runtimeUrl = DEFAULT_RUNTIME_URL;   600: runtimeUrl = next;  (after :589 isValidRuntimeUrl, :593 normaliseRuntimeUrl)
  78-80: WINDOW_SIZE compact 480 x 760, full 1200 x 800
  119-124: the AD-841d comment "The `#view=<id>` hash IS the entire hash"
ui/src/entryRoute.ts (round 1)
  13-15: compact key -> compact; desktop key -> desktop; else isPad ? mobile : desktop
ui/src/hooks/useBreakpoint.ts
  12-13: if (w > 768) return 'tablet'; return 'mobile';
ui/src/MobileShell.tsx
  175: installConversationShellReaders(...)  (its only address reader)
ui/src/App.tsx (round 1)
  108: installRoomUrlSync(...)
ui/src/navigation/conversationShell.ts (round 1)
  119-120: "Reads only: no history write, no other view."
ui/src/navigation/destinations.ts (round 1)
  171-172: const ref = parseCrewDeepLink(hash); if (ref === null) return NO_CLEANUP;
ui/src/navigation/roomUrl.ts (round 1)
  146-158: installRoomUrlSync writes the open room's address, or strips a crew/room link, on a room change
  197-220: onLinkOutcome strips a link the roster or server refuses
desktop/src/main/logger.ts
  23: `[${time}] [${level.toUpperCase()}] AD-759: ${msg}${ctxStr}`
desktop/vitest.config.ts
  4-8: environment "node", include ["src/**/*.test.ts"], globals true
desktop/package.json
  16: "test": "vitest run";  24: "electron": "^45.5.0"
.github/workflows/ci.yml
  159-185: desktop-tests job: actions/checkout (whole repository), npm ci, npm run test, npm run build
src/probos/api.py
  461: app.mount("/", CacheAwareStaticFiles(directory=str(_ui_dist), html=True), name="hxi")
tests/test_bf1014_hxi_cache_policy.py
  51: return TestClient(api_module.create_app(runtime, ui_dist=dist))
  54-58: test_root_document_gets_no_cache: GET / -> 200, the root document
ui/src/main.tsx
  31: const entryTarget = resolveEntryTarget(window.location.hash, isPadDevice());
ui/src/entryRoute.ts
  9-16: resolveEntryTarget: keys via URLSearchParams after one '#', lowercased; compact > desktop > device
  (no import statements)
ui/src/deepLinkView.ts
  13: import { openDestination } from './navigation/destinations';
  28-38: ViewTarget and VIEW_TARGETS: work, system, agents, wardroom, skills, settings
  50-58: parseViewTarget
ui/src/navigation/destinations.ts
  13: import { hostAgentId } from '../components/chats/chatFilters';   (14-15: import type)
  41: const MAX_AGENT_ID_LENGTH = 128;
  96-99: validCrewLinkId
  123-129: parseCrewDeepLink
ui/src/components/chats/chatFilters.ts
  12-13: import type ... (its only imports)
ui/src/App.tsx
  93: applyDeepLinkView(window.location.hash, ...)   100-102: installAddressReaders(...)
ui/src/navigation/roomUrl.ts
  251-259: installHashNavigation: initial applyLinks(hash); on hashchange applyDeepLinkView + applyLinks
ui/src/CompactApp.tsx
  164: installConversationShellReaders({ target: window, location: window.location, ... })
ui/src/navigation/conversationShell.ts
  123-151: crew and room readers at boot and on hashchange; no view reader
ui/src/hooks/usePadDevice.ts
  43-45: isPadDevice = coarse pointer AND mobile breakpoint (false on a desktop mouse)
docs/getting-started/desktop.md
  16-17: `probos://` deep-link scheme (e.g. `probos://briefing?date=today`) ...
git ls-files --eol: i/lf w/crlf for index.ts, deepLink.ts, desktop.md, entryRoute.ts, deepLinkView.ts, destinations.ts
static count of it( in desktop/src: 85 across 10 files
```

The runtime's HTTP answers were re-run by the orchestrator before the build (2026-12-13; a scratch probe outside the repository over the production `create_app(runtime, ui_dist=dist)` of the head of #2139, `probos.__file__` printed, each status asserted): `/`, `/index.html` and a hashed asset 200; `/chat`, `/chat/`, `/chat/agent_1`, `/chat?x=y`, `/briefing`, `/briefing?date=today`, `/capture`, `/settings` and `/nosuchroute` 404; `/docs`, `/redoc` and `/openapi.json` 200; `/docs/` 404. All sixteen held.

## 11. Absence Verified (2026-12-13)

```
CLAIM: the HXI does no path routing and reads no query except `token`
RUN:   Grep "location\.search|location\.pathname" in ui/src, excluding tests
FOUND: useWebSocket.ts:11, crewScopeFetch.ts:6, useConsultedTrace.ts:79, threadApi.ts:101,
       BridgeNotifications.tsx:38 (all .get('token')); roomUrl.ts:131 (writes pathname+search back)
HOLDS: yes
RE-RUN (orchestrator, 2026-12-13): git grep -E "location\.(href|search|pathname)|searchParams|new URLSearchParams\(|document\.location|URL\(window" in ui/src, excluding tests:
       the two `new URL(window.location.href)` uses (CompactApp.tsx:51, MobileShell.tsx:36) only set the hash and reload; the other readers are the five `token` reads above and the hash
       readers (entryRoute.ts:12, deepLinkView.ts:52, destinations.ts:125 and :140, roomUrl.ts:38, :83 and :87); the remaining URLSearchParams uses build query strings for API calls
       (CloudPicker.tsx:130, ownedStepsApi.ts:445, useStore.ts:2259)
HOLDS: yes

CLAIM: CompactApp reads no `#view=` target (so no Settings link)
RUN:   Grep "openSettings|parseViewTarget|applyDeepLinkView|installConversationShellReaders\(" in ui/src/CompactApp.tsx
FOUND: :164 installConversationShellReaders only
HOLDS: yes

CLAIM: no HXI surface for briefing or capture
RUN:   Grep -i "briefing|quickCapture|QuickCapture" in ui/src (non-test files); Grep "DailyBriefingPanel" in ui/src
FOUND: DailyBriefingPanel.tsx, BriefingCard.tsx, GlassLayer.tsx; DailyBriefingPanel is referenced only by
       its definition (:20) and __tests__/DailyBriefingPanel.test.tsx; VIEW_TARGETS (deepLinkView.ts:31-38) has no briefing
HOLDS: yes (BriefingCard in GlassLayer is not reachable by any hash)

CLAIM: nothing in the product emits a probos:// link
RUN:   Grep "probos://" across the repository (files)
FOUND: prompts/ (4), PROGRESS.md, docs/getting-started/desktop.md, docs/architecture/experience.md,
       docs/development/roadmap.md, desktop/src/main/{deepLink.ts, deepLink.test.ts, singleInstance.test.ts, index.ts}
HOLDS: yes, no file under src/ or ui/

CLAIM: notifyTaskDone has no caller in ui/src
RUN:   Grep "notifyTaskDone" in ui/src
FOUND: no matches
HOLDS: yes

CLAIM: no desktop test imports index.ts
RUN:   Grep 'from "\./index|vi\.mock\("electron"' in desktop/src
FOUND: notifications.test.ts:9 (mocks electron for notifications.ts only)
HOLDS: yes

CLAIM: the desktop host does not treat an aborted load differently (blind spot 1)
RUN:   Grep "errorCode|-3|ABORT" in desktop/src/main
FOUND: index.ts:382-387 (passes errorCode through), connectionStateMachine.ts:20, a -106 test; no -3 check
HOLDS: yes

CLAIM (round 1): only the full App keeps the hash in step with the open room (D2)
RUN:   Grep "installRoomUrlSync\(" in ui/src
FOUND: App.tsx:108 and roomUrl.ts:146 (the definition); the rest are __tests__ and *.test.tsx files
HOLDS: yes

CLAIM (round 1): the mobile shell has no Settings reader (D1's settings row)
RUN:   Grep "parseViewTarget|applyDeepLinkView|installAddressReaders|openSettings" in ui/src/MobileShell.tsx
FOUND: no matches (its address reader is installConversationShellReaders, :175)
HOLDS: yes

CLAIM (round 1): no desktop test pins the management address
RUN:   Grep "#view=|#desktop" in desktop/src
FOUND: index.ts:121, :123, :126 only (the code P-IX-2 replaces)
HOLDS: yes

CLAIM (round 1): every writer of the runtime URL validates it (D1, the originOf survivor)
RUN:   Grep "DEFAULT_RUNTIME_URL\s*=|isValidRuntimeUrl\(|normaliseRuntimeUrl\(" in desktop/src/main, non-test files;
       Grep "runtimeUrl =" in index.ts
FOUND: runtimeConfig.ts:23 (the default), :64-65, :75-79, :103-104; index.ts:70 (the default), :457 (resolveRuntimeUrl),
       :589-600 (validated, normalised, assigned)
HOLDS: yes

CLAIM (round 1): the runtime sends no HTTP Basic challenge (D1, credentials not carried)
RUN:   Grep -i "HTTPBasic|WWW-Authenticate|basic_auth" in src/probos
FOUND: federation/mcp_server.py:260 and federation/a2a/server.py:134, both "Bearer"
HOLDS: yes

CLAIM: routeUrl.ts and deepLinkInbox.ts do not exist
RUN:   Glob desktop/src/**/*
FOUND: 25 files, neither name among them
HOLDS: yes
```

## 12. Check again at build time

On main after #1992's merge: `git ls-files --eol` for the two edited files; each SEARCH text of P-IX-1 to P-IX-8 and P-DOC-1 occurs once; `desktop/src/main/deepLink.test.ts` holds 20 `it(` cases and the suite 93; `parseDeepLink("probos://chat/")` returns `/chat` (X2 depends on it). If an anchor moved, re-anchor by content; if one is gone, hard stop to the Architect.

## 13. Prior Art and Blind Spots

- **Internal prior art.** AD-841d (`index.ts:119-127`) already routes management surfaces as `/#view=<id>` in the full HXI; D1's `/settings` row takes that choice (the full HXI for a management surface) and adds the `desktop` key, `/#desktop&view=settings`: the bare address reaches the mobile shell on a touch device with the 480 px compact window (round 1, F2). AD-1308 S3b recorded F88 (`prompts/ad-1308-s3b-one-way-in-on-every-shell.md:640`): "the tray app cannot receive a crew link ... Compact reads `#compact&view=crew&agent=<id>` after 3b, but nothing can deliver it to the tray". D1's `chat/<id>` row delivers that hash. Absorbed both. The orchestrator may note F88's delivery gap as met by this change on the AD-1308 tracking; this contract claims no closure there.
- **External prior art (1 search, 1 fetch, 2026-12-13).** Electron's `app` page (https://www.electronjs.org/docs/latest/api/app): register `open-url` early, a listener registered on `ready` misses the launch URL; `second-instance` is guaranteed after `ready`. Absorbed in D3. A search for `loadURL` with a hash-only change returned Electron's commit title "fix: promise resolved to early when browser initiated in-page navigation v2 (#39597)" and a related pull request; not read by the Architect. On round 1 the Diff Reviewer and the orchestrator read PR #39597 (https://github.com/electron/electron/pull/39597): it fixes a promise that resolved too early, not one that never resolved. D2 now rests on the orchestrator's measurements on 45.5.0 (Revision section), not on the PR. `docs/research/reference-projects.md` not consulted: a bug fix in Electron host plumbing, no listed project is an Electron host. `docs/research/` has no study of this.
- **Blind spot 1, an aborted load may show "runtime unreachable" (pre-existing; not reproduced on Electron 45.5.0; not fixed here).** The `did-fail-load` handler (`index.ts:380-393`) loads the disconnected page on any failure, and the cold-start paths issue two loads back to back: `createMainWindow()` loads the main surface (`:407`, called at `:488`), then the argv loop (`:650-655`) or slice B's drain routes a link; the window-recreate path does the same (`:190-191`, then `:204`). Measured by the orchestrator on the locked 45.5.0 (round 1, a scratch probe outside the repository): a new window starts a first load that stays in flight, and a link load follows 0, 20, 100, 200 or 350 ms later (4 runs each). In all 20 runs the first call's promise rejected with ERR_ABORTED, the second resolved, the window ended on the link's address with a document booted from its hash, and `did-fail-load` did not fire once. So a superseded load does not reach the handler on this version, and a cold-start link does not end on the disconnected page. Not covered: the real tray host with a real runtime (live check step 5), and other Electron versions.
- **Blind spot 2, D2's premise (measured on Electron 45.5.0, round 1).** The two facts D2 rests on held in every run: a `loadURL` that gives the current address a different, non-empty fragment is an in-page navigation whose promise resolves, and `reload()` after it loads a new document that boots with the target's hash (counts in the Revision section). Not covered: other Electron versions, a packaged build, other platforms; the live check's steps 3 and 4 show it on the real host.
- **Blind spot 3, Settings in a compact window.** `/settings` loads the full HXI in the compact window size, as Management > Settings does today; the tray's Open chat returns to the compact chat. Not changed.
- **Blind spot 4, macOS is inert until packaged.** Electron's documentation requires the scheme in `Info.plist` (`CFBundleURLTypes`) for `open-url`; the repository has no macOS packaging (the `package` script defers installers to AD-759b, `desktop/package.json:15`). Slice B is correct code on a path that no build can reach yet.
- **Blind spot 5, a throwing handler in the drain.** If `handleDeepLinkArg` throws while `open()` drains, the remaining queued links are not handed over, and the exception propagates from the `whenReady` callback, as one from the argv loop would today. Not guarded: `handleDeepLinkArg` logs and returns on every refusal.
- **Blind spot 6, full-mode addresses under the device gate (round 1).** Full mode's main and crew addresses carry no shell key, so a touch-primary device with the full window narrowed to 768 px or less would get the mobile shell (`entryRoute.ts:13-15`). The full window is set to 1200 px (`index.ts:80`); not changed here.
- **Blind spot 7, two calls in one tick, and a call from a load's continuation (measured on Electron 45.5.0, round 1; not guarded).** (a) Two `loadRuntimeAddress` calls in the same synchronous burst on a loaded document end on the FIRST address, and one of the two promises rejects with ERR_ABORTED (4 of 4 at 0 ms; with the calls 30, 150 or 400 ms apart the second address won, 12 of 12). (b) A `loadURL` that gives the current address a different, non-empty fragment, made in the same tick as the previous load's promise resolution, rejects with ERR_FAILED although the navigation happens (4 of 4; one tick or more later, 0 of 12), so a reload placed in `.then` would be skipped for such a call. Neither is reachable from the host's callers today: `showAndRoute`, `showManagementView` and `applyViewMode` each run from one tray click, one OS-delivered link, one notification click or one IPC call, and the only `.then` after a `loadURL` in `index.ts` is the helper's own (`:148`); a cold start, where the window's first load is still in flight, is the cross-document case of blind spot 1. Not guarded; the likely repair is a 'latest call wins' guard (a counter checked before `reload()`),         for the follow-up the orchestrator files.
- **Blind spot 8, the same address after a pick in the compact sidebar (round 2; not changed).** The compact shell writes no hash (`conversationShell.ts:119-120`), so after a crew link or Open chat the window's address does not follow a pick in its sidebar. Loading that same address again keeps the document (D2): Open chat after a sidebar pick stays on the picked conversation, as before this change, and a second link or notification click for the crew member whose link loaded the window stays on the picked conversation instead of returning to that member. The full App keeps its hash in step with the open room (`installRoomUrlSync`, `roomUrl.ts:146-158`), so in full mode an identical address names what is on screen. The repair that keeps both the drafts and the landing is an address sync in the compact shell (HXI lane, D4), after which D2's rule is exact.
- **Considered, deferred.** No reload when both addresses are crew links in the same shell (the readers apply a crew link: `conversationShell.ts:146-151`, `roomUrl.ts:251-259`), which would keep the drafts on a notification click to another conversation; it needs the host to classify the current address, which the full App rewrites (`roomUrl.ts:146-158`), so it duplicates HXI parsing in the host (round 2). The compact shell's address sync (blind spot 8, HXI lane). A `#view=briefing` surface using the unmounted `DailyBriefingPanel` (HXI lane; D1's `briefing` row changes when it lands); a cap on the early-link queue (D3); passing `probos://docs` through (D1); a stricter `isValidRuntimeUrl` that refuses an empty `?` or `#`, surrounding spaces and credentials (round 1, F3; D1 derives the origin instead, and the validator is #2138's follow-up for the orchestrator to file).

## 14. Rollout

**Commits:** this prompt; slice A (P-RU-1, P-IX-1 to P-IX-5, P-DOC-1, P-RU-T, P-RU-S); slice B (P-IN-1, P-IX-6 to P-IX-8, P-IN-T); the trackers. Put each entry at the top of its log (PROGRESS.md directly under `# ProbOS Progress`; DECISIONS.md directly under `## Era V` at `DECISIONS.md:11`), then run `d:/ProbOS/.venv/Scripts/python.exe scripts/gen_ad_ledger.py` and `... --check`; commit what the generator writes. If slice B is cut, drop its sentences from both entries.

PROGRESS.md entry:
```
**BF-1054 (2026-12-13), #2138 -- the tray host loads every route as a hash on the runtime's root document; macOS links that arrive before ready wait for the window.**
- **Cause.** `showAndRoute` loaded `${runtimeUrl}${route}`. The runtime's HXI mount (`StaticFiles(html=True)`) answers 404 for a path that names no file, so `/chat`, `/chat/` plus an agent id, `/briefing`, `/capture` and `/settings` answered 404, and the tray's Daily briefing, Quick capture and Settings items and every accepted deep link to one of those routes showed `{"detail":"Not Found"}`; the comment that said otherwise was wrong. Separately, a macOS `open-url` link could build a window before `ready`.
- **Change.** `desktop/src/main/routeUrl.ts` maps each route to `/` plus the hash the HXI reads (D1 of the contract: the main surface, a crew member's conversation, Settings, or the main surface as a logged fallback); a load that gives the current address a different, non-empty fragment is followed by a reload, and an address with a fragment loaded again keeps the document and its unsent drafts (D2). `deepLinkInbox.ts` holds links delivered before `ready` and hands them over in arrival order after the cold-start argv loop (D3). Nothing under `ui/` or `src/` changes.
- **The Captain sees.** After the next restart of the tray host: the surfaces in D1's table, and no 404 page from the tray or a deep link. Daily briefing and Quick capture open the main surface until the HXI has those surfaces.
- **Recorded, not done.** Two loads requested in the same tick end on the first address (blind spot 7); in compact mode the same address loaded again after a sidebar pick stays on the picked conversation (blind spot 8); full-mode addresses carry no shell key on a touch device with a narrowed window (blind spot 6); macOS stays unpackaged.
- Tests `desktop/src/main/routeUrl.test.ts`, `routeUrl.seam.test.ts`, `deepLinkInbox.test.ts` (26 vitest cases). Contract `prompts/bf-1054-tray-host-routes.md`.
```

DECISIONS.md entry:
```
### BF-1054 -- the tray host loads every route as a hash on the runtime's root document (2026-12-13, #2138)

- **The rule.** D1 of `prompts/bf-1054-tray-host-routes.md`, implemented by `hxiTargetForRoute` in `desktop/src/main/routeUrl.ts`; the reload rule is D2 there (`needsDocumentReload`), the early-link rule D3 (`deepLinkInbox.ts`).
- **Why.** The runtime's HXI mount answers 404 for a path that names no file, and the HXI reads its shell and surface only from the hash; mapping in the desktop host opens real surfaces without touching the runtime or the HXI.
- **Rejected.** A runtime fallback to `index.html` (shows one page for every route and must not shadow API, websocket, asset or data 404s); path routing in the HXI (HXI-lane change, not needed); hiding tray items that have no surface; a reload after every load whose target has a non-empty fragment and equals the current address once fragments are removed, the same address included (discards unsent drafts on every compact-mode Open chat).
```

**The PR:** title `#2138: the tray host loads every route as a hash on the runtime's root document`; body `Refs #2138` (the orchestrator completes the issue with a note after the merge, and leaves it open if slice B is cut), the "proves" and "does not prove" paragraphs below, the local vitest result, the `tsc` note (section 9), CI's `desktop-tests` result and the gate receipt.

**What the PR proves:** that every route the tray's items open, and the routes the parser returns for `probos://chat`, `probos://chat/`, `probos://chat/agent_1` and `probos://briefing?date=today`, map to an address with pathname `/` and no query, which the production mount answers 200 (`tests/test_bf1014_hxi_cache_policy.py:54-58`), and that the HXI's own readers read from it the surface D1 names, Settings in the desktop shell under the device gate too (X1, X2); that every load that gives the current address a different, non-empty fragment is followed by a reload, so the HXI applies each address at boot, that a load that leaves the fragment as it is is not (S2, X3), and that the main surface and each fallback boot with no crew link after a conversation (X3); that any runtime URL form the validator accepts loads from its origin (R11); that an id the HXI refuses, or one that tries to add a key, opens nothing unintended (X4); that early links are handed over once, in arrival order, after `open()` (B1 to B4). **What it does not prove:** what Electron does beyond the orchestrator's measurements on the locked 45.5.0 (D2 and blind spots 1, 2 and 7; the PR lists them); `isPadDevice()` on real touch hardware (X1 passes the gate's value as a parameter); the `index.ts` wiring beyond review (W1 to W4); anything on macOS; the cold-start outcome on the real tray host (blind spot 1); anything about a running tray host before the Captain's restart.

**Live check, after the Captain's next restart of the tray host,** with the runtime running and the default compact view. Not verified here.
1. Tray > **Daily briefing**: the compact chat, not `{"detail":"Not Found"}`; the log has a line with `route names no HXI surface; loading the main surface` and `/briefing`. **Quick capture**: the same with `/capture`.
2. Tray > **Settings**: the full HXI with Settings open. Tray > **Open chat** returns to the compact chat. Type a message in the composer without sending it, then Tray > **Open chat** twice: the text is still in the composer (D2, round 2).
3. Tray > **Switch to Full view**, then **Switch to Compact view**: the window shows the full HXI, then the compact chat (D2).
4. With the tray host running, PowerShell `Start-Process "probos://chat"`: the compact chat. `Start-Process "probos://chat/<id>"` with a crew agent id made of letters, digits, `_` or `-`: that crew member's conversation. Then Tray > **Open chat**, and again after a second crew link, Tray > **Daily briefing**: the compact chat (Yeo) each time, not the crew conversation (D2, round 1).
5. Optional, for blind spot 1 (a scratch probe on Electron 45.5.0 did not reproduce it): quit the tray host, then `Start-Process "probos://chat/<id>"`. If the window ends on "ProbOS runtime unreachable" while the runtime answers, blind spot 1 is real on the real host; record it on its own issue.
A `{"detail":"Not Found"}` page in steps 1, 2 or 4 means the running build predates this change.

**What this contract must not claim about the vessel:** that any route opens a surface on the Captain's machine before the restart and the live check; that Daily briefing or Quick capture have surfaces; that macOS deep links work; that a cold-start link shows its surface; anything about the live data directory, which was not read.

## Revision 2026-12-13 (orchestrator, before the build)

Built on main `232696b83994bae02c44bebce9d4757148e2e01e` (the merge of #2139). Section 12 was run there: the `index.ts` and `desktop.md` line endings (`i/lf w/crlf`), the 20 and 93 `it(` counts, and each SEARCH text once (the oracle applies all 14 edits of section 6). The Architect's text is otherwise unchanged except for these corrections, each made because a statement was wider than what was measured:
- The statements that the runtime serves the HXI document only at `/`, and answers 404 for any other HXI path, were false: `/index.html` and the built assets answer 200 (section 10, re-run). They now say that a path that names no file answers 404 (the design verdict, the two code comments, the PROGRESS and DECISIONS entries).
- "`/` plus a hash" was wider than the main address of the full view, `/` with no hash: D1, the `HxiTarget.url` comment and the P-IX-2 comment now say a hash or nothing. "The host has never carried a token" (D1) now says the host carries none: the code does not, and its history was not read.
- The header's account of what BF-1034 changed, and the PR line (the title and `Refs`), now follow what merged and the orchestrator's practice.
- Section 11's first absence claim was re-run with a broader pattern.
Not run by the orchestrator: Electron (D2 and blind spots 1, 2 and 4 stay attributed readings) and the macOS paths. The orchestrator ran the draft's 25 new tests, the full `desktop` suite (118) and its 21 mutants in a scratch worktree before the build (all as the draft names them); the build's own runs follow.

## Revision 2026-12-13, Round 1 (`claude-architect`, after the Diff Reviewer's round 1 on `d8f8aee0`)

The orchestrator's entry above is kept. Changes, each for one finding; the rules are stated in D1 and D2 only:
- **F1 (P2).** D2 now reloads after every load that changes only the hash, not only after a shell change: the HXI's hashchange readers apply nothing for a hash with no crew or room link, and the compact shell writes no hash, so neither a changed nor an unchanged fragment shows what the address selects (D2's cited lines). `namesCompactShell` is removed and `needsShellReload` is renamed `needsDocumentReload` (P-RU-1, P-IX-1, P-IX-2, the tests, the DECISIONS entry). Narrower rules rejected: "shell differs" is the defect; "fragments differ" misses a pick in the compact sidebar followed by Open chat (`#compact` to `#compact`). S1 to S7 and X3 are rewritten; the old same-shell no-reload cases (S4, S5) now reload by design; live check step 4 gains the transition.
- **F2 (P2).** `managementViewUrl` gives `#desktop&view=<id>` (D1's `settings` row); the P-IX-2 comment above `urlForManagementView` says so. Management > Settings inherits the fix through the shared helper. X1 reads the shell with `isPad` true as well as false; R4, R6 and R9 pin the new address. Blind spot 6 records full mode's unkeyed addresses, not changed.
- **F3 (P2, not a regression).** D1's `<rt>` is now derived (`originOf`, P-RU-1) instead of assumed; R11 covers the accepted non-origin forms of `b12-probe_f3-out.txt`. `runtimeConfig.ts` is unchanged; the validator is a deferred item (section 13) for the orchestrator to file on #2138's follow-up.
- **F4 (P3).** Blind spot 2 no longer attributes a never-resolving promise to #39597; D2 and the external prior-art line cite the round-1 reading of that PR.
- Counts: 26 new cases (routeUrl.test.ts 18), suite 93 -> 115 -> 119; mutation table M12 to M17 replaced, M22 added (22 rows). Not run by the Architect: vitest, Node's `URL` on the R11 values (a WHATWG-spec reading for the padded value), Electron.

## Revision 2026-12-13, Round 1 (orchestrator, after the Architect's amendment)

The Architect's text above is kept. Corrections and measurements, each stated once:
- **Electron was run.** The locked 45.5.0, installed in a scratch directory outside the repository (`node node_modules/electron/install.js`, because `--ignore-scripts` skips the install script), a hidden window and a local HTTP server. Measured: (1) a `loadURL` to another non-empty fragment of the same address is an in-page navigation, same document and no request, and its promise resolves: 36 of 36 runs one tick or more after the previous load resolved, within 1 ms in the 24 timed ones; the identical address again makes no request; (2) `reload()` after it loads a new document with one request, and that document boots with the target's hash: the helper's exact shape, 13 of 13 (once alone, 12 times as the second of two calls at least 30 ms apart); (3) the fragment-less address from an address with a fragment is a new document, and the fragment-less address to `#compact` is in-page; (4) `getURL()` returns an empty string while a new window's first load is in flight; (5) a second `loadURL` while a first is in flight, on a new window with gaps of 0 to 350 ms: the first rejects with ERR_ABORTED, the second resolves and wins, `did-fail-load` does not fire (20 of 20; blind spot 1 did not reproduce); (6) `reload()` followed at once by a load to another non-empty fragment of the same address leaves the document unchanged, and followed by a load of another address the other load wins; (7) two helper calls in one tick, and a load to another non-empty fragment of the same address in the continuation of a load's promise: blind spot 7; (8) `new BrowserWindow` before `ready` throws `Cannot create BrowserWindow before app is ready`. D2, blind spots 1, 2 and 7 and section 1 state these. Blind spot 4 (macOS) and D3's `open-url` and `second-instance` timing stay the Architect's readings of Electron's documentation.
- D2 said twice that a full load would make the reload harmless; both sentences are removed, the hypothesis having been measured.
- D1's `chat/<id>` row lists every refusal of the HXI's crew reader (`validCrewLinkId`: over 128 characters, padded, a control character), and X4 checks the padded and control-character forms as well as the 129-character one.
- The comment above `urlForViewMode` in P-IX-2 is re-wrapped; the header's Scope line says the orchestrator completes the issue after the merge (the PR carries `Refs #2138`); the dependencies table, the external prior-art line, the PR's does-not-prove sentence, live check step 5 and the PROGRESS entry's recorded line follow the measurements; blind spot 7 is new.
- Not run: macOS, a packaged build, other Electron versions, a touch device.

## Revision 2026-12-13, Round 2 (`claude-architect`, a design check before review round 2 returns)

The blocks above are kept. One finding, the orchestrator's: round 1's D2 reloaded after the same address loaded again, which discards the HXI's in-memory drafts on every Open chat (the tray's only way to raise the window) and every Settings click on Settings. Decision: reload only when the fragment changes (option B of the request). The rule is stated in D2 only; the changes:
- D2 adds the condition "the two fragments differ", the reason (drafts held only in memory) and the narrower cost; `needsDocumentReload` gains one line (P-RU-1); the `loadRuntimeAddress` comment (P-IX-2) says the same address keeps the document.
- S2 flips to no reload; S7's current address gains a different fragment so it still reaches the origin comparison (M14); X3's pair expectation is "b has a fragment and it differs from a's"; X3's F1 tail is unchanged.
- Mutation table: M15 and M16 no longer list S2 (it returns before them); M23 (the new line removed) is added, killed by S2 and X3. 23 rows.
- Blind spot 8 is new (the same address after a compact sidebar pick); section 13 defers the crew-to-crew refinement (option C) and the compact shell's address sync; the PROGRESS, DECISIONS and PR texts and live check step 2 follow.
- F1 stays repaired (S1 and X3's tail: the fragments differ). F2 and F3 are untouched. Counts unchanged: 26 new cases (routeUrl.test.ts 18), suite 115 -> 119.
- Premise corrected: before this change tray > Settings loaded `/settings` (404), so keeping the document on Settings is new behaviour, not a restoration; Open chat and Management > Settings are restorations. On the base the tray menu is set at `index.ts:332` (the request cited the candidate's lines).
- Verified 2026-12-13: `rg -n "composerDrafts: new Map|persist\(|createJSONStorage|zustand/middleware" ui/src` (non-test) -> `useStore.ts:1927` only (`:1948` on main `36026cb1`); `rg -n "draft" ui/src/store/useSettingsStore.ts` -> `:46-47`, `:110-111`; `rg -n "tray\.on\(|setContextMenu" desktop/src/main/index.ts` -> `:332` only; `roomUrl.ts:146-158` writes crew and room links only, so `#desktop&view=settings` stays while no room opens. Not run: vitest, the mutants, Electron; that the HXI keeps nothing else across a reload is read from code.

## Revision 2026-12-13, Round 2 (orchestrator, after the Architect's design check)

The Architect's rule B and its text above are kept. Measurements and one correction, each stated once:
- **The helper's shape with rule B was run on Electron 45.5.0** (a scratch probe: six new windows, hidden, and a local HTTP server). The same address with a fragment loaded three times: the document and the server's request count unchanged, 18 of 18 loads. A crew address after `#compact` (the fragments differ): a new document, one request, and its boot hash is the target's, 6 of 6; the same crew address twice more: unchanged, 12 of 12. Back to `#compact` (crew to main): a new document that boots with `#compact`, 6 of 6. The fragment-less address (the full view's main address) loaded twice: the second load makes a request and a new document, 6 of 6: that is a full load, before and after this change, and D2's rule does not reach it (`needsDocumentReload` returns false for a target without a fragment).
- D2's sentence that the same address loaded again keeps the document said more than that measurement: it now says "with a fragment", and the same qualification is made in the helper's comment (P-IX-2), X3's description and title, the acceptance bullet, the PROGRESS entry and the PR's proves paragraph.
- **R2-F1 (P3, review round 2, a regression of the round-1 amendment).** The internal prior-art line said D1's `/settings` row is AD-841d's address `/#view=<id>`; it now says the row takes AD-841d's choice (the full HXI) and adds the `desktop` key, because the bare address reaches the mobile shell under the device gate. No code changed for it: the mapper was correct.
- Review round 2 also measured, and the prompt records here, one cost of D2's reload that is not a defect: a crew link is applied twice, by the hashchange reader of the old document and again at boot, and when the old document has not cached the member's 1:1 thread, both applications ask the server for the member's default thread (`getOrCreateAgentThread` in `presentInConversationShell`, `conversationShell.ts`), one request more than without the reload (the reviewer's probe saw two thread requests).
- Not run: a live tray host, macOS, other Electron versions.
- **Rebased onto main `36026cb1475e4f929c2b954d9d4a46ebd7d49452`** (the merge of #2140, another lane's HXI slice: `ui/src/App.tsx`, `ui/src/store/useStore.ts`, the Knowledge panel and its tests; no file under `desktop/`, `src/` or `tests/`; the trackers and the ledger pair also moved, which this change re-lays on). Section 12 was re-run there: the `i/lf w/crlf` line endings, 93 tests in the `desktop` suite at main, 20 `it(` calls in `deepLink.test.ts`, and each SEARCH text once (the oracle applies all 14 edits of section 6). The `ui/` lines cited here were re-read and moved: `App.tsx` by one line (`:94` to `:93`, `:93-95` to `:92-94`, `:101-103` to `:100-102`, `:109` to `:108`), and in `useStore.ts` `composerDrafts: new Map()` `:1927` to `:1948` and the API-query `new URLSearchParams()` `:2339` to `:2259`. The absence claims of section 11 about `ui/src` were re-run with the same patterns (the readers of `location.search`, `pathname` and `URLSearchParams`; `DailyBriefingPanel`, `quickCapture`, `briefing`; `notifyTaskDone`; `probos://`; `installRoomUrlSync(`): the same files and the same result, only the line numbers above differ.

## Revision 2026-12-13, Round 3 (orchestrator, after the review's R3-F1)

The blocks above are kept. One finding, a regression of the rule-B amendment, and its repair; the predicate and the assertions are not changed:
- **R3-F1 (P3, ordinary documentation and test-title maintenance).** Descriptions confused "no reload" with "the document is kept". Measured by the review on 45.5.0 with the helper: the same compact address gives no new document and no request; the fragment removed gives a new document, one request and no extra reload; equal fragments with another query give a new document, one request and no extra reload. So a false predicate does not imply a full load, and equal fragments do not guarantee that the document is kept.
- Repaired where the prose said more than that: D2's "any other load", the comment on the `current.hash === target.hash` line (P-RU-1) and M23's row, the helper's comment (P-IX-2), X3's title (which now names its domain, the host's addresses: one origin and path), comment and description, S2's bullet, the acceptance bullet, the PROGRESS entry, the PR's proves paragraph, D2's heading and section 2's summary. The class the rule reloads for is now named once, "a load that gives the current address a different, non-empty fragment", instead of "a load that changes only the hash", which also covers a fragment's removal (a full load, no reload); it covers the full view's main address becoming a fragment (S5) too. What stays true and is stated only with its qualification: the same address with a fragment, loaded again, keeps the document (18 of 18, probe 8); the claims about Open chat say "compact-mode", because the full view's main address has no fragment and its Open chat is a full load that makes a new document, as it always has (6 of 6; stated once, in D2).
- The two history lines that still say "every load that changes only the hash" (Round 1, the Architect's F1 bullet) and that the helper's comment "says the same address keeps the document" (Round 2, the Architect's bullet) are dated records of earlier rules; this block supersedes them.

## Revision 2026-12-13, Round 4 (orchestrator, after the review's R4-F1)

The blocks above are kept. One finding, the remainder of R3-F1; no code, predicate or assertion is changed:
- **R4-F1 (P3, ordinary documentation).** Two sentences still said, without D2's class, what only a load in that class does: D2's cost sentence ("a load whose fragment changes becomes two loads") and blind spot 2 ("a fragment-only `loadURL` is an in-page navigation"). Both include a fragment's removal, which is a full load with no extra reload (measured by the review on 45.5.0 with the helper: a new document, one request, no extra reload; reachable through `applyViewMode("full")`, `index.ts:305`). Both now say "a load that gives the current address a different, non-empty fragment".
- The same generalisation was searched for in the prompt (every sentence that names a fragment or a hash together with a load, a navigation, a reload or a document), the emitted code and tests, the four commit messages, the tracker entries and the PR text, and repaired where a measured case was stated as a rule: blind spot 7 (b); (1), (6) and (7) of the "Electron was run" bullet in the Round 1 block, which now say what the probes loaded (another non-empty fragment of the same address); the DECISIONS entry's rejected alternative ("every hash-only load" now says "every load whose target has a non-empty fragment and equals the current address once fragments are removed", D2's own predicate); and the PR text's blind-spot sentence. Left as they are, because each names its case or is a dated record: the titles of S1, S4 and S5 (each loads another non-empty fragment, or the full view's main address becoming a fragment), the description of the Architect's search in section 13, and the history lines the Round 3 block names.
- Every Revision block above is a dated record; where one states the rule or its class more broadly than D2 (for example Round 2's "reload only when the fragment changes"), D2 governs.
