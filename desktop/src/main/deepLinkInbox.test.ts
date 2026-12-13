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
