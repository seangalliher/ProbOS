/**
 * AD-1202 1a: the header of a collapsible region. One `<button>` and nothing
 * around it: `ApprovalsInBridge.test.tsx` and `fault-visibility.spec.ts` walk
 * from the header to its parent row, so a wrapper would break them.
 */
import { describe, it, expect, vi, afterEach } from 'vitest';
import { render, screen, cleanup } from '@testing-library/react';
import userEvent from '@testing-library/user-event';

import { Disclosure } from '../Disclosure';

afterEach(() => {
  cleanup();
});

describe('Disclosure', () => {
  it('aria-expanded tracks the prop', () => {
    const { rerender } = render(<Disclosure expanded={false} onToggle={() => {}}>Faults (1)</Disclosure>);
    expect(screen.getByRole('button', { name: 'Faults (1)' })).toHaveAttribute('aria-expanded', 'false');

    rerender(<Disclosure expanded onToggle={() => {}}>Faults (1)</Disclosure>);
    expect(screen.getByRole('button', { name: 'Faults (1)' })).toHaveAttribute('aria-expanded', 'true');
  });

  it('aria-controls is set only while expanded', () => {
    const { rerender } = render(<Disclosure expanded={false} onToggle={() => {}} controls="body-1">Faults (1)</Disclosure>);
    expect(screen.getByRole('button')).not.toHaveAttribute('aria-controls');

    rerender(<Disclosure expanded onToggle={() => {}} controls="body-1">Faults (1)</Disclosure>);
    expect(screen.getByRole('button')).toHaveAttribute('aria-controls', 'body-1');

    rerender(<Disclosure expanded onToggle={() => {}}>Faults (1)</Disclosure>);
    expect(screen.getByRole('button')).not.toHaveAttribute('aria-controls');
  });

  it('the name is the visible content', () => {
    render(
      <Disclosure expanded={false} onToggle={() => {}}>
        <span>Approvals</span> <span>(1)</span>
      </Disclosure>,
    );

    expect(screen.getByRole('button', { name: /Approvals \(1\)/i })).toBeInTheDocument();
    expect(screen.getByRole('button')).not.toHaveAttribute('aria-label');
  });

  it("renders no wrapper: its parent is the caller's element", () => {
    render(
      <div data-testid="row">
        <Disclosure expanded={false} onToggle={() => {}}>Faults (1)</Disclosure>
      </div>,
    );

    const button = screen.getByRole('button', { name: 'Faults (1)' });
    expect(button.parentElement).toBe(screen.getByTestId('row'));
    expect(screen.getByTestId('row').children).toHaveLength(1);
  });

  it('calls onToggle once per activation, with no arguments', async () => {
    const user = userEvent.setup();
    const onToggle = vi.fn();
    render(<Disclosure expanded={false} onToggle={onToggle}>Faults (1)</Disclosure>);

    await user.click(screen.getByRole('button', { name: 'Faults (1)' }));
    expect(onToggle).toHaveBeenCalledTimes(1);
    expect(onToggle).toHaveBeenCalledWith();

    await user.keyboard('{Enter}');
    await user.keyboard(' ');
    expect(onToggle).toHaveBeenCalledTimes(3);
  });
});
