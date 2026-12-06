/* View Switcher — top-left tab switcher for main viewer mode (AD-325) */

import { useEffect } from 'react';
import { useStore } from '../store/useStore';
import { Button } from './ui/Button';

export function useStageFallback(): void {
  const mainViewer = useStore(s => s.mainViewer);
  const hasBuilds = useStore(s => (s.missionControlTasks?.length ?? 0) > 0);

  // If the Kanban tab is hidden out from under the viewer, fall back to WORK. The band and a mounted switcher can both run
  // this in one commit: the second finds the first's write in the live store and writes nothing.
  useEffect(() => {
    if (mainViewer !== 'kanban' || hasBuilds) return;
    const live = useStore.getState();
    if (live.mainViewer === 'kanban' && (live.missionControlTasks?.length ?? 0) === 0) {
      useStore.setState({ mainViewer: 'work' });
    }
  }, [mainViewer, hasBuilds]);
}

export function ViewSwitcher({ placement = 'fixed', onSelect }: { placement?: 'fixed' | 'inline' | 'list'; onSelect?: () => void } = {}) {
  const mainViewer = useStore(s => s.mainViewer);
  // KANBAN (Mission Control) only surfaces the build/design pipeline. Hide it
  // when there are no active builds so it isn't a confusing empty board next to
  // the crew WORK board (HXI progressive-disclosure, AD-325).
  const buildCount = useStore(s => s.missionControlTasks?.length ?? 0);
  const hasBuilds = buildCount > 0;

  useStageFallback();

  if (mainViewer === 'canvas') return null;

  const tabs: { key: 'canvas' | 'kanban' | 'system' | 'work' | 'bills'; label: string }[] = [
    { key: 'canvas', label: 'CANVAS' },
    ...(hasBuilds ? [{ key: 'kanban' as const, label: 'KANBAN' }] : []),
    { key: 'system', label: 'SYSTEM' },
    { key: 'work', label: 'WORK' },
    { key: 'bills', label: 'BILLS' },
  ];

  // AD-1308 S2b: the band lays the tabs out in flow; the default keeps the old fixed root byte for byte.
  const rootStyle: React.CSSProperties = placement === 'fixed'
    ? { position: 'fixed', top: 12, left: 12, zIndex: 25, display: 'flex', gap: 4, pointerEvents: 'auto' }
    : { display: 'flex', gap: 4, pointerEvents: 'auto', ...(placement === 'list' ? { flexDirection: 'column' } : undefined) };

  return (
    <div style={rootStyle}>
      {tabs.map(tab => (
        <Button
          key={tab.key}
          aria-pressed={mainViewer === tab.key}
          onClick={() => { useStore.setState({ mainViewer: tab.key }); onSelect?.(); }}
          style={{
            padding: '3px 8px',
            borderRadius: 4,
            fontSize: 9,
            fontWeight: 600,
            letterSpacing: 1,
            // Button's reset left-aligns; the raw button this replaced centred its label.
            textAlign: 'center',
            cursor: 'pointer',
            fontFamily: "'JetBrains Mono', monospace",
            background: mainViewer === tab.key ? 'rgba(240,176,96,0.15)' : 'rgba(10,10,18,0.6)',
            border: `1px solid ${mainViewer === tab.key ? 'rgba(240,176,96,0.4)' : 'rgba(255,255,255,0.15)'}`,
            color: mainViewer === tab.key ? '#f0b060' : '#888',
          }}
        >
          {tab.label}
        </Button>
      ))}
    </div>
  );
}
