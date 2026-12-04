/* AD-1308 S2b 6.1: the five destinations of the navigation band. The module is pure/DI, so these tests feed recording
 * fakes (BF-287 discipline, as destinations.ad1308.test.ts): a spy store and a spy settings hook that count every action
 * call. */

import { describe, expect, it, vi } from 'vitest';
import { SHIP_DESTINATIONS, type ShipDestinationId } from '../shipDestinations';
import type { HXIState } from '../../store/useStore';
import type { SettingsState } from '../../store/useSettingsStore';

type Deps = Parameters<(typeof SHIP_DESTINATIONS)[number]['open']>[0];

function makeFakes() {
  const actions = {
    openCrewManifest: vi.fn(),
    openChats: vi.fn(),
    openKnowledgeBrowser: vi.fn(async () => {}),
  };
  const setState = vi.fn();
  const settingsActions = { openSettings: vi.fn(async () => {}) };
  const deps = {
    store: { getState: () => actions, setState },
    settings: { getState: () => settingsActions },
  } as unknown as Deps;
  const spies: Array<ReturnType<typeof vi.fn>> = [...Object.values(actions), settingsActions.openSettings, setState];
  const calls = (): number => spies.reduce((total, spy) => total + spy.mock.calls.length, 0);
  return { deps, actions, setState, settingsActions, calls };
}

const destination = (id: ShipDestinationId) => {
  const found = SHIP_DESTINATIONS.find((d) => d.id === id);
  if (!found) throw new Error(`no destination ${id}`);
  return found;
};

const mainState = (over: Partial<HXIState> = {}): HXIState => ({
  crewManifestOpen: false, chatsOpen: false, knowledgeBrowserOpen: false, mainViewer: 'canvas', ...over,
}) as unknown as HXIState;
const settingsState = (open: boolean): SettingsState => ({ open }) as unknown as SettingsState;

describe('shipDestinations (AD-1308 S2b)', () => {
  it('6.1-1 the five destinations in order with their labels', () => {
    expect(SHIP_DESTINATIONS.map((d) => [d.id, d.label])).toEqual([
      ['crew', 'Crew'], ['conversations', 'Conversations'], ['work', 'Work'], ['knowledge', 'Knowledge'], ['settings', 'Settings'],
    ]);
  });

  it('6.1-2 crew opens the roster through openCrewManifest', () => {
    const fakes = makeFakes();
    expect(fakes.calls()).toBe(0);
    destination('crew').open(fakes.deps);
    expect(fakes.actions.openCrewManifest).toHaveBeenCalledTimes(1);
    expect(fakes.calls()).toBe(1);
  });

  it('6.1-3 conversations opens Chats; work sets mainViewer to work', () => {
    const chats = makeFakes();
    destination('conversations').open(chats.deps);
    expect(chats.actions.openChats).toHaveBeenCalledTimes(1);
    expect(chats.calls()).toBe(1);

    const work = makeFakes();
    expect(work.setState).not.toHaveBeenCalled();
    destination('work').open(work.deps);
    expect(work.setState).toHaveBeenCalledTimes(1);
    expect(work.setState).toHaveBeenCalledWith({ mainViewer: 'work' });
    expect(work.calls()).toBe(1);
  });

  it("6.1-4 knowledge opens Ship's Records; settings opens Settings through the settings store", () => {
    const knowledge = makeFakes();
    destination('knowledge').open(knowledge.deps);
    expect(knowledge.actions.openKnowledgeBrowser).toHaveBeenCalledTimes(1);
    expect(knowledge.settingsActions.openSettings).not.toHaveBeenCalled();

    const settings = makeFakes();
    destination('settings').open(settings.deps);
    expect(settings.settingsActions.openSettings).toHaveBeenCalledTimes(1);
    expect(settings.actions.openKnowledgeBrowser).not.toHaveBeenCalled();
  });

  it("6.1-5 isCurrent reflects each surface's own flag, and work only on the work stage", () => {
    const none = mainState();
    expect(SHIP_DESTINATIONS.map((d) => d.isCurrent(none, settingsState(false)))).toEqual([false, false, false, false, false]);
    expect(destination('crew').isCurrent(mainState({ crewManifestOpen: true }), settingsState(false))).toBe(true);
    expect(destination('conversations').isCurrent(mainState({ chatsOpen: true }), settingsState(false))).toBe(true);
    expect(destination('knowledge').isCurrent(mainState({ knowledgeBrowserOpen: true }), settingsState(false))).toBe(true);
    expect(destination('settings').isCurrent(none, settingsState(true))).toBe(true);
    expect(destination('work').isCurrent(mainState({ mainViewer: 'work' }), settingsState(false))).toBe(true);
    for (const stage of ['canvas', 'kanban', 'system', 'bills'] as const) {
      expect(destination('work').isCurrent(mainState({ mainViewer: stage }), settingsState(false)), stage).toBe(false);
    }
    // Each flag marks only its own destination.
    expect(SHIP_DESTINATIONS.filter((d) => d.isCurrent(mainState({ chatsOpen: true }), settingsState(false))).map((d) => d.id))
      .toEqual(['conversations']);
  });

  it('6.1-6 no destination calls more than one action', () => {
    for (const d of SHIP_DESTINATIONS) {
      const fakes = makeFakes();
      expect(fakes.calls(), d.id).toBe(0);
      d.open(fakes.deps);
      expect(fakes.calls(), d.id).toBe(1);
    }
  });
});
