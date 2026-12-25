/* AD-945: Environment station config — the four environment/sensory toggles
 * (ambient sound / voice output / wake-word / visual legend) relocated out of
 * DecisionSurface's bottom-right cluster into the Ship's-Computer command layer
 * (Bridge → Engineering → Environment). This is a RELOCATION: the same store
 * actions fire with the same side effects; the audio / VAD / wake-word / legend
 * engines are untouched. The wake-word single-owner lifecycle stays in
 * IntentSurface.tsx (AD-705) — this toggle only flips wakeWordEnabled. Stroke-SVG
 * glyphs only, no emoji (HXI Principle #3). */

import { useState, useEffect, useId, useMemo, useSyncExternalStore } from 'react';
import { useStore } from '../../store/useStore';
import { soundEngine } from '../../audio/soundEngine';
import { getAvailableVoices, setPreferredVoiceName, getCurrentVoiceName, speakResponse } from '../../audio/voice';
import {
  getSpeechMicStatus, listSpeechMics, loadSpeechMicChoice, requestSpeechMicReopen, saveSpeechMicChoice,
  speechMicFieldDescription, speechMicStatusText, subscribeSpeechMicStatus, type SpeechMicDevice,
} from '../../audio/speechMicDevice';
import { getShowSpeechMicLabel, setShowSpeechMicLabel, subscribeShowSpeechMicLabel } from '../perception/speechMicLabel';
import { Button } from '../ui/Button';
import { Field, FIELD_SELECT_STYLE } from '../ui/Field';
import { Range } from '../ui/Range';
import { Select } from '../ui/Select';
import { size } from '../ui/tokens';
import { Toggle } from '../ui/Toggle';
import { useField } from '../ui/useField';

