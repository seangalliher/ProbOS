/**
 * AD-1202 1a (section 6): Settings is relabelled, not resized. Every field's label
 * is a `div` next to its control, which a screen reader announces as unlabelled;
 * `useField` ties the two with `aria-labelledby`/`aria-describedby`, and the
 * search box and the camera select get their own names. The checks read the
 * accessibility tree through Testing Library wherever it can answer (a control's
 * name, its description, a group's name) and read attributes only for what it
 * cannot (`aria-pressed`, `aria-invalid`, an attribute's absence).
 *
 * Real `useSettingsStore`, seeded in place of GET /api/config (BF-287): no
 * network is involved. The snapshot has the shape `SettingsPanel.test.tsx` uses,
 * with one field of each kind `FieldRow` renders.
 */
import { describe, it, expect, afterEach } from 'vitest';
import { render, screen, fireEvent, within, cleanup } from '@testing-library/react';

import SettingsPanel from '../SettingsPanel';
import { useSettingsStore } from '../../../store/useSettingsStore';
import type { ConfigSnapshot, FieldDescriptorDTO } from '../../../store/useSettingsStore';

function field(
  fieldId: string,
  label: string,
  kind: FieldDescriptorDTO['kind'],
  extra: Partial<FieldDescriptorDTO> = {},
): FieldDescriptorDTO {
  return { field_id: fieldId, label, kind, enum_values: [], description: '', hot_reload: false, ...extra };
}

const SNAPSHOT: ConfigSnapshot = {
  config: {
    system: { name: 'ProbOS', version: '0.1.0', log_level: 'INFO' },
    memory: { max_episodes: 100000, relevance_threshold: 0.7, consolidation: true },
    cloud_pickers: { google_drive: { client_secret: null } },
  },
  secret_present: { 'cloud_pickers.google_drive.client_secret': true },
  sections: [
    {
      section_id: 'system',
      label: 'System',
      glyph: '◇',
      domain: 'Core',
      description: 'Process identity and global log level.',
      fields: [
        field('system.name', 'Process name', 'text'),
        field('system.version', 'Version', 'readonly'),
        field('system.log_level', 'Log level', 'enum', {
          enum_values: ['INFO', 'DEBUG'],
          description: 'Verbosity of the process log',
        }),
      ],
    },
    {
      section_id: 'memory',
      label: 'Memory',
      glyph: '◈',
      domain: 'Core',
      description: 'Episodic memory.',
      fields: [
        field('memory.max_episodes', 'Max episodes', 'int', { description: 'Episodes kept in long-term memory.' }),
        field('memory.relevance_threshold', 'Relevance threshold', 'float', {
          description: 'Smallest similarity that counts as a recall',
        }),
        field('memory.consolidation', 'Consolidation', 'bool', { description: 'Merge old episodes while idle' }),
      ],
    },
    {
      section_id: 'cloud_pickers',
      label: 'Cloud Pickers',
      glyph: '↑',
      domain: 'Connectivity',
      description: 'OAuth pickers.',
      fields: [
        field('cloud_pickers.google_drive.client_secret', 'Google Drive client secret', 'secret_present_only'),
      ],
    },
  ],
  domain_counts: { Core: 2, Connectivity: 1 },
  domain_order: ['Core', 'Connectivity'],
  section_count: 3,
  config_path: '/tmp/system.yaml',
  uptime_seconds: 12.3,
  csrf_token: 'fake-token-abc',
};

function reset() {
  useSettingsStore.setState({
    open: false,
    loading: false,
    loaded: false,
    snapshot: null,
    draft: {},
    draftCount: 0,
    selectedSectionId: 'system',
    search: '',
    yamlOpen: false,
    yamlText: '',
    yamlLoading: false,
    applyStatus: 'idle',
    applyErrors: [],
    applyMessage: '',
    openedAt: 0,
  });
}

function mountPanel() {
  useSettingsStore.setState({
    open: true,
    loaded: true,
    snapshot: SNAPSHOT,
    applyErrors: [{ loc: ['memory', 'max_episodes'], msg: 'Must be at least 1', type: 'value_error' }],
  });
  render(<SettingsPanel />);
}

function showSection(sectionId: string) {
  fireEvent.click(screen.getByTestId(`settings-section-${sectionId}`));
}

afterEach(() => {
  cleanup();
  reset();
});

