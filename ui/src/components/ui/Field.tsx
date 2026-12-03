import { useId } from 'react';

import { color, font, size } from './tokens';
import { useField, type FieldA11y } from './useField';

export type FieldControlProps = FieldA11y['controlProps'] & { id: string; 'data-hxi-focus': '' };

export interface FieldProps {
  label: string;
  description?: string;
  error?: string;
  /** Merged onto the container, after its own layout. */
  style?: React.CSSProperties;
  children: (control: FieldControlProps) => React.ReactNode;
}

export const FIELD_LABEL_STYLE: React.CSSProperties = {
  fontSize: 10, letterSpacing: 1, fontWeight: 700,
  textTransform: 'uppercase', color: color.label,
};

// BridgeCommunications.tsx's rank select, plus the 24 px target minimum.
export const FIELD_SELECT_STYLE: React.CSSProperties = {
  background: 'rgba(255,255,255,0.06)', border: '1px solid rgba(255,255,255,0.1)',
  borderRadius: 4, padding: '3px 8px', color: '#e0dcd4', fontSize: 11,
  fontFamily: font.mono,
  minHeight: size.minTarget,
};

const DESCRIPTION_STYLE: React.CSSProperties = { fontSize: 10, color: color.textFaint };
// BridgeCards.tsx's error colour; no token holds it.
const ERROR_STYLE: React.CSSProperties = { fontSize: 10, color: '#ff7777' };

/* AD-1202 1b: one labelled field, stacked in DOM order: label, control,
 * description, error. The label is a real `<label for>`, so a click on it
 * focuses the control; the control also names itself from the label and points
 * at the description and error through `useField`. The render prop hands the
 * control its id and ARIA wiring: spread them on the one input, select or
 * textarea. A row whose label sits beside the control keeps its layout and uses
 * `useField` directly. */
export function Field({ label, description, error, style, children }: FieldProps): React.JSX.Element {
  const hasDescription = Boolean(description);
  const hasError = Boolean(error);
  const field = useField({ hasDescription, hasError });
  const controlId = useId();
  const control: FieldControlProps = { ...field.controlProps, id: controlId, 'data-hxi-focus': '' };

  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: 4, minWidth: 0, ...style }}>
      <label id={field.labelId} htmlFor={controlId} style={FIELD_LABEL_STYLE}>{label}</label>
      {children(control)}
      {hasDescription && <div id={field.descriptionId} style={DESCRIPTION_STYLE}>{description}</div>}
      {hasError && <div id={field.errorId} style={ERROR_STYLE}>{error}</div>}
    </div>
  );
}
