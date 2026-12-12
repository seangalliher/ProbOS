/**
 * AD-1312 S1a (S1a-D7, W4): the presence dot says "Availability unknown" for no reading and "Recently active" for the
 * wire's `working`, which is only a recent-activity proxy. `data-presence` keeps the wire value.
 */
import { describe, it, expect, afterEach } from 'vitest';
import { render, screen, cleanup } from '@testing-library/react';

import { PresenceDot } from '../PresenceDot';

afterEach(() => {
  cleanup();
});

describe('PresenceDot unknown and recently active (AD-1312 S1a)', () => {
  it('unknown renders data-presence "unknown", is named "Availability unknown" and does not pulse', () => {
    const { rerender } = render(<PresenceDot state="working" />);
    // Premise: the pulse marker is observable on this harness, so its absence below means something.
    expect(screen.getByTestId('presence-dot')).toHaveAttribute('data-pulse', 'true');

    rerender(<PresenceDot state="unknown" />);

    const dot = screen.getByRole('img', { name: 'Availability unknown' });
    expect(dot).toBe(screen.getByTestId('presence-dot'));
    expect(dot).toHaveAttribute('data-presence', 'unknown');
    expect(dot).not.toHaveAttribute('data-pulse');
    expect(dot.style.animation).toBe('none');
    // Unknown is not offline.
    expect(screen.queryByRole('img', { name: 'Offline' })).toBeNull();
  });

  it('working is named "Recently active", carries the W4 title and still pulses', () => {
    render(<PresenceDot state="working" />);

    const dot = screen.getByRole('img', { name: 'Recently active' });
    expect(dot).toBe(screen.getByTestId('presence-dot'));
    expect(dot).toHaveAttribute('title', 'An operation completed within the presence window; not a live work signal');
    expect(dot).toHaveAttribute('data-presence', 'working');
    expect(dot).toHaveAttribute('data-pulse', 'true');
    // The old name is gone.
    expect(screen.queryByRole('img', { name: 'Working' })).toBeNull();
  });
});
