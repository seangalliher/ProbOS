/**
 * AD-1312 S3 (S3-D12), section 6.6: the presentation reset. The real jsdom `localStorage` through the default storage, with
 * every key written out so that a renamed key fails here. A case that expects a key to be gone first shows that it was
 * stored. The Window layout control (the last case) renders the real SettingsSidebar over the real stores, and every press
 * is made with user-event. The room's listener is the case appended to AgentProfilePanel.size.ad1308s3c.test.tsx.
 */
import { cleanup, render, screen } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';

import SettingsSidebar from '../../components/settings/SettingsSidebar';
import { useSettingsStore, type ConfigSnapshot } from '../../store/useSettingsStore';
import { useStore } from '../../store/useStore';
import { onPresentationReset, resetPresentation } from '../presentationState';

type Entries = Array<[string, string]>;

const ROOM = 'probos.room.size.v1';
const ROOM_LEGACY = 'hxi_profile_panel_size';
const BRIDGE = 'probos.bridge.pinned.v1';
const RESET_MESSAGE = 'Resets the crew room size and the Bridge pin. Chat history, drafts and other settings are not changed.';

const SNAPSHOT: ConfigSnapshot = {
  config: {},
  secret_present: {},
  sections: [{ section_id: 'system', label: 'System', glyph: '◇', domain: 'Core', description: 'System section.', fields: [] }],
  domain_counts: { Core: 1 },
  domain_order: ['Core'],
  section_count: 1,
  config_path: '/tmp/system.yaml',
  uptime_seconds: 1,
  csrf_token: 'fake-token-abc',
};

// What the reset clears: the room's size under both of its keys, and the Bridge's pin.
const LISTED: Entries = [[ROOM, '{"w":600,"h":700}'], [ROOM_LEGACY, '{"w":600,"h":700}'], [BRIDGE, 'true']];
// What it leaves: the chat history, the Proactive soft-disable, the Ward Room mode and a look-alike of the room's key.
const OTHERS: Entries = [
  ['hxi_chat_history', '[{"role":"user","text":"kept"}]'],
  ['probos.proactive.softDisable', '1'],
  ['probos.wardroom.mode', 'floating'],
  ['probos.room.size.v2', '{"w":500,"h":500}'],
];

const byKey = ([a]: [string, string], [b]: [string, string]): number => (a < b ? -1 : a > b ? 1 : 0);

/** Every entry, enumerated with `length` and `key(i)`, in key order. */
function entries(): Entries {
  const found: Entries = [];
  for (let index = 0; index < localStorage.length; index += 1) {
    const key = localStorage.key(index);
    if (key !== null) found.push([key, localStorage.getItem(key) ?? '']);
  }
  return found.sort(byKey);
}

/** Replaces the whole storage with the given items. */
function seed(items: Entries): void {
  localStorage.clear();
  for (const [key, value] of items) localStorage.setItem(key, value);
}

function denied(): never {
  throw new DOMException('denied', 'SecurityError');
}

const unsubscribes: Array<() => void> = [];

/** Subscribes the listener and remembers its unsubscribe, so that no case leaves one behind. */
function listen(listener: () => void): () => void {
  const off = onPresentationReset(listener);
  unsubscribes.push(off);
  return off;
}

beforeEach(() => {
  localStorage.clear();
  useStore.setState(useStore.getInitialState(), true);
  useSettingsStore.setState(useSettingsStore.getInitialState(), true);
});

afterEach(() => {
  cleanup();
  vi.restoreAllMocks();
  for (const off of unsubscribes.splice(0)) off();
  localStorage.clear();
  useStore.setState(useStore.getInitialState(), true);
  useSettingsStore.setState(useSettingsStore.getInitialState(), true);
});

