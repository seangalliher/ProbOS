import { FIELD_DEFAULTS, type ControlName } from './Input';
import { size } from './tokens';

export type RangeProps = Omit<React.ComponentPropsWithRef<'input'>, 'type' | 'min' | 'max' | 'step' | 'aria-label' | 'aria-labelledby'>
  & ControlName & { min: number; max: number; step: number };

/* AD-1312 S3 (S3-D1): the shared range slider. Exactly one <input>, no wrapper; min, max and step are required numbers.
 * The element's type is written after the caller's props, so no caller can change it. The caller's style lands on the
 * defaults; border-box and the 24 px width and height floors (WCAG 2.2 SC 2.5.8) land last. */
export function Range({ style, ...rest }: RangeProps): React.JSX.Element {
  return (
    <input
      {...rest}
      type="range"
      data-hxi-focus=""
      style={{ ...FIELD_DEFAULTS, ...style, boxSizing: 'border-box', minWidth: size.minTarget, minHeight: size.minTarget }}
    />
  );
}
