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