describe('The presentation reset (AD-1312 S3, section 6.6)', () => {
  it('resetPresentation removes exactly the listed keys and their legacy key', () => {
    seed([...LISTED, ...OTHERS]);
    // Premise: all seven are stored, so a key that is gone below was removed by the reset.
    expect(entries()).toHaveLength(7);

    expect(resetPresentation()).toBe(3);

    for (const [key] of LISTED) expect(localStorage.getItem(key), key).toBeNull();
    expect(entries()).toEqual([...OTHERS].sort(byKey));

    // A key that holds nothing is not counted.
    expect(resetPresentation()).toBe(0);
    seed([[BRIDGE, 'true']]);
    expect(resetPresentation()).toBe(1);
    expect(entries()).toEqual([]);
  });

  it('a storage that throws, or none, never throws and still tells the listeners', () => {
    const listener = vi.fn();
    listen(listener);
    // The real storage holds the listed items: a reset that ignored its argument would remove them and return 3.
    seed(LISTED);
    const listed = [ROOM, ROOM_LEGACY, BRIDGE];
    const getItem = vi.fn((_key: string): string | null => denied());
    const removeItem = vi.fn((_key: string): void => denied());
    const attempts: Array<[string, () => number]> = [
      ['getItem throws', () => resetPresentation({ getItem } as unknown as Storage)],
      ['removeItem throws', () => resetPresentation({ getItem: () => '1', removeItem } as unknown as Storage)],
      ['no storage', () => resetPresentation(null)],
    ];

    for (const [label, attempt] of attempts) {
      listener.mockClear();
      let removed = -1;
      expect(() => { removed = attempt(); }, label).not.toThrow();
      expect(removed, label).toBe(0);
      expect(listener, label).toHaveBeenCalledTimes(1);
    }

    // Every listed key was tried, so one failure does not end the reset.
    expect(getItem.mock.calls.map(([key]) => key)).toEqual(listed);
    expect(removeItem.mock.calls.map(([key]) => key)).toEqual(listed);
    expect(entries()).toEqual([...LISTED].sort(byKey));

    // Reading `window.localStorage` can itself throw (a blocked storage).
    listener.mockClear();
    vi.spyOn(window, 'localStorage', 'get').mockImplementation(denied);
    expect(resetPresentation()).toBe(0);
    expect(listener).toHaveBeenCalledTimes(1);
  });

  it('listeners', () => {
    const first = vi.fn();
    const off = listen(first);
    seed(LISTED);
    expect(first).not.toHaveBeenCalled();

    // Once per reset, not once per removed key; and a reset that removes nothing still tells it.
    expect(resetPresentation()).toBe(3);
    expect(first).toHaveBeenCalledTimes(1);
    resetPresentation();
    expect(first).toHaveBeenCalledTimes(2);

    off();
    resetPresentation();
    expect(first).toHaveBeenCalledTimes(2);

    // A listener that throws does not stop the one registered after it, nor the reset's own answer.
    const thrower = vi.fn((): void => { throw new Error('listener failed'); });
    const after = vi.fn();
    listen(thrower);
    listen(after);
    seed(LISTED);
    expect(resetPresentation()).toBe(3);
    expect(thrower).toHaveBeenCalledTimes(1);
    expect(after).toHaveBeenCalledTimes(1);
  });

  it('the store unpins the Bridge in memory and writes nothing', () => {
    const setItem = vi.spyOn(Storage.prototype, 'setItem');
    useStore.getState().setBridgePinned(true);
    // Premise: the store's own writer stores the key, and the spy sees that write.
    expect(setItem).toHaveBeenCalledWith(BRIDGE, 'true');
    expect(useStore.getState().bridgePinned).toBe(true);
    expect(localStorage.getItem(BRIDGE)).toBe('true');
    setItem.mockClear();

    resetPresentation();

    expect(useStore.getState().bridgePinned).toBe(false);
    expect(localStorage.getItem(BRIDGE)).toBeNull();
    expect(setItem).not.toHaveBeenCalled();
  });

  it('the Window layout control', async () => {
    const user = userEvent.setup();
    const seeded: Entries = [...LISTED, ...OTHERS].sort(byKey);
    seed(seeded);
    useSettingsStore.setState({ open: true, loaded: true, snapshot: SNAPSHOT, selectedSectionId: 'system', search: '' });
    render(<SettingsSidebar />);
    const reset = screen.getByRole('button', { name: 'Reset window layout' });
    const keepLayout = (): HTMLElement => screen.getByRole('button', { name: 'Keep layout' });
    const noStrip = (): void => { expect(screen.queryByTestId('settings-reset-confirm')).toBeNull(); };
    expect(reset).toBe(screen.getByTestId('settings-reset-layout'));
    expect(screen.getByTestId('settings-window-layout')).toHaveTextContent('Window layout');
    // The note is a polite live region that is empty until a reset has happened.
    expect(screen.getByTestId('settings-reset-note')).toHaveAttribute('aria-live', 'polite');
    expect(screen.getByTestId('settings-reset-note')).not.toHaveAttribute('role');
    expect(screen.getByTestId('settings-reset-note')).toBeEmptyDOMElement();
    noStrip();

    await user.click(reset);

    const shown = screen.getByTestId('settings-reset-confirm');
    expect(screen.getByRole('group', { name: RESET_MESSAGE })).toBe(shown);
    expect(keepLayout()).toHaveFocus();

    // The repeated request (4.9 row 10): the same strip stays, and focus stays on the pressed control.
    await user.tab({ shift: true });
    // Premise: Reset window layout holds focus again, so the repeated request is pressed from it.
    expect(reset).toHaveFocus();
    await user.keyboard('{Enter}');
    expect(screen.getAllByTestId('settings-reset-confirm')).toHaveLength(1);
    expect(screen.getByTestId('settings-reset-confirm')).toBe(shown);
    expect(reset).toHaveFocus();
    await user.tab();
    // Premise: Keep layout holds focus, so the next press is its own.
    expect(keepLayout()).toHaveFocus();

    // Keep layout removes nothing and puts focus on the control that asked.
    await user.keyboard('{Enter}');
    noStrip();
    expect(reset).toHaveFocus();
    expect(document.activeElement).not.toBe(document.body);
    expect(entries()).toEqual(seeded);

    // Escape inside the strip behaves as Keep layout.
    await user.click(reset);
    // Premise: Keep layout holds focus, so the Escape is heard inside the strip.
    expect(keepLayout()).toHaveFocus();
    await user.keyboard('{Escape}');
    noStrip();
    expect(reset).toHaveFocus();
    expect(entries()).toEqual(seeded);
    expect(screen.getByTestId('settings-reset-note')).toBeEmptyDOMElement();

    // Reset removes the listed keys, says so, and puts focus back on the control that asked.
    await user.click(reset);
    await user.tab();
    // Premise: Reset (the strip's confirm) holds focus before the strip goes.
    expect(screen.getByRole('button', { name: 'Reset' })).toHaveFocus();
    await user.keyboard('{Enter}');
    noStrip();
    expect(reset).toHaveFocus();
    for (const [key] of LISTED) expect(localStorage.getItem(key), key).toBeNull();
    expect(entries()).toEqual([...OTHERS].sort(byKey));
    expect(screen.getByTestId('settings-reset-note').textContent).toBe('Window layout reset.');
  });

  it('a reset tells the listeners it had when the pass began: one removed or added during the pass changes the next reset, not this one', () => {
    const heard: string[] = [];
    let offLater = (): void => {};
    let changed = false;
    const changer = (): void => {
      heard.push('changer');
      if (changed) return;
      changed = true;
      offLater();
      listen(() => { heard.push('added'); });
    };
    // The changer is subscribed before the later listener, so it runs first in the same pass.
    listen(changer);
    offLater = listen(() => { heard.push('later'); });

    resetPresentation();
    const thisReset = heard.splice(0);
    resetPresentation();
    const nextReset = heard.splice(0);

    // Premise: the changes were made and took effect: the next reset tells the new listener and no longer the unsubscribed one.
    expect(nextReset).toEqual(['changer', 'added']);
    // This reset still told the later listener once, and did not tell the new one.
    expect(thisReset).toEqual(['changer', 'later']);
  });
});
