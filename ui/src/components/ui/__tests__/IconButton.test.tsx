/**
 * AD-1202 1a: a button that is only a glyph. Its accessible name is its
 * required `label`, never the glyph, and the glyph is hidden from assistive
 * technology without adding a layout box.
 */
import { describe, it, expect, afterEach } from 'vitest';
import { render, screen, cleanup } from '@testing-library/react';

import { IconButton } from '../IconButton';
import { Close } from '../../icons/Glyphs';

afterEach(() => {
  cleanup();
});

describe('IconButton', () => {
  it('accessible name is the label, not the glyph', () => {
    render(<IconButton label="Close Bridge">×</IconButton>);

    expect(screen.getByRole('button', { name: 'Close Bridge' })).toBeInTheDocument();
    expect(screen.queryByRole('button', { name: '×' })).toBeNull();
  });

  it('names a real SVG glyph by its label too', () => {
    render(<IconButton label="Close Bridge"><Close size={12} /></IconButton>);

    expect(screen.getByRole('button')).toHaveAccessibleName('Close Bridge');
  });

  it('glyph wrapper is aria-hidden and has no layout box', () => {
    const { container } = render(<IconButton label="Refresh approval queues"><Close /></IconButton>);

    expect(container.children).toHaveLength(1);
    const button = screen.getByRole('button', { name: 'Refresh approval queues' });
    expect(button.children).toHaveLength(1);
    const wrapper = button.firstElementChild as HTMLElement;
    expect(wrapper.tagName).toBe('SPAN');
    expect(wrapper).toHaveAttribute('aria-hidden', 'true');
    expect(wrapper.style.display).toBe('contents');
    expect(wrapper.querySelector('svg')).not.toBeNull();
  });

  it('title is rendered only when given', () => {
    const { rerender } = render(<IconButton label="Expand Approvals to full view"><Close /></IconButton>);
    expect(screen.getByRole('button')).not.toHaveAttribute('title');

    rerender(<IconButton label="Expand Approvals to full view" title="Expand to full view"><Close /></IconButton>);
    expect(screen.getByRole('button')).toHaveAttribute('title', 'Expand to full view');
    expect(screen.getByRole('button')).toHaveAccessibleName('Expand Approvals to full view');
  });

  it('label is required', () => {
    // Type-level pin (`tsc -b`): the directive below fails the build if `label` stops being required.
    // There is deliberately no runtime guard, so nothing here invents a name.
    render(
      // @ts-expect-error `label` is required
      <IconButton><Close /></IconButton>,
    );

    expect(screen.getByRole('button')).not.toHaveAttribute('aria-label');
  });
});
