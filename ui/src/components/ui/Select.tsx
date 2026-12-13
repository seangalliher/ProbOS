import { FIELD_DEFAULTS, type ControlName } from './Input';
import { size } from './tokens';

export type SelectProps = Omit<React.ComponentPropsWithRef<'select'>, 'aria-label' | 'aria-labelledby'> & ControlName;

/* AD-1312 S3 (S3-D1, #1142 F36): the shared select. Exactly one <select>, its options are the children, no wrapper.
 * The caller's style lands on the defaults; border-box and the 24 px width and height floors (WCAG 2.2 SC 2.5.8) land last. */
export function Select({ style, ...rest }: SelectProps): React.JSX.Element {
  return (
    <select
      {...rest}
      data-hxi-focus=""
      style={{ ...FIELD_DEFAULTS, ...style, boxSizing: 'border-box', minWidth: size.minTarget, minHeight: size.minTarget }}
    />
  );
}
