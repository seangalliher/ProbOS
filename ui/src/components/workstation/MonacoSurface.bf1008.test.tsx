/** BF-1008 batch F (U3, Monaco 0.58.0) vitest — MonacoSurface module-load language-service switch.
 *
 * MonacoSurface hands every worker label the generic editor worker, so Monaco's worker-backed
 * language services (TypeScript, JavaScript, JSON, CSS, HTML) cannot work and each request
 * fails with an uncaught "Missing requestHandler or method". The module therefore switches them
 * off with setModeConfiguration at load, before loader.config and before any model exists
 * (JSON keeps its `tokens` feature: its colour is a mode feature, not Monarch).
 *
 * Proves: the five calls, their arguments, and their order before loader.config, at import time.
 * Cannot prove: that Monaco honours them (no page errors, tokens present); the browser harness does.
 * monaco-editor and the engine wrapper are module-mocked, so nothing heavy loads in jsdom.
 */
import { describe, it, expect, vi } from 'vitest';

const spies = vi.hoisted(() => ({
  ts: vi.fn(),
  js: vi.fn(),
  css: vi.fn(),
  html: vi.fn(),
  json: vi.fn(),
  loaderConfig: vi.fn(),
}));

vi.mock('monaco-editor', () => ({
  typescript: {
    typescriptDefaults: { setModeConfiguration: spies.ts },
    javascriptDefaults: { setModeConfiguration: spies.js },
  },
  css: { cssDefaults: { setModeConfiguration: spies.css } },
  html: { htmlDefaults: { setModeConfiguration: spies.html } },
  json: { jsonDefaults: { setModeConfiguration: spies.json } },
}));
vi.mock('@monaco-editor/react', () => ({ Editor: () => null, loader: { config: spies.loaderConfig } }));
vi.mock('monaco-editor/editor/editor.worker?worker', () => ({ default: vi.fn() }));

const noTruthyKey = (arg: unknown): boolean =>
  typeof arg === 'object' && arg !== null && !Object.values(arg).some(Boolean);

describe('MonacoSurface worker-backed language services (BF-1008 batch F)', () => {
  it('switches off typescript, javascript, css and html and keeps only json tokens, once at import', async () => {
    await import('./MonacoSurface');
    for (const spy of [spies.ts, spies.js, spies.css, spies.html, spies.json]) {
      expect(spy).toHaveBeenCalledTimes(1);
    }
    for (const spy of [spies.ts, spies.js, spies.css, spies.html]) {
      expect(noTruthyKey(spy.mock.calls[0][0])).toBe(true);
    }
    expect(spies.json.mock.calls[0][0]).toEqual({ tokens: true });
  });

  it('runs every switch before loader.config', async () => {
    await import('./MonacoSurface');
    expect(spies.loaderConfig).toHaveBeenCalledTimes(1);
    const configOrder = spies.loaderConfig.mock.invocationCallOrder[0];
    for (const spy of [spies.ts, spies.js, spies.css, spies.html, spies.json]) {
      expect(spy.mock.invocationCallOrder[0]).toBeLessThan(configOrder);
    }
  });
});
