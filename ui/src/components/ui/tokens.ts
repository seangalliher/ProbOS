/* AD-1202 1a: the HXI's first shared design tokens. TypeScript constants, not a
 * stylesheet (the surfaces style inline, so a token is a value a component
 * reads). Only values already in the tree: moving a literal here changes
 * nothing a user can see. */

export const color = {
  amber: '#f0b060',            // active / attention
  textMuted: '#888',           // header controls
  textDim: '#666',             // chevrons, expand
  textFaint: '#666680',        // timestamps
  label: '#8888a0',            // field labels (bridge/BridgeEnvironment.tsx, BridgeCommunications.tsx)
  text: '#c8cee0',             // approval ask
  panel: 'rgba(10, 10, 18, 0.92)',
  panelEdge: 'rgba(240, 176, 96, 0.15)',
  hairline: 'rgba(255,255,255,0.06)',
  station: {                   // moved from STATION_META (bridge/stations.tsx), values unchanged
    communications: '#b080d0', personnel: '#50b0a0', science: '#5090d0',
    operations: '#d0a030', engineering: '#70a0d0', command: '#f0b060',
  },
} as const;

export const font = {
  mono: "'JetBrains Mono', monospace",
  sans: "'Inter', -apple-system, BlinkMacSystemFont, sans-serif", // index.html
} as const;

export const size = { minTarget: 24 } as const;          // WCAG 2.2 SC 2.5.8 (AA)

export const z = {
  hud: 20, launcher: 25, bridge: 26, room: 27, overlay: 30,
  menu: 35,  // a disclosure menu opened from a launcher, while open (AD-1308 S3c-D7)
  modal: 40,
  welcome: 100, ambient: 200, cameraPreview: 998,
  indicator: 999,  // privacy indicators: CameraLiveIndicator and HearingStatus
} as const;

export const motion = { panelSlide: 'transform 0.25s ease-out', fade: 'opacity 0.15s ease-out' } as const;
