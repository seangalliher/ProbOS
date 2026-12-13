/**
 * AD-1312 S3 (S3-D2 to S3-D5, S3-D19), section 6.4: Settings' fields and section list sit on the shared
 * controls. The cases render `SettingsMain` and `SettingsSidebar` over a seeded real store, as
 * `SettingsLabels.ad1202.test.tsx` seeds it (no network). They read attributes and style values and never
 * pixels: jsdom does no layout, so rects and overflow belong to the browser spec (section 7). A focus or
 * style case asserts its own premise before it asserts the result.
 */
import { describe, it, expect, beforeEach, afterEach, vi } from 'vitest';
import { render, screen, cleanup, within, fireEvent } from '@testing-library/react';
import userEvent from '@testing-library/user-event';

import SettingsMain from '../SettingsMain';
import SettingsSidebar from '../SettingsSidebar';
import PerceptionLivePanel from '../sections/PerceptionLivePanel';
import type { SettingsLayout } from '../settingsLayout';
import { useSettingsStore } from '../../../store/useSettingsStore';
import type { ConfigSnapshot, FieldDescriptorDTO, SectionDescriptorDTO } from '../../../store/useSettingsStore';
import { useCameraMultiplexerStore } from '../../../store/useCameraMultiplexerStore';
import { useSourceBindingsStore } from '../../../store/useSourceBindingsStore';
import { useCameraStore } from '../../../store/useCameraStore';
import { usePerceptionModeStore } from '../../../store/usePerceptionModeStore';
import { useScreenStore } from '../../../store/useScreenStore';

function field(
  fieldId: string,
  label: string,
  kind: FieldDescriptorDTO['kind'],
  extra: Partial<FieldDescriptorDTO> = {},
): FieldDescriptorDTO {
  return { field_id: fieldId, label, kind, enum_values: [], description: '', hot_reload: false, ...extra };
}

function section(sectionId: string, label: string, domain: string, fields: FieldDescriptorDTO[] = []): SectionDescriptorDTO {
  return { section_id: sectionId, label, glyph: '◇', domain, description: `${label} section.`, fields };
}

// A running vessel's Perception section has a field of kind "str" (S3-D11); the DTO's union does not list it.
const OTHER_KIND = 'str' as unknown as FieldDescriptorDTO['kind'];

const SNAPSHOT: ConfigSnapshot = {
  config: {
    system: { name: 'ProbOS', version: '0.1.0', log_level: 'INFO', strategy: 'auto' },
    memory: { max_episodes: 100000, relevance_threshold: 0.7, consolidation: true },
    perception: { enabled: false, camera: { enabled: false } },
    cloud_pickers: { google_drive: { client_secret: null } },
  },
  secret_present: { 'cloud_pickers.google_drive.client_secret': true },
  sections: [
    section('system', 'System', 'Core', [
      field('system.name', 'Process name', 'text'),
      field('system.version', 'Version', 'readonly'),
      field('system.log_level', 'Log level', 'enum', { enum_values: ['INFO', 'DEBUG'] }),
      field('system.strategy', 'Strategy', OTHER_KIND),
    ]),
    section('memory', 'Memory', 'Core', [
      field('memory.max_episodes', 'Max episodes', 'int'),
      field('memory.relevance_threshold', 'Relevance threshold', 'float'),
      field('memory.consolidation', 'Consolidation', 'bool'),
    ]),
    section('perception', 'Perception', 'Perception & Voice', [
      field('perception.enabled', 'Perception enabled', 'bool'),
      field('perception.camera.enabled', 'Camera enabled', 'bool'),
    ]),
    section('proactive', 'Proactive', 'Core'),
    section('cloud_pickers', 'Cloud Pickers', 'Connectivity', [
      field('cloud_pickers.google_drive.client_secret', 'Google Drive client secret', 'secret_present_only'),
    ]),
  ],
  domain_counts: { Core: 3, 'Perception & Voice': 1, Connectivity: 1 },
  domain_order: ['Core', 'Perception & Voice', 'Connectivity'],
  section_count: 5,
  config_path: '/tmp/system.yaml',
  uptime_seconds: 12.3,
  csrf_token: 'fake-token-abc',
};

// The fixture of PerceptionLivePanel.cameraBindings.test.tsx: the panel reads the snapshot's config only.
const CAMERA_SNAPSHOT: ConfigSnapshot = {
  config: { perception: { enabled: true }, cognitive: { llm_base_url_vision: 'x', llm_model_vision: 'y' } },
  secret_present: {},
  sections: [],
  domain_counts: {},
  domain_order: [],
  section_count: 0,
  config_path: '/tmp/system.yaml',
  uptime_seconds: 1,
  csrf_token: 'tk',
};

