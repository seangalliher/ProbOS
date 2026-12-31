/* ProbOS HXI — Root application component */

import { useEffect } from 'react';
import { useWebSocket } from './hooks/useWebSocket';
import { useStore } from './store/useStore';
import { applyDeepLinkView } from './deepLinkView';
import { installShellHost } from './navigation/host';
import { installRoomUrlSync, installAddressReaders } from './navigation/roomUrl';
import { CognitiveCanvas } from './components/CognitiveCanvas';
import { FullKanban } from './components/bridge/FullKanban';
import { FullSystem } from './components/bridge/FullSystem';
import WorkBoard from './components/work/WorkBoard';
import BillDashboard from './components/BillDashboard';
import { GlassLayer } from './components/GlassLayer';
import { IntentSurface } from './components/IntentSurface';
import { DecisionSurface } from './components/DecisionSurface';
import { AgentTooltip } from './components/AgentTooltip';
import { MicPermissionHint } from './components/MicPermissionHint';
import { AgentProfilePanel } from './components/profile';
import { WardRoomPanel } from './components/wardroom';
import { WelcomeOverlay } from './components/WelcomeOverlay';
import { GamePanel } from './components/GamePanel';
import CrewRosterPanel from './components/CrewRosterPanel';
import CrewPersonnelConsole from './components/personnel/CrewPersonnelConsole';
import ChatsPanel from './components/chats/ChatsPanel';
import BehavioralMetricsPanel from './components/BehavioralMetricsPanel';
import SpatialExplorerPanel from './components/SpatialExplorerPanel';
import KnowledgeBrowserPanel from './components/KnowledgeBrowserPanel';
import SettingsPanel from './components/settings/SettingsPanel';
import { ShipsLockerPanel } from './components/bridge/ShipsLockerPanel';
import { McpServersPanel } from './components/mcp/McpServersPanel';
import { McpAppsPanel } from './components/mcp/McpAppsPanel';
import { WorkstationPanel } from './components/workstation/WorkstationPanel';
import { BrowserWorkstationPanel } from './components/workstation/BrowserWorkstationPanel';
import { WorkspacePanel } from './components/workspace/WorkspacePanel';
import { ApprovalsCenterPanel } from './components/approvals/ApprovalsCenterPanel';
import { useSettingsStore } from './store/useSettingsStore';
import CameraLiveIndicator from './components/perception/CameraLiveIndicator';
import HearingStatus from './components/perception/HearingStatus';
import CameraPreviewPanel from './components/perception/CameraPreviewPanel';
import { stopCameraStream } from './hooks/useCameraStream';
import { startVoiceActivity, stopVoiceActivity } from './audio/voiceActivity';
import { speechMicGuard } from './audio/speechMicGuard';

// AD-944: the top-center "HXI panels" toolbar was retired — its nine launches
// now live in the Bridge command stations (communications / personnel / science /
// command). See ui/src/components/bridge/stations.tsx.

