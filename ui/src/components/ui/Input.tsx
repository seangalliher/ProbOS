import { size } from './tokens';

/** AD-1312 S3 (S3-D1): a field's name is required: a visible label by id, or an aria-label, never both. */
export type ControlName =
  | { 'aria-labelledby': string; 'aria-label'?: undefined }
  | { 'aria-label': string; 'aria-labelledby'?: undefined };

/** A default the caller may narrow (BridgeEnvironment's volume sets 240); the floors are not. */
export const FIELD_DEFAULTS: React.CSSProperties = { maxWidth: '100%' };

export type InputProps = Omit<React.ComponentPropsWithRef<'input'>, 'type' | 'aria-label' | 'aria-labelledby'>
  & ControlName & { type?: 'text' | 'number' | 'search' };

/* AD-1312 S3 (S3-D1, #1142 F36): the shared text, number and search field. Exactly one <input>, no wrapper.
 * The caller's style lands on the defaults; border-box and the 24 px width and height floors (WCAG 2.2 SC 2.5.8) land last. */
export function Input({ type = 'text', style, ...rest }: InputProps): React.JSX.Element {
  return (
    <input
      {...rest}
      type={type}
      data-hxi-focus=""
      style={{ ...FIELD_DEFAULTS, ...style, boxSizing: 'border-box', minWidth: size.minTarget, minHeight: size.minTarget }}
    />
  );
}
