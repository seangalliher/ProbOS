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
