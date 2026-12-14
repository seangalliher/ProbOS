/**
 * AD-1202 1a and 1b: the areas converted to the shared controls stay converted.
 *
 * Ways this guard could pass while protecting nothing are closed here: an
 * allowlist entry that no longer matches anything (a stale exclusion), an entry
 * that matches more than one token (it would admit a later second raw field),
 * a converted file that no longer imports a shared control (a vacuous scan), a
 * control-free file given an exemption, and a scanner that flags nothing
 * (checked on synthetic sources below). A native field that must stay gets an
 * entry with its reason in ALLOWLIST; its snippet sits on the token's own line.
 */
import { describe, it, expect, vi, afterEach } from 'vitest';
import { cleanup } from '@testing-library/react';

import bridgePanelSource from '../../BridgePanel.tsx?raw';
import bridgeLauncherSource from '../../bridge/BridgeLauncher.tsx?raw';
import bridgeSystemSource from '../../bridge/BridgeSystem.tsx?raw';
import bridgeCommunicationsSource from '../../bridge/BridgeCommunications.tsx?raw';
import bridgeFaultsSource from '../../bridge/BridgeFaults.tsx?raw';
import bridgeEnvironmentSource from '../../bridge/BridgeEnvironment.tsx?raw';
import bridgeCardsSource from '../../bridge/BridgeCards.tsx?raw';
import bridgeNotificationsSource from '../../bridge/BridgeNotifications.tsx?raw';
import bridgeKanbanSource from '../../bridge/BridgeKanban.tsx?raw';
import filterRailSource from '../../knowledge/FilterRail.tsx?raw';
import knowledgeSearchBoxSource from '../../knowledge/KnowledgeSearchBox.tsx?raw';
import settingsMainSource from '../../settings/SettingsMain.tsx?raw';
import settingsSidebarSource from '../../settings/SettingsSidebar.tsx?raw';
import settingsTopBarSource from '../../settings/SettingsTopBar.tsx?raw';
import confirmStripSource from '../ConfirmStrip.tsx?raw';
import settingsPanelSource from '../../settings/SettingsPanel.tsx?raw';
import crewPersonnelConsoleSource from '../../personnel/CrewPersonnelConsole.tsx?raw';
import serviceRecordSource from '../../personnel/ServiceRecord.tsx?raw';
import toolCertificationsSource from '../../personnel/ToolCertifications.tsx?raw';
import skillManagementSource from '../../personnel/SkillManagement.tsx?raw';
import skillLibrarySource from '../../personnel/SkillLibrary.tsx?raw';
import standingOrdersSource from '../../personnel/StandingOrders.tsx?raw';
import rolePickerSource from '../../personnel/RolePicker.tsx?raw';
import skillCoverageSource from '../../personnel/SkillCoverage.tsx?raw';
import capabilityPanelSource from '../../profile/CapabilityPanel.tsx?raw';
import profileHealthTabSource from '../../profile/ProfileHealthTab.tsx?raw';
import behavioralMetricsPanelSource from '../../BehavioralMetricsPanel.tsx?raw';
import shipsLockerPanelSource from '../../bridge/ShipsLockerPanel.tsx?raw';
import accessDraftStripSource from '../../crew/AccessDraftStrip.tsx?raw';

/** A reviewed exception: a hand-rolled control that may stay, and why. */
interface AllowEntry { file: string; snippet: string; reason: string }
interface Violation { file: string; rule: string; context: string }

/** One entry per named native field, each matching exactly one token. AD-1312 S3: F36 closed; no native field remains. */
const ALLOWLIST: readonly AllowEntry[] = [];

/** The seven Bridge files 1b converted, keyed by path under src/components. */
const BRIDGE_FILES: Readonly<Record<string, string>> = {
  'bridge/BridgeSystem.tsx': bridgeSystemSource,
  'bridge/BridgeCommunications.tsx': bridgeCommunicationsSource,
  'bridge/BridgeFaults.tsx': bridgeFaultsSource,
  'bridge/BridgeEnvironment.tsx': bridgeEnvironmentSource,
  'bridge/BridgeCards.tsx': bridgeCardsSource,
  'bridge/BridgeNotifications.tsx': bridgeNotificationsSource,
  'bridge/BridgeKanban.tsx': bridgeKanbanSource,
};

