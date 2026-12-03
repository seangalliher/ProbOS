import { Button, type ButtonProps } from './Button';

type ToggleName =
  | { 'aria-labelledby': string; 'aria-label'?: undefined }
  | { 'aria-label': string; 'aria-labelledby'?: undefined };

export type ToggleProps = Omit<ButtonProps,
  'role' | 'aria-checked' | 'aria-pressed' | 'aria-label' | 'aria-labelledby' | 'onClick' | 'onChange' | 'value' | 'type'>
  & ToggleName & { checked: boolean; onCheckedChange: (next: boolean) => void };

/* AD-1202 1b: an on/off switch (WAI-ARIA APG switch): a `Button` with
 * `role="switch"` and `aria-checked`. Its name is required by type, from
 * `aria-labelledby` (a `useField` spread) or `aria-label`, never both, and should
 * not change with the state. Native Enter and Space toggle. No wrapper and no
 * visual of its own: the caller's style and children are rendered as given.
 * `aria-pressed` is cleared after the spread because omitting it from the props
 * type does not stop a caller from passing it. */
export function Toggle({ checked, onCheckedChange, ...rest }: ToggleProps): React.JSX.Element {
  return <Button {...rest} role="switch" aria-checked={checked} aria-pressed={undefined} onClick={() => onCheckedChange(!checked)} />;
}