export default function App() {
  useWebSocket();
  const mainViewer = useStore((s) => s.mainViewer);

  /* ── Global keydown: type-to-focus like Spotlight ── */
  useEffect(() => {
    function handleGlobalKey(e: KeyboardEvent) {
      // BF-1185 (#2034 F461): an element that cancelled the key has used it, as the driven browser's stream does.
      if (e.defaultPrevented) return;
      if (e.key === ' ' && e.target instanceof Element && e.target.closest('button')) return;
      // Don't capture a key while a field or a select has the focus. The code workstation's editor can focus a div with role="textbox".
      if (document.activeElement?.matches('input, textarea, select, [role="textbox"]')) return;
      // BF-1172 (#2034 F453): an element with aria-modal="true" says that the page behind it is not available. The command line
      // is on that page, so this handler opens it for no key while such an element is in the document, wherever the focus is.
      if (document.querySelector('[aria-modal="true"]')) return;
      // Only printable characters
      if (e.key.length === 1 && !e.ctrlKey && !e.metaKey && !e.altKey) {
        useStore.getState().triggerInput(e.key);
      }
    }
    window.addEventListener('keydown', handleGlobalKey);
    return () => window.removeEventListener('keydown', handleGlobalKey);
  }, []);

  /* AD-733: release the camera stream on page unload — never leave the
   * MediaStream alive across navigation. BF-1126: on pagehide, because a page
   * that asks on beforeunload (an unsaved Settings draft) may stay. */
  useEffect(() => {
    const onUnload = () => { void stopCameraStream(); };
    window.addEventListener('pagehide', onUnload);
    return () => window.removeEventListener('pagehide', onUnload);
  }, []);

  /* BF-304: fetch /api/config on app mount so the snapshot is
   * populated immediately, without requiring the operator to open
   * the Settings dialog. App-level selectors that gate on snapshot
   * values (notably vad_engagement_enabled below) need the config
   * available at first paint, not after a manual interaction. */
  const loadSnapshot = useSettingsStore((s) => s.loadSnapshot);
  useEffect(() => {
    void loadSnapshot();
  }, [loadSnapshot]);

  /* AD-841c: deep-link view reader. On boot, parse `#view=<id>` from the URL
   * hash and dispatch it to the existing management-surface store actions
   * (Agents · Skills · Settings · Ward Room · Work · System). Default-OFF —
   * with no `view` param this is a no-op and boot stays byte-identical. The
   * store handles are injected so the reader stays pure/DI-testable. */
  useEffect(() => {
    applyDeepLinkView(window.location.hash, { store: useStore, settings: useSettingsStore });
  }, []);

  /* AD-1308 S1: `#view=crew&agent=<id>` opens that crew member's room once the roster has arrived
   * (S1-D3). The legacy `#view=` reader above ignores `crew`. */
  /* AD-1308 S2a: the crew link at boot and when typed into the address bar (S2-D8). One owner:
     the boot application's cleanup is the first one the hashchange reader calls. */
  useEffect(() => installAddressReaders({
    target: window, location: window.location, history: window.history, store: useStore, settings: useSettingsStore,
  }), []);
  /* AD-1308 S2a: one place at a time (S2-D1..D5). */
  useEffect(() => installShellHost({
    store: useStore, settings: useSettingsStore, viewportWidth: () => window.innerWidth,
  }), []);
  /* AD-1308 S2a: the address follows the crew room (S2-D8). */
  useEffect(() => installRoomUrlSync({ store: useStore, location: window.location, history: window.history }), []);

  /* AD-733c-7-5: arm/disarm the browser-side Silero VAD loop in sync
   * with the snapshot toggle. Solo-Captain deployments (default
   * vad_engagement_enabled=false) render no audio context, no mic
   * prompt, no first-paint regression. */
  const vadEnabled = useSettingsStore(
    (s) => Boolean((s.snapshot?.config as any)?.perception?.vad_engagement_enabled),
  );
  useEffect(() => {
    if (!vadEnabled) {
      stopVoiceActivity();
      return;
    }
    void startVoiceActivity({ guard: speechMicGuard });
    return () => { stopVoiceActivity(); };
  }, [vadEnabled]);

  return (
    <div style={{ position: 'relative', width: '100%', height: '100%' }}>
      {mainViewer === 'canvas' ? <CognitiveCanvas /> : mainViewer === 'kanban' ? <FullKanban /> : mainViewer === 'work' ? <WorkBoard /> : mainViewer === 'bills' ? <BillDashboard /> : <FullSystem />}
      <GlassLayer />
      <IntentSurface />
      <DecisionSurface />
      <AgentTooltip />
      {/* AD-736: mic-permission state surface (renders only on denied/unavailable). */}
      <MicPermissionHint />
      <AgentProfilePanel />
      <GamePanel />
      <WardRoomPanel />
      <CrewRosterPanel />
      <CrewPersonnelConsole />
      <ChatsPanel />
      <BehavioralMetricsPanel />
      <SpatialExplorerPanel />
      <KnowledgeBrowserPanel />
      <SettingsPanel />
      <ShipsLockerPanel />
      <McpServersPanel />
      <WorkstationPanel />
      <WorkspacePanel />
      <McpAppsPanel />
      <BrowserWorkstationPanel />
      <CameraLiveIndicator />
      {/* AD-1378 S1-H (#1935): hearing on/muted, the listening indicator and the speech mic, always visible. */}
      <HearingStatus />
      <CameraPreviewPanel />
      {/* AD-1201: the approve/deny experience. BF-710 mounted the two panels in a
          fixed top-right stack at `top: 12, right: 12` — the exact position of the
          AD-325 BRIDGE toggle, which it covered completely. Pending approvals now
          rise in the Bridge as an APPROVALS activity-feed section; its Expand
          affordance opens this centre, which hosts the same two panels. Mounted
          unconditionally and self-gated on `approvalsCenterOpen`, matching the
          other overlay panels above. Still poll-driven; a live-push consumer on
          CAPABILITY_REQUEST_FILED remains the follow-up. */}
      <ApprovalsCenterPanel />
      <WelcomeOverlay />
    </div>
  );
}
