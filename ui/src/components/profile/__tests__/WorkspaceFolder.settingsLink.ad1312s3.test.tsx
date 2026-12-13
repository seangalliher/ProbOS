/**
 * AD-1312 S3 (S3-D10), section 6.7: the Work tab's "Settings → Code Execution" hint is a link into Settings. The real
 * WorkspaceFolder over the real settings store, with the workspace read injected through `deps` and GET /api/config
 * answered by a stub that builds a new real Response for every call. The component writes the settings store only, so
 * that store and fetch are put back after each case.
 */
import { cleanup, render, screen, waitFor, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';

import { useSettingsStore, type ConfigSnapshot } from '../../../store/useSettingsStore';
import { WorkspaceFolder, type WorkspaceInfo } from '../WorkspaceFolder';

const LINK_NAME = 'Settings → Code Execution';

const SNAPSHOT: ConfigSnapshot = {
  config: {},
  secret_present: {},
  sections: [
    { section_id: 'system', label: 'System', glyph: '◇', domain: 'Core', description: 'System section.', fields: [] },
    { section_id: 'execution', label: 'Code Execution', glyph: '◇', domain: 'Core', description: 'Code execution section.', fields: [] },
  ],
  domain_counts: { Core: 2 },
  domain_order: ['Core'],
  section_count: 2,
  config_path: '/tmp/system.yaml',
  uptime_seconds: 1,
  csrf_token: 'fake-token-abc',
};

function info(over: Partial<WorkspaceInfo> = {}): WorkspaceInfo {
  return {
    enabled: true, persistent: true, root: '/data/ws', path: '/data/ws/ezri', owner: 'ezri', exists: true,
    files: [], total_bytes: 0, ...over,
  };
}

beforeEach(() => {
  useSettingsStore.setState(useSettingsStore.getInitialState(), true);
});

afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
  useSettingsStore.setState(useSettingsStore.getInitialState(), true);
});

describe('The Work tab links into Settings (AD-1312 S3, section 6.7)', () => {
  it('with code execution off, the hint links to Code Execution', async () => {
    const off = vi.fn(async () => info({ enabled: false, path: null }));
    render(<WorkspaceFolder agentId="ezri" deps={{ fetchWorkspace: off }} />);

    const folder = screen.getByTestId('workspace-folder');
    const link = await within(folder).findByRole('button', { name: LINK_NAME });
    expect(link).toBe(screen.getByTestId('workspace-settings-link'));
    expect(folder).toHaveTextContent('Code execution is disabled. Enable it in Settings → Code Execution.');

    cleanup();
    const on = vi.fn(async () => info());
    render(<WorkspaceFolder agentId="ezri" deps={{ fetchWorkspace: on }} />);
    // Premise: the enabled view has loaded, so the missing link is that view's answer and not a view that never loaded.
    await screen.findByTestId('workspace-path');
    expect(screen.queryByRole('button', { name: LINK_NAME })).toBeNull();
    expect(screen.queryByTestId('workspace-settings-link')).toBeNull();
  });

  it('the link opens Settings on Code Execution', async () => {
    const user = userEvent.setup();
    const read = vi.fn(async (): Promise<Response> => (
      new Response(JSON.stringify(SNAPSHOT), { status: 200, headers: { 'Content-Type': 'application/json' } })
    ));
    vi.stubGlobal('fetch', read);
    const off = vi.fn(async () => info({ enabled: false, path: null }));
    render(<WorkspaceFolder agentId="ezri" deps={{ fetchWorkspace: off }} />);
    const link = await screen.findByRole('button', { name: LINK_NAME });
    // Premise: Settings is closed and unread with its first section selected, so what follows is the press's doing.
    expect(useSettingsStore.getState()).toMatchObject({ open: false, loaded: false, selectedSectionId: 'system' });

    await user.tab();
    expect(link).toHaveFocus();
    await user.keyboard('{Enter}');

    expect(useSettingsStore.getState().open).toBe(true);
    await waitFor(() => expect(useSettingsStore.getState().selectedSectionId).toBe('execution'));
    expect(useSettingsStore.getState().loaded).toBe(true);
    expect(read).toHaveBeenCalledTimes(1);
    expect(read).toHaveBeenCalledWith('/api/config');
  });

  it('the link is underlined, so colour is not the only cue that the hint holds a link', async () => {
    const off = vi.fn(async () => info({ enabled: false, path: null }));
    render(<WorkspaceFolder agentId="ezri" deps={{ fetchWorkspace: off }} />);

    const link = await screen.findByRole('button', { name: LINK_NAME });
    // Premise: this is the control that opens Settings from the hint.
    expect(link).toBe(screen.getByTestId('workspace-settings-link'));
    expect(link.style.textDecoration).toBe('underline');
  });
});
