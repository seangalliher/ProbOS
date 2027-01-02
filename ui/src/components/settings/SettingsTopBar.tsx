/* AD-741 — Top bar (DISCARD, APPLY, VIEW YAML) + status bar + YAML modal. */

import { useLayoutEffect, useRef } from 'react';

import { useSettingsStore } from '../../store/useSettingsStore';
import { useCameraStore } from '../../store/useCameraStore';
import { Button } from '../ui/Button';
import { IconButton } from '../ui/IconButton';
import { useFocusReturnOnClose } from '../ui/overlay';

const STROKE_AMBER = '#f0b060';
const STROKE_DIM = '#666680';
const STROKE_ENGINEERING = '#e08040';

export interface SettingsTopBarProps {
  closeRef: React.Ref<HTMLButtonElement>;
  focusSinkRef: React.RefObject<HTMLElement | null>;
  onRequestClose: () => void;
}

export function SettingsTopBar({ closeRef, focusSinkRef, onRequestClose }: SettingsTopBarProps) {
  const draftCount = useSettingsStore(s => s.draftCount);
  const discardDraft = useSettingsStore(s => s.discardDraft);
  const applyDraft = useSettingsStore(s => s.applyDraft);
  const applying = useSettingsStore(s => s.applying);
  const openYaml = useSettingsStore(s => s.openYaml);
  const applyStatus = useSettingsStore(s => s.applyStatus);
  const cameraActive = useCameraStore(s => s.active);
  const dirty = draftCount > 0;
  const applyRef = useRef<HTMLButtonElement>(null);
  // AD-1312 S3 (S3-D14): DISCARD and a saved APPLY disable the focused button, which drops focus to the page (Button.tsx:53-56).
  const discard = (): void => { focusSinkRef.current?.focus(); discardDraft(); };
  const apply = async (): Promise<void> => {
    await applyDraft();
    const active = document.activeElement;
    const dropped = active === null || active === document.body || active === applyRef.current;
    if (useSettingsStore.getState().draftCount === 0 && dropped) focusSinkRef.current?.focus();
  };

  return (
    <div
      style={{
        display: 'flex',
        flexWrap: 'wrap',
        alignItems: 'center',
        gap: 10,
        rowGap: 6,
        padding: '8px 14px',
        // BF-300: reserve space on the right for the persistent CAMERA LIVE
        // indicator (position:fixed, top:8, right:8, ~170px wide) so it does
        // not occlude the close (×) button or APPLY/DISCARD.
        paddingRight: cameraActive ? 190 : 14,
        borderBottom: '1px solid rgba(240,176,96,0.15)',
        background: 'rgba(10,10,18,0.7)',
      }}
    >
      <span
        style={{
          color: '#e0c090',
          fontSize: 11,
          fontWeight: 700,
          letterSpacing: 2,
        }}
      >
        SETTINGS
      </span>
      <div style={{ flex: 1 }} />
      <Button
        onClick={openYaml}
        data-testid="settings-topbar-view-yaml"
        style={{
          background: 'transparent',
          border: `1px solid ${STROKE_DIM}`,
          color: '#a0a0b0',
          padding: '4px 10px',
          fontSize: 10,
          letterSpacing: 1,
          cursor: 'pointer',
          borderRadius: 3,
          whiteSpace: 'nowrap',
          textAlign: 'center',
        }}
      >
        VIEW YAML
      </Button>
      <Button
        onClick={discard}
        disabled={!dirty}
        data-testid="settings-topbar-discard"
        style={{
          background: 'transparent',
          border: `1px solid ${dirty ? STROKE_ENGINEERING : 'rgba(102,102,128,0.4)'}`,
          color: dirty ? STROKE_ENGINEERING : 'rgba(102,102,128,0.5)',
          padding: '4px 10px',
          fontSize: 10,
          letterSpacing: 1,
          cursor: dirty ? 'pointer' : 'default',
          borderRadius: 3,
          whiteSpace: 'nowrap',
          textAlign: 'center',
        }}
      >
        DISCARD
      </Button>
      <Button
        ref={applyRef}
        onClick={() => { void apply(); }}
        disabled={!dirty && !applying}
        pending={applying}
        data-testid="settings-topbar-apply"
        style={{
          background: dirty ? 'rgba(240,176,96,0.15)' : 'transparent',
          border: `1px solid ${dirty ? STROKE_AMBER : 'rgba(102,102,128,0.4)'}`,
          color: dirty ? STROKE_AMBER : 'rgba(102,102,128,0.5)',
          padding: '4px 12px',
          fontSize: 10,
          fontWeight: 700,
          letterSpacing: 1,
          cursor: dirty ? 'pointer' : 'default',
          borderRadius: 3,
          whiteSpace: 'nowrap',
          textAlign: 'center',
        }}
      >
        APPLY ↵
      </Button>
      <IconButton
        ref={closeRef}
        label="Close settings"
        data-testid="settings-topbar-close"
        onClick={onRequestClose}
        style={{
          background: 'transparent',
          border: 'none',
          color: STROKE_DIM,
          fontSize: 18,
          cursor: 'pointer',
          padding: '0 6px',
          textAlign: 'center',
        }}
      >
        ×
      </IconButton>
      {applyStatus === 'restart_required' && (
        <span
          data-testid="settings-restart-banner"
          style={{
            color: STROKE_ENGINEERING,
            fontSize: 10,
            letterSpacing: 1,
            marginLeft: 8,
            display: 'inline-flex',
            alignItems: 'center',
            gap: 6,
          }}
        >
          <svg
            width="11"
            height="11"
            viewBox="0 0 16 16"
            fill="none"
            stroke="currentColor"
            strokeWidth={1.5}
            strokeLinecap="round"
            strokeLinejoin="round"
            aria-hidden="true"
          >
            <path d="M8 2 L15 14 L1 14 Z" />
            <line x1="8" y1="6" x2="8" y2="10" />
            <line x1="8" y1="12" x2="8" y2="12.5" />
          </svg>
          PROBOS RESTART REQUIRED
        </span>
      )}
    </div>
  );
}

