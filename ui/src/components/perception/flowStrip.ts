import type { CSSProperties } from 'react';

/** BF-1133, BF-1153: the `flow` placement of a perception block: a strip in the page's column. No scroll box: an indicator
 *  that is scrolled away is hidden. */
export const FLOW_STYLE: CSSProperties = {
  flex: '0 0 auto',
  display: 'flex',
  flexWrap: 'wrap',
  alignItems: 'flex-start',
  gap: 6,
  padding: '6px 12px',
  borderBottom: '1px solid rgba(240, 176, 96, 0.15)',
};
