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
