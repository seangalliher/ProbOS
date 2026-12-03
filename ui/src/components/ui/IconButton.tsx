import { Button, type ButtonProps } from './Button';

export type IconButtonProps = Omit<ButtonProps, 'aria-label' | 'children'> & { label: string; children: React.ReactNode };

/* AD-1202 1a: a button whose only content is a glyph. `label` is its accessible
 * name and is required by type. The glyph sits in an `aria-hidden` span with no
 * layout box, because the SVG glyphs carry no `aria-hidden` of their own. */
export function IconButton({ label, children, ...rest }: IconButtonProps): React.JSX.Element {
  return (
    <Button {...rest} aria-label={label}>
      <span aria-hidden="true" style={{ display: 'contents' }}>{children}</span>
    </Button>
  );
}