/** The two Knowledge fields AD-1312 S3 moved onto the shared Input, keyed by path under src/components. */
const KNOWLEDGE_FILES: Readonly<Record<string, string>> = {
  'knowledge/FilterRail.tsx': filterRailSource,
  'knowledge/KnowledgeSearchBox.tsx': knowledgeSearchBoxSource,
};

/** The four Settings files AD-1312 S3 moved onto the shared controls, keyed by path under src/components. */
const SETTINGS_FILES: Readonly<Record<string, string>> = {
  'settings/SettingsMain.tsx': settingsMainSource,
  'settings/SettingsSidebar.tsx': settingsSidebarSource,
  'settings/SettingsTopBar.tsx': settingsTopBarSource,
  'settings/SettingsPanel.tsx': settingsPanelSource,
};

/** AD-1312 S4 (S4-D2): the confirmation strip S3 built for Settings, promoted to the shared controls, keyed by path under src/components. */
const SHARED_FILES: Readonly<Record<string, string>> = {
  'ui/ConfirmStrip.tsx': confirmStripSource,
};

/** AD-1312 S4 (S4-D12, P1): the thirteen administration files moved onto the shared controls, keyed by path under src/components. */
const ADMIN_FILES: Readonly<Record<string, string>> = {
  'personnel/CrewPersonnelConsole.tsx': crewPersonnelConsoleSource,
  'personnel/ServiceRecord.tsx': serviceRecordSource,
  'personnel/ToolCertifications.tsx': toolCertificationsSource,
  'personnel/SkillManagement.tsx': skillManagementSource,
  'personnel/SkillLibrary.tsx': skillLibrarySource,
  'personnel/StandingOrders.tsx': standingOrdersSource,
  'personnel/RolePicker.tsx': rolePickerSource,
  'personnel/SkillCoverage.tsx': skillCoverageSource,
  'profile/CapabilityPanel.tsx': capabilityPanelSource,
  'profile/ProfileHealthTab.tsx': profileHealthTabSource,
  'BehavioralMetricsPanel.tsx': behavioralMetricsPanelSource,
  'bridge/ShipsLockerPanel.tsx': shipsLockerPanelSource,
  'crew/AccessDraftStrip.tsx': accessDraftStripSource,
};

/** The converted files, keyed by path under src/components. */
const CONVERTED: Readonly<Record<string, string>> = {
  'BridgePanel.tsx': bridgePanelSource,
  'bridge/BridgeLauncher.tsx': bridgeLauncherSource,
  ...BRIDGE_FILES,
  ...KNOWLEDGE_FILES,
  ...SETTINGS_FILES,
  ...SHARED_FILES,
  ...ADMIN_FILES,
};

/** Files with no control at all: no shared import is required, any raw control fails, and no allowlist entry may name one. SettingsPanel renders none of its own: its controls live in the top bar, the strip, the sidebar and the fields. AccessDraftStrip renders only the shared strip. */
const CONTROL_FREE: ReadonlySet<string> = new Set(['bridge/BridgeKanban.tsx', 'settings/SettingsPanel.tsx', 'crew/AccessDraftStrip.tsx']);

