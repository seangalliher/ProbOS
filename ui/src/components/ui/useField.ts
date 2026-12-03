import { useId } from 'react';

export interface FieldA11y {
  labelId: string;
  descriptionId: string | undefined;
  errorId: string | undefined;
  /** Spread on an input, select or textarea, or on a single button control. */
  controlProps: { 'aria-labelledby': string; 'aria-describedby'?: string; 'aria-invalid'?: true };
  /** Spread on the container of a set of option buttons. */
  groupProps: { role: 'group'; 'aria-labelledby': string; 'aria-describedby'?: string };
}

/* AD-1202 1a: the ids and ARIA wiring that tie a control to its label,
 * description and error. The caller renders the label, description and error
 * elements with `labelId`, `descriptionId` and `errorId`.
 *
 * The label is linked with `aria-labelledby`, not by turning its element into a
 * `<label>`: no element and no pixel changes (a Settings field label is a
 * `div` today). */
export function useField(options: { hasDescription: boolean; hasError: boolean }): FieldA11y {
  const base = useId();
  const labelId = `${base}-label`;
  const descriptionId = options.hasDescription ? `${base}-description` : undefined;
  const errorId = options.hasError ? `${base}-error` : undefined;
  const describedBy = [descriptionId, errorId]
    .filter((id): id is string => id !== undefined)
    .join(' ');

  const controlProps: FieldA11y['controlProps'] = { 'aria-labelledby': labelId };
  const groupProps: FieldA11y['groupProps'] = { role: 'group', 'aria-labelledby': labelId };
  if (describedBy !== '') {
    controlProps['aria-describedby'] = describedBy;
    groupProps['aria-describedby'] = describedBy;
  }
  if (options.hasError) controlProps['aria-invalid'] = true;

  return { labelId, descriptionId, errorId, controlProps, groupProps };
}
