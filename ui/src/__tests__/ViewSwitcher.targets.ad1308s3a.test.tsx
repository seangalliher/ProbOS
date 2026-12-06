/**
 * AD-1308 S3a 6.8: the stage tabs are 1a's `Button` (24 px minimum, the shared focus ring) and say which stage is selected.
 * The real store is used (set to a stage per case, reset after each). The cases read the inline styles the component sets,
 * which is where the 24 px minimum and the unchanged font size and padding live; the browser spec measures the rendered boxes.
 */
import { cleanup, fireEvent, render, screen } from '@testing-library/react';
import { afterEach, beforeEach, describe, expect, it } from 'vitest';

import { ViewSwitcher } from '../components/ViewSwitcher';
import { useStore } from '../store/useStore';

const TABS = ['CANVAS', 'SYSTEM', 'WORK', 'BILLS'];

const pressed = (): Record<string, string | null> => Object.fromEntries(
  screen.getAllByRole('button').map((tab) => [tab.textContent ?? '', tab.getAttribute('aria-pressed')]),
);

beforeEach(() => {
  useStore.setState({ mainViewer: 'work' });
});

afterEach(() => {
  cleanup();
  useStore.setState(useStore.getInitialState(), true);
});

describe('the stage tabs (AD-1308 S3a)', () => {
  it('each tab is a button with a 24 px minimum and its existing font size and padding', () => {
    render(<ViewSwitcher />);
    expect(screen.getAllByRole('button').map((tab) => tab.textContent)).toEqual(TABS);
    for (const label of TABS) {
      const tab = screen.getByRole('button', { name: label });
      expect(tab.tagName).toBe('BUTTON');
      expect(tab.style.minWidth).toBe('24px');
      expect(tab.style.minHeight).toBe('24px');
      expect(tab.style.fontSize).toBe('9px');
      expect(tab.style.padding).toBe('3px 8px');
      expect(tab.style.textAlign).toBe('center');
    }
  });

  it("the current stage's tab is aria-pressed true and the others false", () => {
    render(<ViewSwitcher />);
    expect(pressed()).toEqual({ CANVAS: 'false', SYSTEM: 'false', WORK: 'true', BILLS: 'false' });
    expect(screen.getByRole('button', { pressed: true })).toHaveTextContent('WORK');

    fireEvent.click(screen.getByRole('button', { name: 'SYSTEM' }));
    expect(useStore.getState().mainViewer).toBe('system');
    expect(pressed()).toEqual({ CANVAS: 'false', SYSTEM: 'true', WORK: 'false', BILLS: 'false' });
    expect(screen.getByRole('button', { pressed: true })).toHaveTextContent('SYSTEM');

    fireEvent.click(screen.getByRole('button', { name: 'BILLS' }));
    expect(pressed()).toEqual({ CANVAS: 'false', SYSTEM: 'false', WORK: 'false', BILLS: 'true' });
  });

  it('the fixed placement keeps its root style', () => {
    const { container } = render(<ViewSwitcher />);
    const root = container.firstElementChild as HTMLElement;
    expect(root.style.position).toBe('fixed');
    expect(root.style.top).toBe('12px');
    expect(root.style.left).toBe('12px');
    expect(root.style.zIndex).toBe('25');
  });
});
