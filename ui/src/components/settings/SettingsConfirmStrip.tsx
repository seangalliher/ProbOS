import { useLayoutEffect, useRef } from 'react';

import { Button } from '../ui/Button';

export interface SettingsConfirmStripProps {
  testId: string; message: string; cancelLabel: string; confirmLabel: string;
  onCancel: () => void; onConfirm: () => void;
}

const STRIP_STYLE: React.CSSProperties = {
  display: 'flex', flexWrap: 'wrap', alignItems: 'center', gap: 8, padding: '6px 14px', fontSize: 11, color: '#e08040',
  borderBottom: '1px solid rgba(240,176,96,0.15)', background: 'rgba(10,10,18,0.85)',
};
const STRIP_BUTTON: React.CSSProperties = {
  padding: '4px 10px', fontSize: 10, letterSpacing: 1, border: '1px solid rgba(240,176,96,0.4)', borderRadius: 3, textAlign: 'center',
};

/* AD-1312 S3 (S3-D8, S3-D12): an inline confirmation inside Settings, not a modal. Cancel takes focus when it appears;
 * Escape inside it is Cancel. The caller moves focus before it unmounts. */
export function SettingsConfirmStrip({ testId, message, cancelLabel, confirmLabel, onCancel, onConfirm }: SettingsConfirmStripProps): React.JSX.Element {
  const cancelRef = useRef<HTMLButtonElement>(null);
  useLayoutEffect(() => { cancelRef.current?.focus(); }, []);
  const onKeyDown = (event: React.KeyboardEvent<HTMLDivElement>): void => {
    if (event.key !== 'Escape') return;
    event.preventDefault();
    onCancel();
  };
  return (
    <div role="group" aria-label={message} data-testid={testId} onKeyDown={onKeyDown} style={STRIP_STYLE}>
      <span>{message}</span>
      <Button ref={cancelRef} data-testid={`${testId}-cancel`} onClick={onCancel} style={STRIP_BUTTON}>{cancelLabel}</Button>
      <Button data-testid={`${testId}-confirm`} onClick={onConfirm} style={STRIP_BUTTON}>{confirmLabel}</Button>
    </div>
  );
}