export function BridgeEnvironment() {
  const showLegend = useStore((s) => s.showLegend);
  const setShowLegend = useStore((s) => s.setShowLegend);
  const soundEnabled = useStore((s) => s.soundEnabled);
  const setSoundEnabled = useStore((s) => s.setSoundEnabled);
  const voiceEnabled = useStore((s) => s.voiceEnabled);
  const setVoiceEnabled = useStore((s) => s.setVoiceEnabled);
  // AD-705: always-on wake-word voice loop opt-in.
  const wakeWordEnabled = useStore((s) => s.wakeWordEnabled);
  const setWakeWordEnabled = useStore((s) => s.setWakeWordEnabled);

  const [volume, setVolume] = useState(soundEngine.volume);
  const [voices, setVoices] = useState(() => getAvailableVoices());
  const [voiceName, setVoiceName] = useState(() => getCurrentVoiceName());

  const envLabelId = useId();
  const sound = useField({ hasDescription: false, hasError: false });
  const voiceOut = useField({ hasDescription: false, hasError: false });
  const wake = useField({ hasDescription: false, hasError: false });
  const legend = useField({ hasDescription: false, hasError: false });
  // AD-1435 (#2260): whether the corner shows the speech microphone's status line.
  const micLabel = useField({ hasDescription: false, hasError: false });
  const micLabelShown = useSyncExternalStore(subscribeShowSpeechMicLabel, getShowSpeechMicLabel);

  useEffect(() => {
    if (!('speechSynthesis' in window)) return;
    const refresh = () => {
      setVoices(getAvailableVoices());
      setVoiceName(getCurrentVoiceName());
    };
    window.speechSynthesis.addEventListener('voiceschanged', refresh);
    return () => window.speechSynthesis.removeEventListener('voiceschanged', refresh);
  }, []);

  const noVoices = voices.length === 0;
  // BF-1022 (#1955): the speech microphone, chosen per browser.
  const micStatus = useSyncExternalStore(subscribeSpeechMicStatus, getSpeechMicStatus);
  const [micChoice, setMicChoice] = useState(() => loadSpeechMicChoice());
  const [mics, setMics] = useState<{ devices: SpeechMicDevice[]; named: boolean }>({ devices: [], named: true });
  useEffect(() => {
    let live = true;
    const refresh = (): void => {
      void listSpeechMics().then((list) => { if (live) setMics(list); });
    };
    refresh();
    const md = (globalThis as any).navigator?.mediaDevices;
    if (md && typeof md.addEventListener === 'function') md.addEventListener('devicechange', refresh);
    return () => {
      live = false;
      if (md && typeof md.removeEventListener === 'function') md.removeEventListener('devicechange', refresh);
    };
  }, [micStatus.state]); // re-list on each state change: names appear once the microphone is allowed
  const micOptions = useMemo(() => {
    const options = [{ value: '', label: 'System default' }, ...mics.devices.map((d) => ({ value: d.deviceId, label: d.label }))];
    if (micChoice !== null && !mics.devices.some((d) => d.deviceId === micChoice.deviceId)) {
      options.push({ value: micChoice.deviceId, label: mics.named ? `${micChoice.label} (not connected)` : micChoice.label });
    }
    return options;
  }, [mics, micChoice]);
  // The browser's voice for browser speech (findPreferredVoice). Server voices (Piper, Kokoro) are chosen per crew member in the profile (AD-738f S2 D9).
  const voiceOptions = useMemo(() => {
    if (noVoices) return [{ value: '', label: 'No browser voices' }];
    const options = voices.map((v) => ({
      value: v.name,
      label: v.name.replace(/ - English.*$/, '')
        + (v.name.includes('Online (Natural)') ? ' (natural)' : v.name.includes('Online') ? ' (online)' : ''),
    }));
    if (voiceName !== 'Default' && !options.some((o) => o.value === voiceName)) {
      options.unshift({ value: voiceName, label: voiceName });
    }
    return options;
  }, [noVoices, voices, voiceName]);
  const pct = Math.round(volume * 100);

  const btnStyle = (active: boolean) => ({
    background: active ? 'rgba(240, 176, 96, 0.15)' : 'rgba(128, 128, 160, 0.1)',
    border: '1px solid rgba(128, 128, 160, 0.2)',
    borderRadius: 4, padding: '2px 8px', cursor: 'pointer',
    color: active ? '#f0b060' : '#8888a0', fontSize: 11, fontFamily: 'monospace',
  } as const);

  const sectionStyle = {
    marginBottom: 16,
    padding: '12px',
    background: 'rgba(255,255,255,0.02)',
    borderRadius: 6,
    border: '1px solid rgba(255,255,255,0.04)',
  } as const;

  const labelStyle = {
    fontSize: 10, letterSpacing: 1, fontWeight: 700 as const,
    color: '#8888a0', textTransform: 'uppercase' as const,
    marginBottom: 8, display: 'block' as const,
  } as const;

  const rowStyle = {
    display: 'flex', alignItems: 'center', gap: 10, marginBottom: 8,
  } as const;

  const rowLabelStyle = {
    fontSize: 12, color: '#c0bab0', fontFamily: "'Inter', sans-serif",
  } as const;

  return (
    <div style={{ padding: '8px 0' }}>
      <span id={envLabelId} style={labelStyle}>Environment</span>
      <div role="group" aria-labelledby={envLabelId} style={sectionStyle}>
        {/* Sound toggle */}
        <div style={rowStyle}>
          <Toggle
            {...sound.controlProps}
            checked={soundEnabled}
            onCheckedChange={setSoundEnabled}
            style={btnStyle(soundEnabled)}
            title={soundEnabled ? 'Mute ambient sounds' : 'Enable ambient sounds'}
          >
            {soundEnabled ? (
              <svg width="14" height="14" viewBox="0 0 16 16" fill="none" stroke="#ffcc66" strokeWidth="2" strokeLinecap="round" style={{ filter: 'drop-shadow(0 0 4px #ffcc66) drop-shadow(0 0 8px rgba(255, 204, 102, 0.5))' }}>
                <path d="M2 6v4l3 3h1V3H5L2 6z" />
                <path d="M9 5.5c.7.7 1 1.5 1 2.5s-.3 1.8-1 2.5" />
                <path d="M11 3.5c1.2 1.2 2 2.7 2 4.5s-.8 3.3-2 4.5" />
              </svg>
            ) : (
              <svg width="14" height="14" viewBox="0 0 16 16" fill="none" stroke="#8888aa" strokeWidth="2" strokeLinecap="round" style={{ filter: 'drop-shadow(0 0 2px rgba(136, 136, 170, 0.3))' }}>
                <path d="M2 6v4l3 3h1V3H5L2 6z" />
                <path d="M14 5l-5 6" />
              </svg>
            )}
          </Toggle>
          <span id={sound.labelId} style={rowLabelStyle}>Ambient sound</span>
        </div>

        <Field label="Ambient volume" style={{ marginBottom: 8 }}>
          {(volumeControl) => (
            <div style={{ display: 'flex', alignItems: 'center', gap: 8 }}>
              <Range {...volumeControl}
                min={0} max={1} step={0.05}
                value={volume}
                aria-valuetext={`${pct}%`}
                onChange={(e) => {
                  const v = parseFloat(e.target.value);
                  setVolume(v);
                  soundEngine.setVolume(v);
                }}
                style={{
                  flex: 1, maxWidth: 240, height: size.minTarget,
                  margin: 0, cursor: 'pointer', accentColor: '#f0b060',
                }}
              />
              <span aria-hidden="true" style={rowLabelStyle}>{pct}%</span>
            </div>
          )}
        </Field>

        {/* Voice output toggle */}
        <div style={rowStyle}>
          <Toggle
            {...voiceOut.controlProps}
            checked={voiceEnabled}
            onCheckedChange={setVoiceEnabled}
            style={btnStyle(voiceEnabled)}
            title={voiceEnabled ? 'Disable voice' : 'Enable voice output'}
          >
            <svg width="14" height="14" viewBox="0 0 16 16" fill="none" stroke={voiceEnabled ? '#ffcc66' : '#8888aa'} strokeWidth="2" strokeLinecap="round" style={{ filter: voiceEnabled ? 'drop-shadow(0 0 4px #ffcc66) drop-shadow(0 0 8px rgba(255, 204, 102, 0.5))' : 'drop-shadow(0 0 2px rgba(136, 136, 170, 0.3))' }}>
              <line x1="4" y1="5" x2="4" y2="11" />
              <line x1="8" y1="3" x2="8" y2="13" />
              <line x1="12" y1="6" x2="12" y2="10" />
            </svg>
          </Toggle>
          <span id={voiceOut.labelId} style={rowLabelStyle}>Voice output</span>
        </div>

        <Field label="Voice" description="Used for browser speech." style={{ marginBottom: 8 }}>
          {(voiceControl) => (
            <Select {...voiceControl}
              value={noVoices ? '' : voiceName}
              disabled={noVoices}
              onChange={(e) => {
                const name = e.target.value;
                setPreferredVoiceName(name);
                setVoiceName(name);
                if (voiceEnabled) {
                  speakResponse('Voice selected');
                }
              }}
              style={FIELD_SELECT_STYLE}
            >
              {voiceOptions.map((option) => (
                <option key={option.value} value={option.value}>{option.label}</option>
              ))}
            </Select>
          )}
        </Field>

        {/* BF-1022 (#1955): the speech microphone for this browser. "System default" follows the OS. The
            picker never calls getUserMedia; Reopen is never natively disabled (pending while opening). */}
        <Field
          label="Speech microphone"
          description={speechMicFieldDescription(micStatus, mics.named)}
          error={speechMicStatusText(micStatus) ?? undefined}
          style={{ marginBottom: 8 }}
        >
          {(micControl) => (
            <div style={{ display: 'flex', alignItems: 'center', gap: 8 }}>
              <Select {...micControl}
                value={micChoice?.deviceId ?? ''}
                onChange={(e) => {
                  const id = e.target.value;
                  const device = mics.devices.find((d) => d.deviceId === id);
                  const choice = id === '' ? null : { deviceId: id, label: device?.label ?? micChoice?.label ?? '' };
                  saveSpeechMicChoice(choice);
                  setMicChoice(choice);
                  requestSpeechMicReopen(); // the choice applies now
                }}
                style={FIELD_SELECT_STYLE}
              >
                {micOptions.map((option) => (
                  <option key={option.value} value={option.value}>{option.label}</option>
                ))}
              </Select>
              {micStatus.state !== 'off' && (
                <Button
                  pending={micStatus.state === 'opening'}
                  onClick={() => { requestSpeechMicReopen(); }}
                  style={btnStyle(false)}
                >
                  Reopen microphone
                </Button>
              )}
            </div>
          )}
        </Field>

        {/* AD-1435 (#2260): the label only. Speech detection does not read this switch. */}
        <div style={rowStyle}>
          <Toggle
            {...micLabel.controlProps}
            checked={micLabelShown}
            onCheckedChange={setShowSpeechMicLabel}
            style={btnStyle(micLabelShown)}
            title={micLabelShown ? 'Hide the speech mic status (does not change speech detection)' : 'Show the speech mic status (does not change speech detection)'}
          >
            <svg width="14" height="14" viewBox="0 0 16 16" fill="none" stroke={micLabelShown ? '#ffcc66' : '#8888aa'} strokeWidth="1.5" strokeLinecap="round">
              <rect x="6" y="2" width="4" height="7" rx="2" />
              <path d="M4 8a4 4 0 0 0 8 0" />
              <path d="M8 12v2" />
              {!micLabelShown && <path d="M3 3l10 10" />}
            </svg>
          </Toggle>
          <span id={micLabel.labelId} style={rowLabelStyle}>Show speech mic status</span>
        </div>

        {/* AD-705: wake-word loop toggle. Default OFF — Captain explicitly
            opts in. Stroke-only inline SVG; no emoji (HXI Principle #3). */}
        <div style={rowStyle}>
          <Toggle
            {...wake.controlProps}
            data-testid="wake-word-toggle"
            checked={wakeWordEnabled}
            onCheckedChange={setWakeWordEnabled}
            style={btnStyle(wakeWordEnabled)}
            title={wakeWordEnabled ? 'Disable wake-word listening' : 'Enable wake-word listening ("Computer\u2026")'}
          >
            <svg
              width="14"
              height="14"
              viewBox="0 0 16 16"
              fill="none"
              stroke={wakeWordEnabled ? '#ffcc66' : '#8888aa'}
              strokeWidth="1.5"
              strokeLinecap="round"
              style={{
                filter: wakeWordEnabled
                  ? 'drop-shadow(0 0 4px #ffcc66) drop-shadow(0 0 8px rgba(255, 204, 102, 0.5))'
                  : 'drop-shadow(0 0 2px rgba(136, 136, 170, 0.3))',
              }}
            >
              {/* Concentric arcs evoke a radio wave / wake signal. */}
              <circle cx="8" cy="8" r="2" />
              <path d="M4 8 a4 4 0 0 1 8 0" />
              <path d="M2 8 a6 6 0 0 1 12 0" strokeOpacity="0.6" />
            </svg>
          </Toggle>
          <span id={wake.labelId} style={rowLabelStyle}>Wake-word</span>
        </div>

        {/* Legend toggle */}
        <div style={{ ...rowStyle, marginBottom: 0 }}>
          <Toggle
            {...legend.controlProps}
            checked={showLegend}
            onCheckedChange={setShowLegend}
            style={btnStyle(showLegend)}
            title="Toggle visual legend"
          >
            <svg width="14" height="14" viewBox="0 0 16 16" fill="none" strokeWidth="2" style={{ filter: showLegend ? 'drop-shadow(0 0 4px #ffcc66) drop-shadow(0 0 8px rgba(255, 204, 102, 0.5))' : 'drop-shadow(0 0 2px rgba(136, 136, 170, 0.3))' }}>
              <circle cx="8" cy="8" r="5" stroke={showLegend ? '#ffcc66' : '#8888aa'} />
              <circle cx="8" cy="8" r="1.5" fill={showLegend ? '#ffcc66' : '#8888aa'} />
            </svg>
          </Toggle>
          <span id={legend.labelId} style={rowLabelStyle}>Visual legend</span>
        </div>
      </div>
    </div>
  );
}