const FORM_TAGS = ['button', 'input', 'select', 'textarea'];
const PASSIVE_TAGS = ['div', 'span', 'li', 'tr', 'td', 'section', 'article', 'header', 'p', 'img', 'svg', 'g'];
const TAG_OPENER = new RegExp(`<(${[...FORM_TAGS, ...PASSIVE_TAGS].join('|')})\\b`, 'g');
const ROLE_BUTTON = /role=["']button/g;
const SHARED_CONTROL_IMPORT = /from\s+['"](?:\.{1,2}\/ui\/|\.\/)(?:Button|IconButton|Disclosure|Toggle|Field|Input|Select|Range|Textarea)['"]/;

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

function judge(
  sources: Readonly<Record<string, string>>,
  allowlist: readonly AllowEntry[],
  controlFree: ReadonlySet<string> = CONTROL_FREE,
) {
  const found = Object.entries(sources).flatMap(([file, source]) => scanSource(file, source));
  // A control-free file takes no exemption, so an entry that names one matches nothing and is stale.
  const tokensOf = (entry: AllowEntry): Violation[] =>
    found.filter(violation => !controlFree.has(violation.file) && matches(entry, violation));
  return {
    violations: found.filter(violation => !allowlist.some(entry => tokensOf(entry).includes(violation))),
    stale: allowlist.filter(entry => tokensOf(entry).length === 0),
    // An entry names one token: one that names two would also admit a later second raw field.
    ambiguous: allowlist.filter(entry => tokensOf(entry).length > 1),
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

  it.each(Object.keys(CONVERTED).filter(file => !CONTROL_FREE.has(file)))('%s still imports a shared control, so the scan is not of an abandoned file', file => {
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

describe('AD-1202 1b: the Bridge stations stay on the shared controls', () => {
  it('the seven Bridge files scan clean with exactly zero field entries', () => {
    // The scope is the guard's own premise: a file dropped from the scan would pass without being read.
    expect(Object.keys(BRIDGE_FILES).sort()).toEqual([
      'bridge/BridgeCards.tsx', 'bridge/BridgeCommunications.tsx', 'bridge/BridgeEnvironment.tsx',
      'bridge/BridgeFaults.tsx', 'bridge/BridgeKanban.tsx', 'bridge/BridgeNotifications.tsx', 'bridge/BridgeSystem.tsx',
    ]);
    expect(ALLOWLIST).toHaveLength(0);
    expect(ALLOWLIST.every(entry => entry.file in BRIDGE_FILES && !CONTROL_FREE.has(entry.file))).toBe(true);
    // No entry remains, so nothing is stale or ambiguous and any raw control in a scanned file is a violation.
    expect(judge(CONVERTED, ALLOWLIST)).toEqual({ violations: [], stale: [], ambiguous: [] });
  });

  it('self-test: a raw control in a controlFree file fails', () => {
    const sources = { 'k.tsx': '<div>\n  <input {...field} />\n</div>' };
    const entry: AllowEntry = { file: 'k.tsx', snippet: '{...field}', reason: 'an entry for a native field' };

    // Premise: outside the kind the same entry exempts the control, so only the kind can fail it below.
    expect(judge(sources, [entry], new Set()).violations).toEqual([]);

    const verdict = judge(sources, [entry], new Set(['k.tsx']));
    expect(verdict.violations.map(violation => violation.rule)).toEqual(['<input>']);
    expect(verdict.stale).toEqual([entry]);
  });

  it('self-test: an allowlist entry that matches two tokens fails', () => {
    const sources = { 'x.tsx': '<input {...a} />\n<input {...a} placeholder="Later" />' };
    const entry: AllowEntry = { file: 'x.tsx', snippet: '{...a}', reason: 'one field' };

    const verdict = judge(sources, [entry]);

    expect(verdict.ambiguous).toEqual([entry]);
    // Each token is exempt and the entry is live: only the one-token rule tells the second from the first.
    expect(verdict.violations).toEqual([]);
    expect(verdict.stale).toEqual([]);
  });
});

describe('AD-1312 S3: the form fields stay on the shared primitives', () => {
  it('the Knowledge fields are scanned, and the shared import pattern names Input, Select and Range', () => {
    // The scope is the guard's own premise: a file dropped from the scan would pass without being read.
    expect(Object.keys(KNOWLEDGE_FILES).sort()).toEqual(['knowledge/FilterRail.tsx', 'knowledge/KnowledgeSearchBox.tsx']);
    expect(Object.keys(KNOWLEDGE_FILES).every(file => file in CONVERTED && !CONTROL_FREE.has(file))).toBe(true);
    // Premise: the scan sees a raw input in these very sources, so a clean verdict below is not a scan that flags nothing.
    for (const [file, source] of Object.entries(KNOWLEDGE_FILES)) {
      expect(scanSource(file, `${source}\n<input />`).map(violation => violation.rule), file).toContain('<input>');
    }
    expect(judge(KNOWLEDGE_FILES, ALLOWLIST)).toEqual({ violations: [], stale: [], ambiguous: [] });
    expect(importsSharedControl("import { Input } from '../ui/Input';")).toBe(true);
    expect(importsSharedControl("import { Select } from './ui/Select';")).toBe(true);
    expect(importsSharedControl("import { Range } from '../ui/Range';")).toBe(true);
  });

  it('the Settings files are scanned and clean, and SettingsPanel is control-free', () => {
    // The scope is the guard's own premise: a file dropped from the scan would pass without being read.
    // AD-1312 S4 (S4-D2): the strip moved to ui/ConfirmStrip.tsx (SHARED_FILES), so it is no longer a Settings file and its scan is pinned below.
    expect(Object.keys(SETTINGS_FILES).sort()).toEqual([
      'settings/SettingsMain.tsx', 'settings/SettingsPanel.tsx', 'settings/SettingsSidebar.tsx', 'settings/SettingsTopBar.tsx',
    ]);
    expect(Object.keys(SETTINGS_FILES).every(file => file in CONVERTED)).toBe(true);
    expect(Object.keys(SHARED_FILES)).toEqual(['ui/ConfirmStrip.tsx']);
    expect(Object.keys(SHARED_FILES).every(file => file in CONVERTED)).toBe(true);
    expect(CONTROL_FREE.has('settings/SettingsPanel.tsx')).toBe(true);
    // Premise: the scan sees a raw input in a copy of the SettingsMain source, so a clean verdict below is not a scan that flags nothing.
    expect(scanSource('settings/SettingsMain.tsx', `${settingsMainSource}\n<input />`).map(violation => violation.rule)).toContain('<input>');
    expect(judge(CONVERTED, ALLOWLIST)).toEqual({ violations: [], stale: [], ambiguous: [] });
  });
});

describe('AD-1312 S4: the administration files stay on the shared controls', () => {
  afterEach(() => {
    cleanup();
    vi.unstubAllGlobals();
    localStorage.clear();
  });

  it('6.11-2 the 13 administration files are scanned and clean, and AccessDraftStrip is control-free', () => {
    // The scope is the guard's own premise: a file dropped from the scan would pass without being read.
    expect(Object.keys(ADMIN_FILES).sort()).toEqual([
      'BehavioralMetricsPanel.tsx', 'bridge/ShipsLockerPanel.tsx', 'crew/AccessDraftStrip.tsx',
      'personnel/CrewPersonnelConsole.tsx', 'personnel/RolePicker.tsx', 'personnel/ServiceRecord.tsx',
      'personnel/SkillCoverage.tsx', 'personnel/SkillLibrary.tsx', 'personnel/SkillManagement.tsx',
      'personnel/StandingOrders.tsx', 'personnel/ToolCertifications.tsx',
      'profile/CapabilityPanel.tsx', 'profile/ProfileHealthTab.tsx',
    ]);
    expect(Object.keys(ADMIN_FILES).every(file => file in CONVERTED)).toBe(true);
    expect(CONTROL_FREE.has('crew/AccessDraftStrip.tsx')).toBe(true);
    // Premise: the scan sees a raw input in a copy of the ToolCertifications source, so a clean verdict below is not a scan that flags nothing.
    expect(scanSource('personnel/ToolCertifications.tsx', `${toolCertificationsSource}\n<input />`).map(violation => violation.rule)).toContain('<input>');
    expect(judge(CONVERTED, ALLOWLIST)).toEqual({ violations: [], stale: [], ambiguous: [] });
  });
});
