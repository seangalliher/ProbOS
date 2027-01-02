/* AD-741 — Settings overlay panel root.
 *
 * Mounted unconditionally in App.tsx (returns null when ``open`` is false),
 * mirrors the existing WardRoomPanel / CrewRosterPanel overlay pattern.
 */

import { useCallback, useEffect, useRef, useState } from 'react';

import { useSettingsStore } from '../../store/useSettingsStore';
import { useStore } from '../../store/useStore';
import { navFocusTarget } from '../shell/navAnchors';
import { useOverlayLifecycle } from '../ui/overlay';
import { ResourceStatus } from '../ui/ResourceStatus';
import { z } from '../ui/tokens';
import SettingsSidebar from './SettingsSidebar';
import SettingsMain from './SettingsMain';
import { ConfirmStrip } from '../ui/ConfirmStrip';
import { SettingsTopBar, SettingsStatusBar, YamlModal } from './SettingsTopBar';
import { settingsLayout, settingsRect } from './settingsLayout';

const readViewport = (): { w: number; h: number } => ({
  w: Number.isFinite(window.innerWidth) ? window.innerWidth : 0,
  h: Number.isFinite(window.innerHeight) ? window.innerHeight : 0,
});

const discardMessage = (n: number, applying: boolean): string =>
  `Discard ${n} unsaved ${n === 1 ? 'change' : 'changes'}?${applying ? ' An APPLY is running; discarding does not stop it.' : ''}`;

export default function SettingsPanel() {
  const open = useSettingsStore(s => s.open);
  const snapshot = useSettingsStore(s => s.snapshot);
  const configRead = useSettingsStore(s => s.configRead);
  const draftCount = useSettingsStore(s => s.draftCount);
  const applying = useSettingsStore(s => s.applying);
  const closeSettings = useSettingsStore(s => s.closeSettings);
  const discardDraft = useSettingsStore(s => s.discardDraft);
  const retryConfigRead = useSettingsStore(s => s.retryConfigRead);
  const bridgeOpen = useStore(s => s.bridgeOpen);
  const rootRef = useRef<HTMLDivElement>(null);
  const regionRef = useRef<HTMLElement>(null);
  const closeButtonRef = useRef<HTMLButtonElement>(null);
  const [confirming, setConfirming] = useState(false);
  const [viewport, setViewport] = useState(readViewport);
  useEffect(() => {
    const onResize = (): void => setViewport(readViewport());
    window.addEventListener('resize', onResize);
    return () => window.removeEventListener('resize', onResize);
  }, []);
  useEffect(() => { if (!open) setConfirming(false); }, [open]);
  // BF-1126 (#2034 F192): the draft is in memory only, so a reload or a closed tab loses it. While it holds a field, shown or
  // closed, the browser asks first. The page may stay: what must end only when it goes listens to pagehide.
  const dirty = draftCount > 0;
  useEffect(() => {
    if (!dirty) return;
    const ask = (event: BeforeUnloadEvent): void => { event.preventDefault(); };
    window.addEventListener('beforeunload', ask);
    return () => window.removeEventListener('beforeunload', ask);
  }, [dirty]);
  // AD-1312 S3 (S3-D8, erratum): a close request ends with its reason. An emptied draft (DISCARD, a saved APPLY) clears it
  // during render, so a later edit never brings back the strip or moves focus. The `confirming &&` guard keeps this from looping.
  if (confirming && draftCount === 0) setConfirming(false);
  const requestClose = useCallback((): void => {
    if (useSettingsStore.getState().draftCount > 0) setConfirming(true);
    else closeSettings();
  }, [closeSettings]);
  const lifecycle = useOverlayLifecycle({
    open,
    onClose: requestClose,
    containerRef: rootRef,
    fallbackFocus: () => navFocusTarget('settings'),
  });

  if (!open) return null;

  const rect = settingsRect(viewport.w, bridgeOpen);
  const layout = settingsLayout(viewport.w - rect.right);
  const showConfirm = confirming && draftCount > 0;
  const keepEditing = (): void => { closeButtonRef.current?.focus(); setConfirming(false); };
  const discardAndClose = (): void => { setConfirming(false); discardDraft(); closeSettings(); };
  const retry = (): void => { regionRef.current?.focus(); void retryConfigRead(); };

  return (
    <div
      data-testid="settings-panel"
      ref={rootRef}
      tabIndex={-1}
      onKeyDown={lifecycle.onKeyDown}
      onFocus={lifecycle.onFocus}
      style={{
        position: 'fixed',
        ...rect,
        zIndex: z.overlay,
        background: 'rgba(6,6,12,0.92)',
        backdropFilter: 'blur(12px)',
        WebkitBackdropFilter: 'blur(12px)',
        display: 'flex',
        flexDirection: 'column',
        fontFamily: "'JetBrains Mono', monospace",
        color: '#c8c8d8',
      }}
    >
      <SettingsTopBar closeRef={closeButtonRef} focusSinkRef={regionRef} onRequestClose={requestClose} />
      {showConfirm && (
        <ConfirmStrip
          testId="settings-close-confirm"
          message={discardMessage(draftCount, applying)}
          cancelLabel="Keep editing"
          confirmLabel="Discard and close"
          onCancel={keepEditing}
          onConfirm={discardAndClose}
        />
      )}
      <section
        ref={regionRef}
        tabIndex={-1}
        data-hxi-focus=""
        aria-label="Settings resource"
        style={{ flex: 1, display: 'flex', flexDirection: layout === 'stacked' ? 'column' : 'row', minHeight: 0, minWidth: 0 }}
      >
        {snapshot === null ? (
          <div style={{ flex: 1, padding: 24 }}>
            <ResourceStatus label="Settings" state={configRead} onRetry={retry} />
          </div>
        ) : (
          <>
            <SettingsSidebar layout={layout} viewportHeight={viewport.h} />
            <SettingsMain layout={layout} />
          </>
        )}
      </section>
      <SettingsStatusBar />
      <YamlModal />
    </div>
  );
}
