/**
 * AD-1202 1a: the areas converted to the shared controls stay converted.
 *
 * BridgePanel.tsx and bridge/BridgeLauncher.tsx draw every control through
 * Button, IconButton and Disclosure, which carry the 24 px target, the shared
 * reset and the focus ring. A hand-rolled `<button>`, a form field, a
 * `role="button"` or an `onClick` on a non-interactive element would bring the
 * old target size, ring and keyboard gap back without failing anything else,
 * so the source of each converted file is scanned for them. It is a
 * source-level guard in the idiom of `App.bf710.test.tsx`: the files are
 * imported with `?raw`.
 *
 * Three ways this guard could pass while protecting nothing are closed here:
 * an allowlist entry that no longer matches anything (a stale exclusion), a
 * converted file that no longer imports a shared control (a vacuous scan),
 * and a scanner that flags nothing (checked on synthetic sources below).
 * 1b appends the seven bridge/* files to CONVERTED and, only where a native
 * control must stay, an entry with its reason to ALLOWLIST.
 */
import { describe, it, expect } from 'vitest';

import bridgePanelSource from '../../BridgePanel.tsx?raw';
import bridgeLauncherSource from '../../bridge/BridgeLauncher.tsx?raw';

/** A reviewed exception: a hand-rolled control that may stay, and why. */
interface AllowEntry { file: string; snippet: string; reason: string }
interface Violation { file: string; rule: string; context: string }

/** Starts empty: nothing in the converted files is exempt. */
const ALLOWLIST: readonly AllowEntry[] = [];

/** The converted files, keyed by path under src/components. */
const CONVERTED: Readonly<Record<string, string>> = {
  'BridgePanel.tsx': bridgePanelSource,
  'bridge/BridgeLauncher.tsx': bridgeLauncherSource,
};

