/**
 * AD-1202 1a: the shared button. It is the BF-724 UA-chrome reset (lifted from
 * BridgePanel), the focus-ring hook and a 24 px target minimum no caller can
 * lower. Keys are driven with real user-event, never `fireEvent.click`, which
 * activates any element whatever its role (the BF-724 lesson).
 */
import { createRef } from 'react';
import { describe, it, expect, vi, afterEach } from 'vitest';
import { render, screen, cleanup, fireEvent } from '@testing-library/react';
import userEvent from '@testing-library/user-event';

import { Button } from '../Button';

afterEach(() => {
  cleanup();
});

describe('Button', () => {
  it('renders one button of type button with the focus hook', () => {
    const { container } = render(<Button>Go</Button>);

    expect(container.children).toHaveLength(1);
    const button = container.firstElementChild as HTMLElement;
    expect(button.tagName).toBe('BUTTON');
    expect(button).toHaveAttribute('type', 'button');
    expect(button).toHaveAttribute('data-hxi-focus', '');
    expect(button).toHaveTextContent('Go');
  });

  it('applies the bare reset: fontFamily inherit, border none, textAlign left, no inline outline', () => {
    render(<Button>Go</Button>);

    const button = screen.getByRole('button', { name: 'Go' });
    expect(button.style.fontFamily).toBe('inherit');   // UA: buttons carry their own font
    expect(button.style.borderStyle).toBe('none');     // UA: 2px outset
    expect(button.style.textAlign).toBe('left');       // UA: centre
    expect(button.style.padding).toBe('0px');          // UA: 1px 6px
    // The ring is drawn from the stylesheet; an inline outline would outrank it.
    expect(button.style.outline).toBe('');
  });

  it('keeps 24 px minimums even when the caller passes minWidth 0', () => {
    render(<Button style={{ minWidth: 0, minHeight: 0 }}>Go</Button>);

    const button = screen.getByRole('button', { name: 'Go' });
    expect(button.style.minWidth).toBe('24px');
    expect(button.style.minHeight).toBe('24px');
  });

  it('caller style wins over the reset except the minimums and box sizing', () => {
    render(
      <Button style={{ padding: '3px 8px', textAlign: 'center', fontSize: 9, boxSizing: 'content-box', minWidth: 10, minHeight: 10 }}>
        Go
      </Button>,
    );

    const button = screen.getByRole('button', { name: 'Go' });
    expect(button.style.padding).toBe('3px 8px');
    expect(button.style.textAlign).toBe('center');
    expect(button.style.fontSize).toBe('9px');
    expect(button.style.fontFamily).toBe('inherit');   // untouched reset keys survive
    expect(button.style.boxSizing).toBe('border-box');
    expect(button.style.minWidth).toBe('24px');
    expect(button.style.minHeight).toBe('24px');
  });

  it('disabled blocks activation (Enter, Space and click)', async () => {
    const user = userEvent.setup();
    const onClick = vi.fn();
    render(<Button disabled onClick={onClick}>Go</Button>);

    const button = screen.getByRole('button', { name: 'Go' });
    await user.click(button);
    button.focus();
    await user.keyboard('{Enter}');
    await user.keyboard(' ');
    fireEvent.click(button);

    expect(button).toBeDisabled();
    expect(button).not.toHaveFocus();
    expect(onClick).not.toHaveBeenCalled();
  });

  it('Enter and Space both activate (native button)', async () => {
    const user = userEvent.setup();
    const onClick = vi.fn();
    render(<Button onClick={onClick}>Go</Button>);

    await user.tab();
    expect(screen.getByRole('button', { name: 'Go' })).toHaveFocus();
    await user.keyboard('{Enter}');
    expect(onClick).toHaveBeenCalledTimes(1);
    await user.keyboard(' ');
    expect(onClick).toHaveBeenCalledTimes(2);
  });

  it('forwards a ref and arbitrary data attributes', () => {
    const ref = createRef<HTMLButtonElement>();
    render(<Button ref={ref} data-testid="go" data-queue="capability" aria-label="Approve">Go</Button>);

    const button = screen.getByTestId('go');
    expect(ref.current).toBe(button);
    expect(button).toHaveAttribute('data-queue', 'capability');
    expect(button).toHaveAccessibleName('Approve');
  });

  it('type can be submit, and a caller cannot override the focus hook', () => {
    render(<Button type="submit" data-hxi-focus="off">Go</Button>);

    const button = screen.getByRole('button', { name: 'Go' });
    expect(button).toHaveAttribute('type', 'submit');
    expect(button).toHaveAttribute('data-hxi-focus', '');
  });
});