export function SettingsStatusBar() {
  const snapshot = useSettingsStore(s => s.snapshot);
  const draftCount = useSettingsStore(s => s.draftCount);
  const applyStatus = useSettingsStore(s => s.applyStatus);
  const applyMessage = useSettingsStore(s => s.applyMessage);
  const applying = useSettingsStore(s => s.applying);
  // BF-1241 (#2034 F326): an APPLY starts with a draft, and its save empties the draft only as it ends. So an empty draft
  // that is drawn while one runs was discarded.
  const running = draftCount === 0 ? 'APPLY in progress… Discarding does not stop it.' : 'APPLY in progress…';
  const message = applying ? running : applyMessage;

  if (!snapshot) return null;
  const inSync = draftCount === 0 && applyStatus !== 'rejected';

  return (
    <div
      style={{
        display: 'flex',
        alignItems: 'center',
        gap: 12,
        padding: '4px 14px',
        borderTop: '1px solid rgba(240,176,96,0.10)',
        background: 'rgba(10,10,18,0.6)',
        fontSize: 9,
        letterSpacing: 0.5,
        color: STROKE_DIM,
        fontFamily: "'JetBrains Mono', monospace",
      }}
    >
      <span style={{ color: inSync ? STROKE_AMBER : STROKE_ENGINEERING }}>●</span>
      <span>config {snapshot.config_path || '(in-memory)'}</span>
      <span style={{ color: inSync ? '#7fa070' : STROKE_ENGINEERING }}>
        {inSync ? 'in sync' : `unsynced (${draftCount} drafts)`}
      </span>
      {message && (
        <span data-testid="settings-status-message" style={{ color: STROKE_ENGINEERING }}>
          {message}
        </span>
      )}
    </div>
  );
}

export function YamlModal() {
  const yamlOpen = useSettingsStore(s => s.yamlOpen);
  const yamlText = useSettingsStore(s => s.yamlText);
  const yamlLoading = useSettingsStore(s => s.yamlLoading);
  const closeYaml = useSettingsStore(s => s.closeYaml);
  const closeYamlRef = useRef<HTMLButtonElement>(null);
  const openerRef = useRef<HTMLElement | null>(null);
  useLayoutEffect(() => {
    if (!yamlOpen) return;
    const active = document.activeElement;
    openerRef.current = active instanceof HTMLElement && active !== document.body ? active : null;
    closeYamlRef.current?.focus();
  }, [yamlOpen]);
  useFocusReturnOnClose(yamlOpen, () => openerRef.current);

  if (!yamlOpen) return null;
  const onYamlKeyDown = (event: React.KeyboardEvent<HTMLDivElement>): void => {
    if (event.key !== 'Escape') return;
    event.preventDefault();
    closeYaml();
  };
  return (
    <div
      data-testid="settings-yaml-modal"
      onKeyDown={onYamlKeyDown}
      style={{
        position: 'absolute',
        inset: 0,
        background: 'rgba(0,0,0,0.7)',
        zIndex: 5,
        display: 'flex',
        alignItems: 'center',
        justifyContent: 'center',
      }}
    >
      <div
        style={{
          width: '80%',
          maxWidth: 800,
          maxHeight: '80%',
          background: '#0a0a12',
          border: `1px solid ${STROKE_AMBER}`,
          padding: 16,
          display: 'flex',
          flexDirection: 'column',
        }}
      >
        <div
          style={{
            display: 'flex',
            justifyContent: 'space-between',
            alignItems: 'center',
            marginBottom: 8,
          }}
        >
          <span style={{ color: STROKE_AMBER, fontSize: 11, letterSpacing: 2 }}>SYSTEM.YAML</span>
          <IconButton
            ref={closeYamlRef}
            label="Close YAML"
            data-testid="settings-yaml-close"
            onClick={closeYaml}
            style={{
              background: 'transparent',
              border: 'none',
              color: STROKE_DIM,
              fontSize: 18,
              cursor: 'pointer',
              textAlign: 'center',
            }}
          >
            ×
          </IconButton>
        </div>
        <pre
          data-testid="settings-yaml-pre"
          style={{
            margin: 0,
            flex: 1,
            overflow: 'auto',
            background: 'rgba(20,20,32,0.6)',
            color: '#c8c8d8',
            padding: 12,
            fontSize: 10,
            fontFamily: "'JetBrains Mono', monospace",
            lineHeight: 1.5,
          }}
        >
          {yamlLoading ? 'Loading…' : yamlText}
        </pre>
        <div style={{ color: STROKE_DIM, fontSize: 9, marginTop: 6 }}>
          Read-only in v1. Direct editing arrives in AD-741-6. Comments and key
          ordering are NOT preserved on round-trip; the file is auto-stamped
          “# Edited via HXI” on APPLY.
        </div>
      </div>
    </div>
  );
}
