/* AD-1378 (#1935) S2-H: the look of the Lessons tab, in the tab bar's own palette. Nothing here encodes a
 * judgement: no green for a good figure, no red for a bad one. The two borders that do carry meaning are the
 * start check's (green = no findings, amber = findings) and the alerts' (amber), as the spec pins. */
import type { CSSProperties } from 'react';

export const AMBER = '#f0b060';
export const TEXT = '#c8d0e0';
export const DIM = '#8888a0';
export const GREEN = '#50b080';
export const ALERT_BORDER = '#c87830';
export const MONO = "'JetBrains Mono', monospace";

export const sectionStyle: CSSProperties = {
  padding: '10px 14px',
  borderBottom: '1px solid rgba(255,255,255,0.06)',
  fontSize: 11,
  color: TEXT,
  overflowWrap: 'anywhere',
};

export const headingStyle: CSSProperties = {
  margin: '0 0 6px',
  fontSize: 10,
  fontWeight: 700,
  letterSpacing: 1,
  color: DIM,
  textTransform: 'uppercase',
};

export const subheadingStyle: CSSProperties = {
  margin: '8px 0 4px',
  fontSize: 11,
  fontWeight: 700,
  color: TEXT,
};

export const buttonStyle: CSSProperties = {
  fontSize: 11,
  padding: '3px 8px',
  background: 'transparent',
  border: `1px solid ${AMBER}`,
  color: AMBER,
  cursor: 'pointer',
  fontFamily: MONO,
};

export const disabledButtonStyle: CSSProperties = { ...buttonStyle, opacity: 0.45, cursor: 'not-allowed' };

export const inputStyle: CSSProperties = {
  fontSize: 11,
  padding: '3px 6px',
  background: 'rgba(255,255,255,0.04)',
  border: '1px solid rgba(255,255,255,0.15)',
  color: TEXT,
  fontFamily: MONO,
  minWidth: 0,
};

export const alertStyle: CSSProperties = {
  margin: '6px 0',
  padding: '4px 8px',
  border: `1px solid ${ALERT_BORDER}`,
  background: 'rgba(180,120,40,0.15)',
  color: '#e0c0a0',
  fontSize: 11,
};

export const noteStyle: CSSProperties = {
  margin: '6px 0',
  padding: '4px 8px',
  border: '1px solid rgba(255,255,255,0.15)',
  color: TEXT,
  fontSize: 11,
};

export const dimStyle: CSSProperties = { color: DIM, fontSize: 10 };

export const rowStyle: CSSProperties = {
  display: 'flex',
  alignItems: 'center',
  flexWrap: 'wrap',
  gap: 8,
  padding: '3px 0',
};

export const tableStyle: CSSProperties = { borderCollapse: 'collapse', width: '100%', fontSize: 10 };

export const cellStyle: CSSProperties = {
  padding: '2px 6px',
  textAlign: 'left',
  borderBottom: '1px solid rgba(255,255,255,0.06)',
  verticalAlign: 'top',
};
