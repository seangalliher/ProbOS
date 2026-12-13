/**
 * AD-1312 S3 (S3-D5, S3-D6), section 6.3: the pure layout rule and rect. The numbers come from the
 * measurement the contract cites (768 px needs one column, 390 px needs the list above the fields,
 * the Bridge is 380 px wide and sits beside Settings from 800 px).
 */
import { describe, it, expect } from 'vitest';

import { settingsLayout, settingsRect, stackedSidebarMaxHeight } from '../settingsLayout';

describe('Settings layout (AD-1312 S3, section 6.3)', () => {
  it('settingsLayout: 390 and 767 are stacked, 768 and 1023 are single, 1024 and 1440 are wide', () => {
    expect([390, 767].map(settingsLayout)).toEqual(['stacked', 'stacked']);
    expect([768, 1023].map(settingsLayout)).toEqual(['single', 'single']);
    expect([1024, 1440].map(settingsLayout)).toEqual(['wide', 'wide']);
  });

  it('settingsRect: below the band, and beside the Bridge only from 800 px with it open', () => {
    expect(settingsRect(1440, false)).toEqual({ top: 40, left: 0, right: 0, bottom: 0 });
    expect(settingsRect(390, false)).toEqual({ top: 40, left: 0, right: 0, bottom: 0 });

    expect(settingsRect(800, true).right).toBe(380);
    expect(settingsRect(1440, true).right).toBe(380);
    expect(settingsRect(799, true).right).toBe(0);
    expect(settingsRect(1440, false).right).toBe(0);
  });

  it('the layout follows the width Settings has beside the Bridge', () => {
    expect(settingsLayout(1440 - 380)).toBe('wide');
    expect(settingsLayout(1280 - 380)).toBe('single');
    expect(settingsLayout(800 - 380)).toBe('stacked');

    // The panel passes the window width minus the rect's right edge, so the same widths come out of settingsRect.
    for (const [windowWidth, layout] of [[1440, 'wide'], [1280, 'single'], [800, 'stacked']] as const) {
      expect(settingsLayout(windowWidth - settingsRect(windowWidth, true).right)).toBe(layout);
    }
  });

  it('stackedSidebarMaxHeight: 844 gives 322, 1024 gives 394, and 300 gives the 160 floor', () => {
    expect(stackedSidebarMaxHeight(844)).toBe(322);
    expect(stackedSidebarMaxHeight(1024)).toBe(394);
    expect(stackedSidebarMaxHeight(300)).toBe(160);
  });
});
