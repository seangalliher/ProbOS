/* AD-741 — Settings overlay panel root.
 *
 * Mounted unconditionally in App.tsx (returns null when ``open`` is false),
 * mirrors the existing WardRoomPanel / CrewRosterPanel overlay pattern.
 */

import { useEffect, useState } from 'react';

import { useSettingsStore } from '../../store/useSettingsStore';
import { useStore } from '../../store/useStore';
import SettingsSidebar from './SettingsSidebar';
import SettingsMain from './SettingsMain';
import { SettingsTopBar, SettingsStatusBar, YamlModal } from './SettingsTopBar';
import { settingsLayout, settingsRect } from './settingsLayout';

const readViewport = (): { w: number; h: number } => ({
  w: Number.isFinite(window.innerWidth) ? window.innerWidth : 0,
  h: Number.isFinite(window.innerHeight) ? window.innerHeight : 0,
});

export default function SettingsPanel() {
  const open = useSettingsStore(s => s.open);
  const loading = useSettingsStore(s => s.loading);
  const loaded = useSettingsStore(s => s.loaded);
  const bridgeOpen = useStore(s => s.bridgeOpen);
  const [viewport, setViewport] = useState(readViewport);
  useEffect(() => {
    const onResize = (): void => setViewport(readViewport());
    window.addEventListener('resize', onResize);
    return () => window.removeEventListener('resize', onResize);
  }, []);

  if (!open) return null;

  const rect = settingsRect(viewport.w, bridgeOpen);
  const layout = settingsLayout(viewport.w - rect.right);

  return (
    <div
      data-testid="settings-panel"
      style={{
        position: 'fixed',
        inset: 0,
        zIndex: 30,
        background: 'rgba(6,6,12,0.92)',
        backdropFilter: 'blur(12px)',
        WebkitBackdropFilter: 'blur(12px)',
        display: 'flex',
        flexDirection: 'column',
        fontFamily: "'JetBrains Mono', monospace",
        color: '#c8c8d8',
      }}
    >
      <SettingsTopBar />
      <div style={{ flex: 1, display: 'flex', minHeight: 0 }}>
        {loading && !loaded ? (
          <div style={{ flex: 1, padding: 24, color: '#666680' }}>Loading config…</div>
        ) : (
          <>
            <SettingsSidebar layout={layout} viewportHeight={viewport.h} />
            <SettingsMain layout={layout} />
          </>
        )}
      </div>
      <SettingsStatusBar />
      <YamlModal />
    </div>
  );
}