// Two sections whose domains are names an Object.prototype carries (S3-D19). `domain_counts` stays empty:
// an object literal key `__proto__` would set a prototype instead of a property.
function prototypeNamedSnapshot(withDomainOrder: boolean): ConfigSnapshot {
  const snapshot: Record<string, unknown> = {
    config: {},
    secret_present: {},
    sections: [
      section('ctor_section', 'Ctor section', 'constructor'),
      section('proto_section', 'Proto section', '__proto__'),
    ],
    domain_counts: {},
    section_count: 2,
    config_path: '/tmp/system.yaml',
    uptime_seconds: 1,
    csrf_token: 'tk',
  };
  if (withDomainOrder) snapshot.domain_order = ['constructor', '__proto__'];
  return snapshot as unknown as ConfigSnapshot;
}

function seed(sectionId: string, snapshot: ConfigSnapshot): void {
  useSettingsStore.setState({ open: true, loaded: true, snapshot, selectedSectionId: sectionId, search: '' });
}

// Each mount replaces the previous render, so a case can look at several sections or layouts in turn.
function mountMain(sectionId: string, layout: SettingsLayout = 'wide', snapshot: ConfigSnapshot = SNAPSHOT): void {
  cleanup();
  seed(sectionId, snapshot);
  render(<SettingsMain layout={layout} />);
}

function mountSidebar(layout: SettingsLayout = 'wide', snapshot: ConfigSnapshot = SNAPSHOT): void {
  cleanup();
  seed('system', snapshot);
  render(<SettingsSidebar layout={layout} viewportHeight={844} />);
}

function resetStores(): void {
  useSettingsStore.setState(useSettingsStore.getInitialState(), true);
  useCameraMultiplexerStore.setState(useCameraMultiplexerStore.getInitialState(), true);
  useSourceBindingsStore.setState(useSourceBindingsStore.getInitialState(), true);
  useCameraStore.setState(useCameraStore.getInitialState(), true);
  usePerceptionModeStore.setState(usePerceptionModeStore.getInitialState(), true);
  useScreenStore.setState(useScreenStore.getInitialState(), true);
}

const draftOf = (fieldId: string): unknown => useSettingsStore.getState().draft[fieldId];

beforeEach(resetStores);

afterEach(() => {
  cleanup();
  resetStores();
  vi.unstubAllGlobals();
  Reflect.deleteProperty(navigator, 'mediaDevices');
});

