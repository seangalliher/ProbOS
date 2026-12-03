/**
 * AD-1202 1b: the switch. A `Button` with `role="switch"` and `aria-checked`
 * (the WAI-ARIA APG switch): a name that does not change with the state, Enter
 * and Space both toggle, and there is no `aria-pressed`. Keys are driven with
 * real user-event, never `fireEvent.click`, which activates any element whatever
 * its role (the BF-724 lesson).
 */
import { describe, it, expect, vi, afterEach } from 'vitest';
import { render, screen, cleanup } from '@testing-library/react';
import userEvent from '@testing-library/user-event';

import { Toggle } from '../Toggle';
import { useField } from '../useField';

afterEach(() => {
  cleanup();
});

const noop = (): void => {};

function LabelledToggle({ label, checked }: { label: string; checked: boolean }) {
  const field = useField({ hasDescription: false, hasError: false });
  return (
    <div>
      <span id={field.labelId}>{label}</span>
      <Toggle {...field.controlProps} checked={checked} onCheckedChange={noop} />
    </div>
  );
}

describe('Toggle', () => {
  it('renders one switch whose aria-checked tracks checked', () => {
    const { container, rerender } = render(<Toggle checked={false} onCheckedChange={noop} aria-label="Sound" />);

    expect(container.children).toHaveLength(1);
    const toggle = screen.getByRole('switch', { name: 'Sound' });
    expect(toggle.tagName).toBe('BUTTON');
    expect(toggle).toHaveAttribute('aria-checked', 'false');

    rerender(<Toggle checked onCheckedChange={noop} aria-label="Sound" />);
    expect(toggle).toHaveAttribute('aria-checked', 'true');
    expect(screen.getByRole('switch', { checked: true })).toBe(toggle);
  });

  it('click, Enter and Space each call onCheckedChange with the negation once', async () => {
    const user = userEvent.setup();

    for (const checked of [false, true]) {
      const onCheckedChange = vi.fn();
      const { unmount } = render(<Toggle checked={checked} onCheckedChange={onCheckedChange} aria-label="Sound" />);

      await user.click(screen.getByRole('switch', { name: 'Sound' }));
      expect(onCheckedChange).toHaveBeenCalledTimes(1);
      await user.keyboard('{Enter}');
      expect(onCheckedChange).toHaveBeenCalledTimes(2);
      await user.keyboard(' ');
      expect(onCheckedChange).toHaveBeenCalledTimes(3);
      expect(onCheckedChange.mock.calls).toEqual([[!checked], [!checked], [!checked]]);
      unmount();
    }
  });

  it('named by aria-labelledby', () => {
    const { rerender } = render(<LabelledToggle label="Ambient sound" checked={false} />);

    const toggle = screen.getByRole('switch', { name: 'Ambient sound' });
    expect(toggle).not.toHaveAttribute('aria-label');

    rerender(<LabelledToggle label="Ambient sound" checked />);
    expect(screen.getByRole('switch', { name: 'Ambient sound' })).toBe(toggle);   // the name does not follow the state
  });

  it('named by aria-label', () => {
    render(<Toggle checked={false} onCheckedChange={noop} aria-label="Voice output" />);

    const toggle = screen.getByRole('switch', { name: 'Voice output' });
    expect(toggle).not.toHaveAttribute('aria-labelledby');
  });

  it('a name is required, and only one', () => {
    // Type-level pins (`tsc -b`): each directive fails the build if its line stops being an error.
    // There is deliberately no runtime guard, so nothing here invents a name.
    const none = render(
      // @ts-expect-error a name is required
      <Toggle checked={false} onCheckedChange={noop} />,
    );

    const unnamed = screen.getByRole('switch');
    expect(unnamed).not.toHaveAttribute('aria-label');
    expect(unnamed).not.toHaveAttribute('aria-labelledby');
    none.unmount();

    render(
      // @ts-expect-error one name, not both
      <Toggle checked={false} onCheckedChange={noop} aria-label="Sound" aria-labelledby="row" />,
    );

    expect(screen.getByRole('switch')).toBeInTheDocument();
  });

  it('disabled blocks onCheckedChange', async () => {
    const user = userEvent.setup();
    const onCheckedChange = vi.fn();
    render(<Toggle disabled checked={false} onCheckedChange={onCheckedChange} aria-label="Sound" />);

    const toggle = screen.getByRole('switch', { name: 'Sound' });
    await user.click(toggle);
    toggle.focus();
    await user.keyboard('{Enter}');
    await user.keyboard(' ');

    expect(toggle).toBeDisabled();
    expect(onCheckedChange).not.toHaveBeenCalled();
  });

  it('is a Button: type button, data-hxi-focus, 24 px minimums', () => {
    render(
      <Toggle checked={false} onCheckedChange={noop} aria-label="Sound" style={{ minWidth: 0, minHeight: 0, padding: '2px 6px' }}>
        <svg data-testid="glyph" />
      </Toggle>,
    );

    const toggle = screen.getByRole('switch', { name: 'Sound' });
    expect(toggle).toHaveAttribute('type', 'button');
    expect(toggle).toHaveAttribute('data-hxi-focus', '');
    expect(toggle.style.minWidth).toBe('24px');
    expect(toggle.style.minHeight).toBe('24px');
    expect(toggle.style.padding).toBe('2px 6px');
    expect(toggle.firstElementChild).toBe(screen.getByTestId('glyph'));   // children are rendered as given: no wrapper
  });

  it('never renders aria-pressed', () => {
    const { rerender } = render(<Toggle checked={false} onCheckedChange={noop} aria-label="Sound" />);
    expect(screen.getByRole('switch')).not.toHaveAttribute('aria-pressed');

    rerender(<Toggle checked onCheckedChange={noop} aria-label="Sound" />);
    expect(screen.getByRole('switch')).not.toHaveAttribute('aria-pressed');

    // The type omits aria-pressed, but TypeScript lets a hyphenated attribute through.
    rerender(<Toggle checked onCheckedChange={noop} aria-label="Sound" aria-pressed />);
    expect(screen.getByRole('switch')).not.toHaveAttribute('aria-pressed');
  });
});
