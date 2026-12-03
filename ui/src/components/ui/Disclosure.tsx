import { Button, type ButtonProps } from './Button';

export type DisclosureProps = Omit<ButtonProps, 'aria-expanded' | 'onClick'> & {
  expanded: boolean; onToggle: () => void; controls?: string;
};

/* AD-1202 1a: the header of a collapsible region. One `<button>` and no wrapper,
 * so callers (and the specs that walk to its parent row) see the element they
 * always did. Its accessible name stays its visible content (WCAG 2.5.3).
 * `aria-controls` is set only while the region is expanded: collapsed bodies
 * are not rendered, and a reference to an id that is not in the DOM is worse
 * than none. */
export function Disclosure({ expanded, onToggle, controls, ...rest }: DisclosureProps): React.JSX.Element {
  return (
    <Button
      {...rest}
      aria-expanded={expanded}
      aria-controls={expanded && controls ? controls : undefined}
      onClick={() => onToggle()}
    />
  );
}
