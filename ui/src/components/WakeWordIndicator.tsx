/* AD-705 (reframed): Wake-word listening indicator (HXI Design Principle #4).
 *
 * Each visual state maps to a system state. Captain MUST never be
 * uncertain about whether the mic is hot.
 *
 *   off              → dim dot, no glow, no animation        (mic cold)
 *   armed            → amber stroke, low glow, slow breathing (mic listening)
 *   capturing        → amber stroke, high glow, fast pulse    (mic capturing)
 *   fallback-armed, fallback-capturing → same visual as armed/capturing, plus a label that the
 *                      wake word runs on the browser's speech recognition (BF-1104; fallback-parked shows it too).
 *   off with a reason → dim dot and the label "Voice unavailable: <reason>".
 *   parked, fallback-parked → dim dot, no glow, no animation, and the label
 *                      "Wake word paused: <holder> has the microphone." (BF-1099)
 *   The labels stack in one right-aligned column beside the dot, at most 360 px wide (BF-1104).
 *
 * Inline SVG only. No emoji. No Material icons. HXI Design Principle #3.
 */

import type * as React from 'react';
import { useEffect, useState } from 'react';
import {
  getWakeWordState,
  onWakeWordState,
  type WakeFallbackReason,
  type WakeWordState,
  type WakeWordStateDetail,
} from '../audio/wakeWord';

const _AMBER = '#f0b060';
const _DIM = '#666680';
const _LABEL = '#aaaabb';

const _REASON_LABEL: Record<WakeFallbackReason, string> = {
  // BF-1104 (#2034 F261): the loop runs, on the browser's recognizer; the in-browser detector does not.
  onnx_load_failed: 'offline detector not running',
  mic_permission_denied: 'Microphone permission denied',
  speech_recognition_unavailable: 'Speech recognition not supported',
  // BF-1104 (#2034 F262): the loop is off; a new start is the retry.
  recognition_start_failed: 'Speech recognition failed to start; switch wake-word listening off and on to retry',
};

/** BF-1095: a speech-arbiter holder as the HXI names it. BF-1099 moved it here from `IntentSurface.tsx`, so the main
 *  chat's pause notice and this indicator name a holder alike. */
export function micHolderLabel(holder: string): string {
  if (holder === 'conversation') return 'a conversation';
  if (holder === 'press_to_talk') return 'press-to-talk';
  return holder; // BF-1095: named as the arbiter knows it
}

export function WakeWordIndicator(): React.JSX.Element | null {
  const [state, setState] = useState<WakeWordState>(() => getWakeWordState());
  const [detail, setDetail] = useState<WakeWordStateDetail>({});

  useEffect(() => {
    const unsub = onWakeWordState((next, nextDetail) => {
      setState(next);
      setDetail(nextDetail ?? {});
    });
    return unsub;
  }, []);

  if (state === 'off' && !detail.fallbackReason) {
    return null;
  }

  const isCapturing =
    state === 'capturing' || state === 'fallback-capturing';
  const isArmed = state === 'armed' || state === 'fallback-armed';
  // BF-1099 (#2034 F255): parked under a holder above the wake word: dim, still, no outer ring, and labelled.
  const isParked = state === 'parked' || state === 'fallback-parked';
  // BF-1104 (#2034 F261): the loop works on the browser's recognizer (parked or not).
  const isFallback = state.startsWith('fallback-');

  const dotColor = isArmed || isCapturing ? _AMBER : _DIM;
  const glow = isCapturing
    ? `drop-shadow(0 0 6px ${_AMBER}) drop-shadow(0 0 12px rgba(240,176,96,0.5))`
    : isArmed
      ? `drop-shadow(0 0 3px ${_AMBER})`
      : 'none';

  // Motion = state. Fast pulse on capture; slow breathing on armed; static
  // on off. The animation name uses existing project keyframes if present;
  // otherwise the inline `style` falls through gracefully (motion may
  // appear as steady glow on browsers that lack the keyframe). Tier-2
  // log-and-degrade.
  const animation = isCapturing
    ? 'wake-pulse-fast 0.5s ease-in-out infinite'
    : isArmed
      ? 'wake-pulse-slow 2s ease-in-out infinite'
      : undefined;

  // BF-1104 (#2034 F261): in a fallback state the label says the browser's recognizer is in use and that some browsers
  // send what it hears, before the wake phrase too, to their vendor. An off state says why nothing listens.
  const label = !detail.fallbackReason
    ? null
    : isFallback
      ? `Wake word on browser speech recognition (${_REASON_LABEL[detail.fallbackReason]}); some browsers send all it hears to their vendor`
      : `Voice unavailable: ${_REASON_LABEL[detail.fallbackReason]}`;

  // BF-1099 (#2034 F255, F256): the holder that has the microphone, and whether a command was dropped at the park.
  const parkedLabel = isParked
    ? `Wake word paused: ${micHolderLabel(detail.heldBy ?? 'another holder')} has the microphone.`
      + (detail.commandDropped ? ' The command after the wake phrase was not sent.' : '')
    : null;

  const triggerLabel =
    isCapturing && detail.trigger ? `→ ${detail.trigger}` : null;

  return (
    <div
      data-testid="wake-word-indicator"
      data-state={state}
      data-fallback-reason={detail.fallbackReason ?? ''}
      style={{
        position: 'absolute',
        bottom: 44,
        right: 16,
        display: 'flex',
        alignItems: 'center',
        gap: 6,
        zIndex: 12,
        pointerEvents: 'none',
        fontFamily: 'monospace',
        fontSize: 11,
        color: _LABEL,
      }}
    >
      <svg
        width="16"
        height="16"
        viewBox="0 0 16 16"
        fill="none"
        stroke={dotColor}
        strokeWidth="1.5"
        strokeLinecap="round"
        style={{
          filter: glow,
          animation,
          flexShrink: 0, // BF-1104 (#2034 F261): the dot keeps its size beside a wrapped label
        }}
        aria-hidden="true"
      >
        <circle cx="8" cy="8" r="3" />
        {(isArmed || isCapturing) && (
          <circle cx="8" cy="8" r="6" strokeOpacity={0.4} />
        )}
      </svg>
      {/* BF-1104 (#2034 F261): the labels stack in one right-aligned column beside the dot, at most 360 px wide, so a
          long label wraps there instead of running across the middle of the screen. */}
      <div
        style={{
          display: 'flex',
          flexDirection: 'column',
          alignItems: 'flex-end',
          gap: 2,
          maxWidth: 360,
          textAlign: 'right',
        }}
      >
        {triggerLabel && (
          <span
            data-testid="wake-word-trigger-label"
            style={{ color: _AMBER, fontSize: 11 }}
          >
            {triggerLabel}
          </span>
        )}
        {label && (
          <span
            data-testid="wake-word-fallback-label"
            style={{ color: _LABEL, fontSize: 11 }}
          >
            {label}
          </span>
        )}
        {parkedLabel && (
          <span
            data-testid="wake-word-parked-label"
            role="status"
            style={{ color: _LABEL, fontSize: 11 }}
          >
            {parkedLabel}
          </span>
        )}
      </div>
      <style>{`
        @keyframes wake-pulse-fast {
          0%, 100% { opacity: 1; transform: scale(1); }
          50% { opacity: 0.6; transform: scale(1.18); }
        }
        @keyframes wake-pulse-slow {
          0%, 100% { opacity: 0.7; }
          50% { opacity: 1; }
        }
      `}</style>
    </div>
  );
}
