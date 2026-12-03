/* The HXI focus ring (BF-724), moved here byte for byte from
 * approvals/HxiApprovalFocus.tsx. It is drawn from a stylesheet on purpose: an
 * inline `outline` would outrank it and hand the UA ring back (HXI #3). */
export const FOCUS_RING_CSS = `
[data-hxi-focus]:focus{outline:none}
[data-hxi-focus]:focus-visible{outline:1px solid #f0b060;outline-offset:-1px}
`;

export function FocusRingStyle(): React.JSX.Element {
  return <style>{FOCUS_RING_CSS}</style>;
}
