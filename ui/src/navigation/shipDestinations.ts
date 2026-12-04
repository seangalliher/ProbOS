/* AD-1308 S2b: the five named destinations of the navigation band, as data. Each `open` calls one existing
 * initializer; 2a's host (navigation/host.ts) applies its one-place-at-a-time rule to what these open, so nothing here
 * closes anything. */

import type { HXIState } from '../store/useStore';
import type { SettingsState } from '../store/useSettingsStore';

type StoreHook = typeof import('../store/useStore').useStore;
type SettingsHook = typeof import('../store/useSettingsStore').useSettingsStore;

export type ShipDestinationId = 'crew' | 'conversations' | 'work' | 'knowledge' | 'settings';

export interface ShipDestination {
  id: ShipDestinationId;
  label: string;
  isCurrent(main: HXIState, settings: Pick<SettingsState, 'open'>): boolean;
  open(deps: { store: StoreHook; settings: SettingsHook }): void;
}

export const SHIP_DESTINATIONS: readonly ShipDestination[] = [
  {
    id: 'crew',
    label: 'Crew',
    isCurrent: (main) => main.crewManifestOpen,
    open: ({ store }) => { void store.getState().openCrewManifest(); },
  },
  {
    id: 'conversations',
    label: 'Conversations',
    isCurrent: (main) => main.chatsOpen,
    open: ({ store }) => { store.getState().openChats(); },
  },
  {
    id: 'work',
    label: 'Work',
    isCurrent: (main) => main.mainViewer === 'work',
    open: ({ store }) => { store.setState({ mainViewer: 'work' }); },
  },
  {
    id: 'knowledge',
    label: 'Knowledge',
    isCurrent: (main) => main.knowledgeBrowserOpen,
    open: ({ store }) => { void store.getState().openKnowledgeBrowser(); },
  },
  {
    id: 'settings',
    label: 'Settings',
    isCurrent: (_main, settings) => settings.open,
    open: ({ settings }) => { void settings.getState().openSettings(); },
  },
];