describe('Button pending', () => {
  it('pending sets aria-disabled and aria-busy and stays focusable', async () => {
    const user = userEvent.setup();
    render(<Button pending>Go</Button>);

    const button = screen.getByRole('button', { name: 'Go' });
    expect(button).toHaveAttribute('aria-disabled', 'true');
    expect(button).toHaveAttribute('aria-busy', 'true');
    expect(button).not.toHaveAttribute('disabled');
    button.focus();
    expect(button).toHaveFocus();
    button.blur();
    await user.tab();
    expect(button).toHaveFocus();
  });

  it('pending blocks activation by click, Enter and Space', async () => {
    const user = userEvent.setup();
    const busy = vi.fn();
    const idle = vi.fn();
    render(
      <>
        <Button pending onClick={busy}>Busy</Button>
        <Button onClick={idle}>Idle</Button>
      </>,
    );

    for (const name of ['Busy', 'Idle']) {
      const button = screen.getByRole('button', { name });
      await user.click(button);
      await user.keyboard('{Enter}');
      await user.keyboard(' ');
      fireEvent.click(button);
    }

    expect(idle).toHaveBeenCalledTimes(4);   // the same gestures do activate a button that is not pending
    expect(busy).not.toHaveBeenCalled();
  });

  it('pending prevents a submit button from submitting its form', async () => {
    const user = userEvent.setup();
    const onSubmit = vi.fn((event: React.FormEvent) => event.preventDefault());
    render(
      <form onSubmit={onSubmit}>
        <Button type="submit">Idle</Button>
        <Button type="submit" pending>Busy</Button>
      </form>,
    );

    await user.click(screen.getByRole('button', { name: 'Idle' }));
    expect(onSubmit).toHaveBeenCalledTimes(1);   // a submit button does submit here

    await user.click(screen.getByRole('button', { name: 'Busy' }));
    await user.keyboard('{Enter}');
    expect(onSubmit).toHaveBeenCalledTimes(1);
  });

  it('not pending renders neither aria-busy nor aria-disabled', async () => {
    const user = userEvent.setup();
    const onClick = vi.fn();
    const { rerender } = render(<Button onClick={onClick}>Go</Button>);

    const button = screen.getByRole('button', { name: 'Go' });
    expect(button).not.toHaveAttribute('aria-busy');
    expect(button).not.toHaveAttribute('aria-disabled');

    rerender(<Button pending onClick={onClick}>Go</Button>);
    expect(button).toHaveAttribute('aria-busy', 'true');

    rerender(<Button pending={false} onClick={onClick}>Go</Button>);
    expect(button).not.toHaveAttribute('aria-busy');
    expect(button).not.toHaveAttribute('aria-disabled');
    await user.click(button);
    expect(onClick).toHaveBeenCalledTimes(1);
  });

  it('disabled wins over pending', async () => {
    const user = userEvent.setup();
    const onClick = vi.fn();
    render(<Button disabled pending onClick={onClick}>Go</Button>);

    const button = screen.getByRole('button', { name: 'Go' });
    expect(button).toHaveAttribute('disabled');
    expect(button).toBeDisabled();
    await user.click(button);
    expect(onClick).not.toHaveBeenCalled();
  });

  it("pending shows the wait cursor over the caller's cursor and keeps the minimums", () => {
    const { rerender } = render(<Button style={{ cursor: 'pointer', padding: '3px 8px' }}>Go</Button>);

    const button = screen.getByRole('button', { name: 'Go' });
    expect(button.style.cursor).toBe('pointer');

    rerender(<Button pending style={{ cursor: 'pointer', padding: '3px 8px', minWidth: 0, minHeight: 0 }}>Go</Button>);
    expect(button.style.cursor).toBe('wait');
    expect(button.style.padding).toBe('3px 8px');
    expect(button.style.minWidth).toBe('24px');
    expect(button.style.minHeight).toBe('24px');
    expect(button.style.boxSizing).toBe('border-box');
  });
});
