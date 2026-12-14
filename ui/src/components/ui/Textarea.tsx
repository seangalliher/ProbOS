import { FIELD_DEFAULTS, type ControlName } from './Input';
import { size } from './tokens';

export type TextareaProps = Omit<React.ComponentPropsWithRef<'textarea'>, 'aria-label' | 'aria-labelledby'> & ControlName;

/* AD-1312 S4 (S4-D13, S3-D1's shape): the shared multi-line field. Exactly one <textarea>, no wrapper.
 * The caller's style lands on the defaults; border-box and the 24 px width and height floors (WCAG 2.2 SC 2.5.8) land last. */
export function Textarea({ style, ...rest }: TextareaProps): React.JSX.Element {
  return (
    <textarea
      {...rest}
      data-hxi-focus=""
      style={{ ...FIELD_DEFAULTS, ...style, boxSizing: 'border-box', minWidth: size.minTarget, minHeight: size.minTarget }}
    />
  );
}