describe('Settings fields and section list on the shared controls (AD-1312 S3, section 6.4)', () => {
  it('text and number fields are Inputs and parse as before', async () => {
    const user = userEvent.setup();
    const expectSharedInput = (el: HTMLElement, type: string, name: string): void => {
      expect(el.tagName).toBe('INPUT');
      expect(el).toHaveAttribute('type', type);
      expect(el).toHaveAttribute('data-hxi-focus');
      expect(el.style.minHeight).toBe('24px');
      expect(el).toHaveAccessibleName(name);
    };

    mountMain('system');
    expectSharedInput(screen.getByTestId('field-text-system.name'), 'text', 'Process name');
    // Any other kind falls into the last branch and renders as text.
    expectSharedInput(screen.getByTestId('field-text-system.strategy'), 'text', 'Strategy');

    mountMain('memory');
    const int = screen.getByTestId('field-number-memory.max_episodes');
    const float = screen.getByTestId('field-number-memory.relevance_threshold');
    expectSharedInput(int, 'number', 'Max episodes');
    expectSharedInput(float, 'number', 'Relevance threshold');

    await user.clear(int);
    expect(draftOf('memory.max_episodes')).toBe('');
    await user.type(int, '42');
    expect(draftOf('memory.max_episodes')).toBe(42);

    fireEvent.change(float, { target: { value: '0.5' } });
    expect(draftOf('memory.relevance_threshold')).toBe(0.5);

    // Premise: jsdom reports "" for text that is no number, so "abc" reaches the handler as an empty value.
    const probe = document.createElement('input');
    probe.type = 'number';
    probe.value = 'abc';
    expect(probe.value).toBe('');
    fireEvent.change(float, { target: { value: 'abc' } });
    expect(draftOf('memory.relevance_threshold')).toBe('');
  });

  it('a bool field is a switch', async () => {
    const user = userEvent.setup();
    mountMain('memory');

    const toggle = screen.getByRole('switch', { name: 'Consolidation' });
    expect(toggle).toBe(screen.getByTestId('field-bool-memory.consolidation'));
    expect(toggle).toHaveAttribute('aria-checked', 'true');
    expect(toggle).toHaveTextContent('ON');

    toggle.focus();
    expect(toggle).toHaveFocus();
    await user.keyboard(' ');
    expect(draftOf('memory.consolidation')).toBe(false);
    expect(toggle).toHaveAttribute('aria-checked', 'false');
    expect(toggle).toHaveTextContent('OFF');
    expect(toggle).toHaveFocus();

    // Perception gating (SettingsMain's BF-298 rule): the child is inert while the master is off, the master is not.
    mountMain('perception');
    expect(screen.getByTestId('field-bool-perception.enabled')).not.toBeDisabled();
    const child = screen.getByRole('switch', { name: 'Camera enabled' });
    expect(child).toBe(screen.getByTestId('field-bool-perception.camera.enabled'));
    expect(child).toBeDisabled();
    expect(child).toHaveAttribute('aria-disabled', 'true');
    expect(child).toHaveAttribute('title', 'Enable the Perception subsystem first.');
  });

  it('an enum field is a wrapping group of Buttons', async () => {
    const user = userEvent.setup();
    mountMain('system');

    const group = screen.getByTestId('field-enum-system.log_level');
    expect(group).toBe(screen.getByRole('group', { name: 'Log level' }));
    expect(group.style.flexWrap).toBe('wrap');

    const options = within(group).getAllByRole('button');
    expect(options.map(option => option.textContent)).toEqual(['INFO', 'DEBUG']);
    for (const option of options) {
      expect(option.tagName).toBe('BUTTON');
      expect(option.style.minHeight).toBe('24px');
    }
    const [info, debug] = options;
    expect(info).toHaveAttribute('aria-pressed', 'true');
    expect(debug).toHaveAttribute('aria-pressed', 'false');

    debug.focus();
    expect(debug).toHaveFocus();
    await user.keyboard('{Enter}');
    expect(debug).toHaveAttribute('aria-pressed', 'true');
    expect(info).toHaveAttribute('aria-pressed', 'false');
    expect(debug).toHaveFocus();
  });

  it('readonly and secret rows are unchanged', () => {
    const CONTROLS = 'input, select, textarea, button';

    mountMain('system');
    // Premise: the section has controls, so the query below can find one.
    expect(screen.getByTestId('field-text-system.name').matches(CONTROLS)).toBe(true);
    const readonly = screen.getByTestId('field-readonly-system.version');
    expect(readonly.textContent).toBe('0.1.0');
    expect(readonly.querySelector(CONTROLS)).toBeNull();

    mountMain('cloud_pickers');
    const secret = screen.getByTestId('field-secret-cloud_pickers.google_drive.client_secret');
    expect(secret.textContent).toBe('CONFIGUREDedit via system.yaml');
    expect(secret.querySelector(CONTROLS)).toBeNull();

    mountMain('cloud_pickers', 'wide', { ...SNAPSHOT, secret_present: {} });
    const absent = screen.getByTestId('field-secret-cloud_pickers.google_drive.client_secret');
    expect(absent.textContent).toBe('NOT CONFIGUREDedit via system.yaml');
    expect(absent.querySelector(CONTROLS)).toBeNull();
  });

  it('layouts', () => {
    const controlStyle = (testId: string): CSSStyleDeclaration => screen.getByTestId(testId).style;
    const rowOf = (testId: string): HTMLElement => screen.getByTestId(testId).parentElement!.parentElement!;
    const labelCellOf = (testId: string): HTMLElement => rowOf(testId).firstElementChild as HTMLElement;

    mountMain('system', 'wide');
    expect(rowOf('field-text-system.name').style.flexDirection).toBe('row');
    expect(labelCellOf('field-text-system.name').style.width).toBe('240px');
    expect(controlStyle('field-text-system.name').width).toBe('320px');
    mountMain('memory', 'wide');
    expect(controlStyle('field-number-memory.max_episodes').width).toBe('180px');

    for (const layout of ['single', 'stacked'] as const) {
      mountMain('system', layout);
      expect(rowOf('field-text-system.name').style.flexDirection).toBe('column');
      expect(controlStyle('field-text-system.name').width).toBe('100%');
      expect(controlStyle('field-text-system.name').maxWidth).toBe('320px');
      mountMain('memory', layout);
      expect(controlStyle('field-number-memory.max_episodes').width).toBe('100%');
      expect(controlStyle('field-number-memory.max_episodes').maxWidth).toBe('180px');
    }

    const panes: [SettingsLayout, { width: string; maxHeight: string; padding: string }][] = [
      ['stacked', { width: '', maxHeight: '322px', padding: '16px' }],
      ['single', { width: '280px', maxHeight: '', padding: '20px 24px' }],
      ['wide', { width: '280px', maxHeight: '', padding: '20px 24px' }],
    ];
    for (const [layout, expected] of panes) {
      mountSidebar(layout);
      const sidebar = screen.getByTestId('settings-sidebar').style;
      expect(sidebar.width).toBe(expected.width);
      expect(sidebar.maxHeight).toBe(expected.maxHeight);
      expect(sidebar.overflowY).toBe('auto');
      mountMain('system', layout);
      const main = screen.getByTestId('settings-main').style;
      expect(main.padding).toBe(expected.padding);
      expect(main.overflowY).toBe('auto');
    }
  });

  it('the section rows are Buttons and the search is an Input', async () => {
    const user = userEvent.setup();
    mountSidebar();

    const labels: [string, string][] = [['system', 'System'], ['memory', 'Memory'], ['cloud_pickers', 'Cloud Pickers']];
    for (const [id, label] of labels) {
      const row = screen.getByTestId(`settings-section-${id}`);
      expect(row.tagName).toBe('BUTTON');
      expect(row).toBe(screen.getByRole('button', { name: label }));
      expect(row.getAttribute('aria-current')).toBe(id === 'system' ? 'true' : null);
    }

    const memory = screen.getByTestId('settings-section-memory');
    memory.focus();
    expect(memory).toHaveFocus();
    await user.keyboard('{Enter}');
    expect(useSettingsStore.getState().selectedSectionId).toBe('memory');
    expect(memory).toHaveAttribute('aria-current', 'true');
    expect(screen.getByTestId('settings-section-system')).not.toHaveAttribute('aria-current');
    expect(memory).toHaveFocus();

    const search = screen.getByRole('textbox', { name: 'Search settings' });
    expect(search).toBe(screen.getByTestId('settings-search'));
    expect(search.tagName).toBe('INPUT');
    expect(search).toHaveAttribute('data-hxi-focus');
    expect(search).toHaveAttribute('placeholder', '⌕ Search settings…');
    // The inline outline would hide the focus ring (Button.tsx's note); the rest of the style is applied.
    expect(search.style.fontSize).toBe('11px');
    expect(search.style.outline).toBe('');
    await user.type(search, 'memory');
    expect(screen.queryByTestId('settings-section-system')).toBeNull();
    expect(screen.getByTestId('settings-section-memory')).toBeInTheDocument();

    // S3-D19. Premise: a plain object inherits both names, so a `{}` grouping would hold a non-array for them.
    const plain: Record<string, unknown> = {};
    expect(plain['constructor']).toBeTruthy();
    expect(plain['__proto__']).toBeTruthy();
    for (const withDomainOrder of [false, true]) {
      cleanup();
      seed('ctor_section', prototypeNamedSnapshot(withDomainOrder));
      expect(() => render(<SettingsSidebar layout="wide" viewportHeight={844} />)).not.toThrow();
      const under = (heading: string, sectionId: string): void => {
        const group = screen.getByText(heading).parentElement!;
        expect(within(group).getAllByTestId(/^settings-section-/).map(row => row.getAttribute('data-testid')))
          .toEqual([`settings-section-${sectionId}`]);
      };
      under('CONSTRUCTOR', 'ctor_section');
      under('__PROTO__', 'proto_section');
    }
  });

  it("Perception's camera select is a Select", async () => {
    vi.stubGlobal('fetch', vi.fn(async () => new Response(JSON.stringify({ bindings: { e1: '' } }), {
      status: 200,
      headers: { 'Content-Type': 'application/json' },
    })));
    const user = userEvent.setup();
    const devices = [{ deviceId: 'devA', kind: 'videoinput', label: 'Cam' }] as MediaDeviceInfo[];
    Object.defineProperty(navigator, 'mediaDevices', {
      configurable: true,
      value: { enumerateDevices: vi.fn().mockResolvedValue(devices) },
    });
    useSettingsStore.setState({ snapshot: CAMERA_SNAPSHOT });
    useCameraMultiplexerStore.setState({ bindings: { e1: '' }, devices, loaded: true });

    render(<PerceptionLivePanel />);
    await user.click(screen.getByTestId('perception-camera-bindings-toggle'));
    const select = await screen.findByTestId('perception-camera-binding-select-e1');

    expect(select.tagName).toBe('SELECT');
    expect(select).toHaveAttribute('data-hxi-focus');
    expect(select.style.minHeight).toBe('24px');
    expect(select).toHaveAccessibleName('Camera for e1');
  });

  it('the custom sections sit inside one wrapper and the fields outside it', async () => {
    vi.stubGlobal('fetch', vi.fn(async () => new Response(JSON.stringify({
      next_inbox_scan: '2026-05-20T14:00:00Z',
      next_calendar_scan: '2026-05-20T14:15:00Z',
      work_hours_active: false,
      quiet_hours_active: false,
      last_scan_count: { inbox: 2 },
    }), { status: 200, headers: { 'Content-Type': 'application/json' } })));

    mountMain('proactive');
    const proactive = screen.getByTestId('settings-custom-section');
    expect(await within(proactive).findByText('PROACTIVE STATUS')).toBeInTheDocument();

    // A section with fields and a live panel: the panel is inside the wrapper and no field row is.
    mountMain('perception');
    const perception = screen.getByTestId('settings-custom-section');
    expect(perception.childElementCount).toBeGreaterThan(0);
    expect(screen.getAllByTestId(/^field-/).length).toBeGreaterThan(0);
    expect(perception.querySelectorAll('[data-testid^="field-"]')).toHaveLength(0);

    // A section with fields and no custom panel: one wrapper, empty, with the field rows beside it.
    mountMain('system');
    const wrappers = screen.getAllByTestId('settings-custom-section');
    expect(wrappers).toHaveLength(1);
    const rows = screen.getAllByTestId(/^field-/);
    expect(rows.length).toBeGreaterThan(0);
    for (const row of rows) expect(wrappers[0].contains(row)).toBe(false);
    expect(wrappers[0].querySelectorAll('[data-testid^="field-"]')).toHaveLength(0);
  });

  it('gated text, number and enum fields are disabled, say why and look dimmed', () => {
    const gated: ConfigSnapshot = {
      ...SNAPSHOT,
      sections: SNAPSHOT.sections.map(s => (s.section_id !== 'perception' ? s : section('perception', 'Perception', 'Perception & Voice', [
        field('perception.enabled', 'Perception enabled', 'bool'),
        field('perception.label', 'Perception label', 'text'),
        field('perception.fps', 'Frames per second', 'int'),
        field('perception.mode', 'Perception mode', 'enum', { enum_values: ['AUTO', 'MANUAL'] }),
      ]))),
    };
    mountMain('perception', 'wide', gated);

    // Premise: the master switch is off and live, so the gating rule is what disables the three fields below.
    const master = screen.getByTestId('field-bool-perception.enabled');
    expect(master).toHaveAttribute('aria-checked', 'false');
    expect(master).not.toBeDisabled();

    const text = screen.getByTestId('field-text-perception.label');
    const int = screen.getByTestId('field-number-perception.fps');
    const options = within(screen.getByTestId('field-enum-perception.mode')).getAllByRole('button');
    expect(options).toHaveLength(2);
    for (const control of [text, int, ...options]) {
      expect(control).toBeDisabled();
      expect(control).toHaveAttribute('aria-disabled', 'true');
      expect(control).toHaveAttribute('title', 'Enable the Perception subsystem first.');
    }
    for (const control of [text, int, ...options]) {
      expect(control.style.opacity).toBe('0.4');
      expect(control.style.cursor).toBe('not-allowed');
    }
  });

  it('the Connectors section sits inside the one custom-section wrapper', async () => {
    const answer = vi.fn(async () => new Response('{}', { status: 404 }));
    vi.stubGlobal('fetch', answer);

    mountMain('connectors', 'wide', {
      ...SNAPSHOT,
      sections: [...SNAPSHOT.sections, section('connectors', 'Connectors', 'Connectivity')],
    });

    const wrapper = screen.getByTestId('settings-custom-section');
    const connectors = screen.getByTestId('connectors-section');
    // Premise: the section and the wrapper are both rendered, so only where the section sits is in question.
    expect(connectors).toBeInTheDocument();
    expect(wrapper).toBeInTheDocument();
    expect(wrapper).toContainElement(connectors);

    // The section's three reads (settings, folders, calendars) are all asked and refused, so nothing lands after the case.
    await vi.waitFor(() => expect(answer).toHaveBeenCalledTimes(3));
  });
});