const FORM_TAGS = ['button', 'input', 'select', 'textarea'];
const PASSIVE_TAGS = ['div', 'span', 'li', 'tr', 'td', 'section', 'article', 'header', 'p', 'img', 'svg', 'g'];
const TAG_OPENER = new RegExp(`<(${[...FORM_TAGS, ...PASSIVE_TAGS].join('|')})\\b`, 'g');
const ROLE_BUTTON = /role=["']button/g;
const SHARED_CONTROL_IMPORT = /from\s+['"]\.{1,2}\/ui\/(?:Button|IconButton|Disclosure)['"]/;

/** The `>` that closes the opening tag starting at `start`, skipping any `>` inside an attribute string, a `{...}` expression (an arrow's `=>`) or a comment. */
function closingBracket(source: string, start: number): number {
  let depth = 0;
  let quote = '';
  for (let i = start; i < source.length; i += 1) {
    const ch = source[i];
    if (quote) {
      if (ch === quote) quote = '';
    } else if (ch === '/' && source[i + 1] === '/') {
      const newline = source.indexOf('\n', i);
      if (newline === -1) break;
      i = newline;
    } else if (ch === '/' && source[i + 1] === '*') {
      const end = source.indexOf('*/', i + 2);
      if (end === -1) break;
      i = end + 1;
    } else if (ch === '"' || ch === "'" || ch === '`') {
      quote = ch;
    } else if (ch === '{') {
      depth += 1;
    } else if (ch === '}') {
      depth -= 1;
    } else if (ch === '>' && depth === 0) {
      return i;
    }
  }
  return source.length - 1;
}

function lineAt(source: string, index: number): string {
  const end = source.indexOf('\n', index);
  return source.slice(source.lastIndexOf('\n', index) + 1, end === -1 ? source.length : end).trim();
}

function scanSource(file: string, source: string): Violation[] {
  const found: Violation[] = [];
  for (const match of source.matchAll(TAG_OPENER)) {
    const tag = match[1];
    const start = match.index ?? 0;
    const context = source.slice(start, closingBracket(source, start) + 1);
    if (FORM_TAGS.includes(tag)) {
      found.push({ file, rule: `<${tag}>`, context });
    } else if (/\bonClick\s*=/.test(context)) {
      found.push({ file, rule: `onClick on <${tag}>`, context });
    }
  }
  for (const match of source.matchAll(ROLE_BUTTON)) {
    found.push({ file, rule: 'role="button"', context: lineAt(source, match.index ?? 0) });
  }
  return found;
}

/** An empty snippet matches nothing, so it can neither exempt a file wholesale nor pass as a live entry. */
function matches(entry: AllowEntry, violation: Violation): boolean {
  return entry.file === violation.file && entry.snippet.length > 0 && violation.context.includes(entry.snippet);
}

function judge(sources: Readonly<Record<string, string>>, allowlist: readonly AllowEntry[]) {
  const found = Object.entries(sources).flatMap(([file, source]) => scanSource(file, source));
  return {
    violations: found.filter(violation => !allowlist.some(entry => matches(entry, violation))),
    stale: allowlist.filter(entry => !found.some(violation => matches(entry, violation))),
  };
}

function importsSharedControl(source: string): boolean {
  return SHARED_CONTROL_IMPORT.test(source);
}

describe('AD-1202 1a: the converted areas use the shared controls', () => {
  it('BridgePanel.tsx and BridgeLauncher.tsx hold no hand-rolled control outside the allowlist', () => {
    expect(judge(CONVERTED, ALLOWLIST).violations).toEqual([]);
  });

  it('the allowlist holds no stale exclusion', () => {
    expect(judge(CONVERTED, ALLOWLIST).stale).toEqual([]);
  });

  it.each(Object.keys(CONVERTED))('%s still imports a shared control, so the scan is not of an abandoned file', file => {
    expect(importsSharedControl(CONVERTED[file])).toBe(true);
  });
});

describe('AD-1202 1a: the guard itself', () => {
  const rulesOf = (source: string): string[] => scanSource('x.tsx', source).map(violation => violation.rule);

  const FLAGGED: Array<[string, string, string]> = [
    ['a native button', '<button onClick={go}>Go</button>', '<button>'],
    ['a div with onClick', '<div onClick={go}>Go</div>', 'onClick on <div>'],
    ['an input', '<input value={v} onChange={f} />', '<input>'],
    ['a select', '<select value={v}><option>a</option></select>', '<select>'],
    ['a textarea', '<textarea value={v} />', '<textarea>'],
    ['role="button"', '<span role="button" tabIndex={0}>x</span>', 'role="button"'],
    ["role='button'", "<span role='button'>x</span>", 'role="button"'],
    [
      'an onClick after an arrow-function attribute, over several lines',
      '<div\n  ref={(el) => { r.current = el; }}\n  style={{ gap: 6 }}\n  onClick={go}\n>',
      'onClick on <div>',
    ],
  ];

  const CLEAN: Array<[string, string]> = [
    ['a shared Button', '<Button onClick={go}>Go</Button>'],
    ['a shared IconButton', '<IconButton label="Close" onClick={go}><Close /></IconButton>'],
    ['a shared Disclosure', '<Disclosure expanded={open} onToggle={flip} controls="b">Open</Disclosure>'],
    ['a handler on a child, not on the div around it', '<div style={{ gap: 6 }}><Button onClick={go}>Go</Button></div>'],
    ['a keyboard handler on a region', '<div onKeyDown={go} role="region" />'],
    ['a type argument that looks like a tag', "const [value, setValue] = useState<string>('');"],
  ];

  it.each(FLAGGED)('flags %s', (_label, source, rule) => {
    expect(rulesOf(source)).toEqual([rule]);
  });

  it.each(['div', 'span', 'li', 'tr', 'td', 'section', 'article', 'header', 'p', 'img', 'svg', 'g'])(
    'flags an onClick on <%s>',
    tag => {
      expect(rulesOf(`<${tag} onClick={go} />`)).toEqual([`onClick on <${tag}>`]);
    },
  );

  it.each(CLEAN)('does not flag %s', (_label, source) => {
    expect(rulesOf(source)).toEqual([]);
  });

  it('an allowlist entry exempts exactly the violation it names', () => {
    const sources = { 'x.tsx': '<input placeholder="Reason" />\n<input placeholder="Other" />' };
    const entry: AllowEntry = { file: 'x.tsx', snippet: 'placeholder="Reason"', reason: 'a native field must stay' };

    const verdict = judge(sources, [entry]);

    expect(verdict.violations.map(violation => violation.context)).toEqual(['<input placeholder="Other" />']);
    expect(verdict.stale).toEqual([]);
  });

  it('an allowlist entry that matches nothing is reported as stale', () => {
    const sources = { 'x.tsx': '<Button>Go</Button>' };
    const entries: AllowEntry[] = [
      { file: 'x.tsx', snippet: '<button onClick', reason: 'gone since the conversion' },
      { file: 'other.tsx', snippet: '<Button', reason: 'names a file that was not scanned' },
      { file: 'x.tsx', snippet: '', reason: 'an empty snippet must not match everything' },
    ];

    expect(judge(sources, entries).stale).toEqual(entries);
  });

  it('an empty snippet exempts nothing', () => {
    const sources = { 'x.tsx': '<button>Go</button>' };

    expect(judge(sources, [{ file: 'x.tsx', snippet: '', reason: 'would silence the file' }]).violations)
      .toHaveLength(1);
  });

  it('recognises each shared control import and nothing else', () => {
    expect(importsSharedControl("import { Button } from './ui/Button';")).toBe(true);
    expect(importsSharedControl("import { IconButton } from '../ui/IconButton';")).toBe(true);
    expect(importsSharedControl('import { Disclosure } from "./ui/Disclosure";')).toBe(true);
    expect(importsSharedControl("import { color } from './ui/tokens';")).toBe(false);
    expect(importsSharedControl("import { Button } from './elsewhere/Button';")).toBe(false);
    expect(importsSharedControl('export const x = 1;')).toBe(false);
  });
});
