/**
 * AD-1308 S1 (M3): the single-entry guard. Outside the store and the destination module, no production source reads or
 * calls the two initializers that open the crew room (`openAgentProfile`, `openGroupChatThread`): every opener goes
 * through `navigate()`. A new bypass fails here with its file and line.
 */
import { describe, expect, it } from 'vitest';

// The exclusions are the contract's: __tests__/, /test/, *.test.* and *.spec.*.
const sources = import.meta.glob<string>(
  ['/src/**/*.{ts,tsx}', '!/src/**/__tests__/**', '!/src/**/test/**', '!/src/**/*.test.*', '!/src/**/*.spec.*'],
  { query: '?raw', import: 'default', eager: true },
);

// Exactly two files may name the initializers: the store that defines them and the module that calls them.
const ALLOWLIST = ['/src/store/useStore.ts', '/src/navigation/destinations.ts'];

const MEMBER_READ = /\.(openAgentProfile|openGroupChatThread)\b/;
const BARE_CALL = /\b(openAgentProfile|openGroupChatThread)\s*(\?\.)?\(/;

/** A comment becomes blanks of the same shape, so a match keeps its line number. */
function stripComments(source: string): string {
  return source
    .replace(/\/\*[\s\S]*?\*\//g, (block) => block.replace(/[^\n]/g, ' '))
    .replace(/(^|[^:])\/\/.*$/gm, '$1');
}

function offences(file: string, source: string): string[] {
  return stripComments(source).split('\n').flatMap((text, index) => (
    MEMBER_READ.test(text) || BARE_CALL.test(text) ? [`${file}:${index + 1}: ${text.trim()}`] : []
  ));
}

describe('the single entry to the crew room (AD-1308 S1)', () => {
  it('outside store/useStore.ts and navigation/destinations.ts, no source reads .openAgentProfile or .openGroupChatThread or calls either by bare name', () => {
    const files = Object.keys(sources);
    // The probe's own premise: the scan found the code it polices, and its detector fires on real source.
    expect(files).toEqual(expect.arrayContaining([
      ...ALLOWLIST,
      '/src/components/CognitiveCanvas.tsx',
      '/src/canvas/agents.tsx',
      '/src/components/bridge/BridgeNotifications.tsx',
    ]));
    expect(files.filter((file) => /\/__tests__\/|\/test\/|\.(test|spec)\./.test(file))).toEqual([]);
    expect(offences('/src/navigation/destinations.ts', sources['/src/navigation/destinations.ts'])).not.toEqual([]);

    const bypasses = files
      .filter((file) => !ALLOWLIST.includes(file))
      .flatMap((file) => offences(file, sources[file]));
    expect(bypasses).toEqual([]);
  });

  it('self-test: the detector finds a synthetic call, an optional call and a selector read', () => {
    expect(offences('f.ts', 'openGroupChatThread(host, id);')).toHaveLength(1);
    expect(offences('f.ts', 'openAgentProfile?.(id);')).toHaveLength(1);
    expect(offences('f.ts', 'const open = useStore((s) => s.openAgentProfile);')).toHaveLength(1);
    expect(offences('f.ts', 'useStore.getState().openGroupChatThread(a, b);')).toHaveLength(1);
  });

  it('self-test: the detector ignores the names inside comments', () => {
    const commented = [
      '// openAgentProfile(id)',
      'const kept = 1; // s.openGroupChatThread(a, b)',
      '/* s.openAgentProfile(id) */',
      '/**\n * `openGroupChatThread(host, id)` was here\n */',
    ].join('\n');
    expect(offences('f.ts', commented)).toEqual([]);
    // Stripping a comment hides nothing after it, and the lines after a block comment keep their numbers.
    expect(offences('f.ts', '/* note */ openAgentProfile(id);')).toHaveLength(1);
    expect(offences('f.ts', '/* a\n b */\nopenAgentProfile(id);')).toEqual(['f.ts:3: openAgentProfile(id);']);
  });

  it("the VRM orb's click is wired to navigate", () => {
    // A ?raw pin is acceptable here: this one line IS the wiring contract of the VRM orb, and three.js cannot render
    // in jsdom, so no test can click the orb. The line fails the guard above if it goes back to calling an initializer.
    const source = sources['/src/canvas/agents.tsx'];
    expect(source).toContain("onClick={() => navigate({ kind: 'crew', agentId: agent.id })}");
  });
});
