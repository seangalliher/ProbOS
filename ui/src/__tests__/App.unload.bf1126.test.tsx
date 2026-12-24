/** BF-1126 (#2034 F192): in the desktop App, a page that refuses to go because of a Settings draft keeps the camera, and a page
 * that goes stops it. The real App, SettingsPanel and stores; every other panel is a stub. */
import { afterEach, beforeEach, expect, it, vi } from 'vitest';
import { act, cleanup, render } from '@testing-library/react';

import App from '../App';
import { stopCameraStream } from '../hooks/useCameraStream';
import { useSettingsStore } from '../store/useSettingsStore';
import { useStore } from '../store/useStore';

vi.mock('../hooks/useWebSocket', () => ({ useWebSocket: () => {} }));
vi.mock('../hooks/useCameraStream', () => ({ startCameraStream: vi.fn(), stopCameraStream: vi.fn(async () => undefined) }));
vi.mock('../audio/voiceActivity', () => ({ startVoiceActivity: vi.fn(), stopVoiceActivity: vi.fn() }));
vi.mock('../audio/speechMicGuard', () => ({ speechMicGuard: {} }));
vi.mock('../components/CognitiveCanvas', () => ({ CognitiveCanvas: () => null }));
vi.mock('../components/bridge/FullKanban', () => ({ FullKanban: () => null }));
vi.mock('../components/bridge/FullSystem', () => ({ FullSystem: () => null }));
vi.mock('../components/work/WorkBoard', () => ({ default: () => null }));
vi.mock('../components/BillDashboard', () => ({ default: () => null }));
vi.mock('../components/GlassLayer', () => ({ GlassLayer: () => null }));
vi.mock('../components/IntentSurface', () => ({ IntentSurface: () => null }));
vi.mock('../components/DecisionSurface', () => ({ DecisionSurface: () => null }));
vi.mock('../components/AgentTooltip', () => ({ AgentTooltip: () => null }));
vi.mock('../components/MicPermissionHint', () => ({ MicPermissionHint: () => null }));
vi.mock('../components/profile', () => ({ AgentProfilePanel: () => null }));
vi.mock('../components/wardroom', () => ({ WardRoomPanel: () => null }));
vi.mock('../components/WelcomeOverlay', () => ({ WelcomeOverlay: () => null }));
vi.mock('../components/GamePanel', () => ({ GamePanel: () => null }));
vi.mock('../components/CrewRosterPanel', () => ({ default: () => null }));
vi.mock('../components/personnel/CrewPersonnelConsole', () => ({ default: () => null }));
vi.mock('../components/chats/ChatsPanel', () => ({ default: () => null }));
vi.mock('../components/BehavioralMetricsPanel', () => ({ default: () => null }));
vi.mock('../components/SpatialExplorerPanel', () => ({ default: () => null }));
vi.mock('../components/KnowledgeBrowserPanel', () => ({ default: () => null }));
vi.mock('../components/bridge/ShipsLockerPanel', () => ({ ShipsLockerPanel: () => null }));
vi.mock('../components/mcp/McpServersPanel', () => ({ McpServersPanel: () => null }));
vi.mock('../components/mcp/McpAppsPanel', () => ({ McpAppsPanel: () => null }));
vi.mock('../components/workstation/WorkstationPanel', () => ({ WorkstationPanel: () => null }));
vi.mock('../components/workstation/BrowserWorkstationPanel', () => ({ BrowserWorkstationPanel: () => null }));
vi.mock('../components/workspace/WorkspacePanel', () => ({ WorkspacePanel: () => null }));
vi.mock('../components/approvals/ApprovalsCenterPanel', () => ({ ApprovalsCenterPanel: () => null }));
vi.mock('../components/perception/CameraLiveIndicator', () => ({ default: () => null }));
vi.mock('../components/perception/HearingStatus', () => ({ default: () => null }));
vi.mock('../components/perception/CameraPreviewPanel', () => ({ default: () => null }));

function resetStores(): void {
  useSettingsStore.setState(useSettingsStore.getInitialState(), true);
  useStore.setState(useStore.getInitialState(), true);
}

beforeEach(() => {
  resetStores();
  vi.mocked(stopCameraStream).mockClear();
  vi.stubGlobal('fetch', vi.fn(async () => new Response('{}', { status: 503 })));
});

afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
  resetStores();
});

it('A-1 with a Settings draft the page refuses to go and the camera stays; when the page goes the camera stops', async () => {
  await act(async () => { render(<App />); });
  act(() => { useSettingsStore.getState().setDraftField('system.name', 'Renamed'); });
  expect(useSettingsStore.getState().open).toBe(false);
  expect(stopCameraStream).not.toHaveBeenCalled();

  const asked = new Event('beforeunload', { cancelable: true });
  window.dispatchEvent(asked);
  expect(asked.defaultPrevented).toBe(true);
  expect(stopCameraStream).not.toHaveBeenCalled();

  window.dispatchEvent(new Event('pagehide'));
  expect(stopCameraStream).toHaveBeenCalledTimes(1);

  cleanup();
  window.dispatchEvent(new Event('pagehide'));
  expect(stopCameraStream).toHaveBeenCalledTimes(1);
});
