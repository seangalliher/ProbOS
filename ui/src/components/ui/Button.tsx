import { size } from './tokens';

/* ── BF-724: UA-chrome neutraliser for the semantic controls ──
 *
 * The collapsible header, its expand affordance and the approval row were
 * clickable `div`/`span`s: no tab stop, no key handler, no role. The only route
 * to a pending approval could not be operated from a keyboard. They are now
 * real `<button>`s — but a `<button>` arrives with UA chrome a `<div>` never
 * had: a `buttonface` background, an outset border, `1px 6px` padding, centred
 * text, and its OWN font (buttons do not inherit `font-family`, so the panel's
 * JetBrains Mono would silently become Arial inside every converted control).
 *
 * Resetting it here keeps the rendered output identical to the divs these
 * replaced. This change is semantics and focus, never appearance — the amber /
 * blue / violet trust spectrum and the stroke-SVG glyphs are untouched (HXI #3).
 * The exception is a control that was already a plain `<button>`: it loses the
 * UA face and centring as well (`Mark all read` now takes the panel's face, and
 * a glyph-only button that must stay centred sets `textAlign: 'center'`).
 *
 * `outline` is deliberately NOT set inline: an inline declaration outranks the
 * stylesheet, which would make the amber focus ring (FocusRingStyle.tsx)
 * unreachable. */
const BARE_BUTTON: React.CSSProperties = {
  appearance: 'none',
  WebkitAppearance: 'none',
  background: 'none',
  border: 'none',
  borderRadius: 0,
  margin: 0,
  padding: 0,
  fontFamily: 'inherit',
  fontSize: 'inherit',
  fontWeight: 'inherit',
  fontStyle: 'inherit',
  lineHeight: 'inherit',
  color: 'inherit',
  textAlign: 'left',
  // A `display:flex` button must not inherit the UA's centring behaviour; the
  // divs these replaced laid their children out from the start edge.
  alignItems: 'stretch',
  justifyContent: 'flex-start',
};

export type ButtonProps = Omit<React.ComponentPropsWithRef<'button'>, 'type'> & {
  type?: 'button' | 'submit';
  /** AD-1202 1b: an action in flight. Focusable, announced busy, not activatable. */
  pending?: boolean;
};

const PENDING_ATTRIBUTES = { 'aria-disabled': true, 'aria-busy': true } as const;
const PENDING_STYLE: React.CSSProperties = { cursor: 'wait' };

/* AD-1202 1b: a pending button must stay focusable, which native `disabled` does
 * not allow (a focused button that becomes disabled drops focus to `body`). Click,
 * Enter and Space all reach `onClick` as one `click`, so cancelling it here stops
 * the caller's handler and a submit button's form submission alike. */
function blockActivation(event: React.MouseEvent<HTMLButtonElement>): void {
  event.preventDefault();
}

/* AD-1202 1a: the one shared HXI button. Exactly one `<button>`, no wrapper.
 * The caller's style lands on top of the reset; the 24 px target minimum
 * (WCAG 2.2 SC 2.5.8) and `border-box` land last, so no caller can lower them.
 * `pending` (1b) adds the busy marks and the wait cursor after the caller's style,
 * and never renders `disabled`; a caller's own `disabled` stays native. */
export function Button({ type = 'button', style, ref, pending = false, onClick, ...rest }: ButtonProps): React.JSX.Element {
  return (
    <button
      {...rest}
      {...(pending ? PENDING_ATTRIBUTES : undefined)}
      ref={ref}
      type={type}
      data-hxi-focus=""
      onClick={pending ? blockActivation : onClick}
      style={{
        ...BARE_BUTTON,
        ...style,
        ...(pending ? PENDING_STYLE : undefined),
        boxSizing: 'border-box',
        minWidth: size.minTarget,
        minHeight: size.minTarget,
      }}
    />
  );
}
