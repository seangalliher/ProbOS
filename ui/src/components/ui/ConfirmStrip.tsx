import { useLayoutEffect, useRef } from 'react';

import { Button } from './Button';

export interface ConfirmStripProps {
  testId: string; message: string; cancelLabel: string; confirmLabel: string;
  onCancel: () => void; onConfirm: () => void;
  /** AD-1312 S4: details between the message and the buttons. */
  children?: React.ReactNode;
  /** AD-1312 S4: undefined renders no status region; null renders an empty one, so a later outcome is announced. */
  status?: string | null;
  /** AD-1312 S4: a confirm in flight. Both buttons stay focusable, are announced busy and do nothing. */
  pending?: boolean;
  /** AD-1312 S4: Confirm cannot run (a stale draft). It stays focusable and is never natively disabled. */
  confirmDisabled?: boolean;
  /** AD-1312 S4: default true. False leaves focus where it is (a slider that opened the strip). */
  focusCancelOnMount?: boolean;
  cancelRef?: React.RefObject<HTMLButtonElement | null>;
}

const STRIP_STYLE: React.CSSProperties = {
  display: 'flex', flexWrap: 'wrap', alignItems: 'center', gap: 8, padding: '6px 14px', fontSize: 11, color: '#e08040',
  borderBottom: '1px solid rgba(240,176,96,0.15)', background: 'rgba(10,10,18,0.85)',
};
const STRIP_BUTTON: React.CSSProperties = {
  padding: '4px 10px', fontSize: 10, letterSpacing: 1, border: '1px solid rgba(240,176,96,0.4)', borderRadius: 3, textAlign: 'center',
};

/* AD-1312 S3 (S3-D8, S3-D12), promoted by S4 (S4-D2): an inline confirmation, not a modal. Cancel takes focus when it
 * appears unless the caller says otherwise; Escape inside it is Cancel, never while pending. The caller moves focus before it unmounts. */
export function ConfirmStrip({
  testId, message, cancelLabel, confirmLabel, onCancel, onConfirm, children, status, pending = false,
  confirmDisabled = false, focusCancelOnMount = true, cancelRef,
}: ConfirmStripProps): React.JSX.Element {
  const ownCancelRef = useRef<HTMLButtonElement>(null);
  const cancel = cancelRef ?? ownCancelRef;
  useLayoutEffect(() => { if (focusCancelOnMount) cancel.current?.focus(); }, []);
  const onKeyDown = (event: React.KeyboardEvent<HTMLDivElement>): void => {
    if (event.key !== 'Escape') return;
    event.preventDefault();
    if (!pending) onCancel();
  };
  const confirm = (): void => { if (!confirmDisabled) onConfirm(); };
  return (
    <div role="group" aria-label={message} data-testid={testId} onKeyDown={onKeyDown} style={STRIP_STYLE}>
      <span>{message}</span>
      {children}
      {status !== undefined && <span role="status">{status ?? ''}</span>}
      <Button ref={cancel} data-testid={`${testId}-cancel`} pending={pending} onClick={onCancel} style={STRIP_BUTTON}>{cancelLabel}</Button>
      <Button data-testid={`${testId}-confirm`} pending={pending} aria-disabled={confirmDisabled || undefined} onClick={confirm} style={STRIP_BUTTON}>{confirmLabel}</Button>
    </div>
  );
}