describe('Settings names (AD-1202 1a, section 6)', () => {
  it('number and text fields are named by their labels', () => {
    mountPanel();

    expect(screen.getByRole('textbox', { name: 'Process name' })).toBe(screen.getByTestId('field-text-system.name'));

    showSection('memory');
    expect(screen.getByRole('spinbutton', { name: 'Max episodes' }))
      .toBe(screen.getByTestId('field-number-memory.max_episodes'));
    expect(screen.getByRole('spinbutton', { name: 'Relevance threshold' }))
      .toBe(screen.getByTestId('field-number-memory.relevance_threshold'));
  });

  it('descriptions and errors are linked; aria-invalid only with an error', () => {
    mountPanel();

    // Neither a description nor an error: nothing to describe it, nothing invalid.
    const plain = screen.getByRole('textbox', { name: 'Process name' });
    expect(plain).not.toHaveAttribute('aria-describedby');
    expect(plain).not.toHaveAttribute('aria-invalid');

    showSection('memory');
    const invalid = screen.getByRole('spinbutton', { name: 'Max episodes' });
    expect(invalid).toHaveAccessibleDescription('Episodes kept in long-term memory. Must be at least 1');
    expect(invalid).toHaveAttribute('aria-invalid', 'true');
    // The error is the second id, after the field's own description.
    const ids = (invalid.getAttribute('aria-describedby') ?? '').split(' ');
    expect(ids).toHaveLength(2);
    expect(document.getElementById(ids[1])).toBe(screen.getByTestId('field-error-memory.max_episodes'));

    const described = screen.getByRole('spinbutton', { name: 'Relevance threshold' });
    expect(described).toHaveAccessibleDescription('Smallest similarity that counts as a recall');
    expect(described).not.toHaveAttribute('aria-invalid');
  });

  it('bool control is named by its label and reports aria-checked', () => {
    // AD-1312 S3-D2 (P4): an on/off setting is an APG switch, so it is found by the role "switch" and reports aria-checked.
    mountPanel();
    showSection('memory');

    const toggle = screen.getByRole('switch', { name: 'Consolidation' });
    expect(toggle).toBe(screen.getByTestId('field-bool-memory.consolidation'));
    expect(toggle).toHaveAccessibleDescription('Merge old episodes while idle');
    expect(toggle).toHaveTextContent('ON');
    expect(toggle).toHaveAttribute('aria-checked', 'true');

    // The visible ON/OFF flips; the name stays the label.
    fireEvent.click(toggle);
    expect(toggle).toHaveTextContent('OFF');
    expect(toggle).toHaveAttribute('aria-checked', 'false');
    expect(toggle).toHaveAccessibleName('Consolidation');
  });

  it('enum options sit in a group named by the label; the selected option is pressed', () => {
    mountPanel();

    const group = screen.getByRole('group', { name: 'Log level' });
    expect(group).toBe(screen.getByTestId('field-enum-system.log_level'));
    expect(group).toHaveAccessibleDescription('Verbosity of the process log');

    const info = within(group).getByRole('button', { name: 'INFO' });
    const debug = within(group).getByRole('button', { name: 'DEBUG' });
    expect(info).toHaveAttribute('aria-pressed', 'true');
    expect(debug).toHaveAttribute('aria-pressed', 'false');

    fireEvent.click(debug);
    expect(info).toHaveAttribute('aria-pressed', 'false');
    expect(debug).toHaveAttribute('aria-pressed', 'true');
  });

  it('readonly and secret rows are unchanged text', () => {
    // Plain text, not controls: no role, no ARIA, nothing focusable inside.
    const expectPlainText = (row: HTMLElement) => {
      expect(row.tagName).toBe('DIV');
      expect(row.getAttributeNames().filter(name => name === 'role' || name.startsWith('aria-'))).toEqual([]);
      expect(row.querySelector('input, select, textarea, button')).toBeNull();
    };
    mountPanel();

    const readonly = screen.getByTestId('field-readonly-system.version');
    expect(readonly).toHaveTextContent('0.1.0');
    expectPlainText(readonly);

    showSection('cloud_pickers');
    const secret = screen.getByTestId('field-secret-cloud_pickers.google_drive.client_secret');
    expect(secret).toHaveTextContent('CONFIGURED');
    expectPlainText(secret);
  });

  it('the search box is named Search settings', () => {
    mountPanel();

    const search = screen.getByRole('textbox', { name: 'Search settings' });
    expect(search).toBe(screen.getByTestId('settings-search'));
    // The placeholder stays, and is not what names it (its text differs).
    expect(search).toHaveAttribute('placeholder', '⌕ Search settings…');
  });

  it('no control in the panel is placeholder-only or unnamed', () => {
    // Premise: a placeholder alone gives no accessible name, so the walk below can fail.
    render(<input placeholder="Search settings" />);
    expect(screen.getByPlaceholderText('Search settings')).not.toHaveAccessibleName();

    mountPanel();
    const walked: string[] = [];
    for (const sectionId of ['system', 'memory', 'cloud_pickers']) {
      showSection(sectionId);
      const controls = screen.getByTestId('settings-panel').querySelectorAll('input, select, textarea, button');
      for (const control of controls) {
        const which = control.getAttribute('data-testid') ?? control.textContent ?? control.tagName;
        expect(control, `${sectionId}: ${which}`).toHaveAccessibleName();
        walked.push(which);
      }
    }

    // The walk reached the search box, the top bar, each field kind and the enum options.
    expect(walked).toEqual(expect.arrayContaining([
      'settings-search',
      'settings-topbar-apply',
      'settings-open-yaml',
      'field-text-system.name',
      'INFO',
      'DEBUG',
      'field-number-memory.max_episodes',
      'field-number-memory.relevance_threshold',
      'field-bool-memory.consolidation',
    ]));
  });
});
