/* AD-1308 S3c M3a (6.4): useInsetProducer publishes the union of the elements it is given, under the edge it is given, after
 * every render, on a window resize and when an observed element resizes; it publishes null when nothing renders and on unmount,
 * never in a re-render's cleanup. jsdom has no layout, so the rects come from a getBoundingClientRect stub scoped to data-testid.
 * Every case puts back the stub, the globals, the document and every producer. */
import { act, cleanup, render } from '@testing-library/react';
import { useRef } from 'react';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';

import { INSET_PRODUCERS, getInsets, publishInset, subscribeInsets, useInsetProducer, type IndicatorRect, type InsetEdge } from '../indicatorInset';

let rects: Record<'a' | 'b', IndicatorRect>;
let rectSpy: ReturnType<typeof vi.spyOn> | undefined;
const windowSpies: Array<{ mockRestore: () => void }> = [];

function Probe({ edge = 'top', showA = true, showB = true, tick = 0 }: {
  edge?: InsetEdge; showA?: boolean; showB?: boolean; tick?: number;
}): React.JSX.Element {
  const a = useRef<HTMLDivElement>(null);
  const b = useRef<HTMLDivElement>(null);
  useInsetProducer('hearing', edge, () => [a.current, b.current]);
  return (
    <>
      {showA && <div ref={a} data-testid="a" data-tick={tick} />}
      {showB && <div ref={b} data-testid="b" />}
    </>
  );
}

beforeEach(() => {
  rects = {
    a: { top: 10, bottom: 50, left: 100, right: 300 },
    b: { top: 5, bottom: 40, left: 120, right: 400 },
  };
  const original = HTMLElement.prototype.getBoundingClientRect;
  rectSpy = vi.spyOn(HTMLElement.prototype, 'getBoundingClientRect').mockImplementation(function (this: HTMLElement) {
    const id = this.getAttribute('data-testid');
    const rect = id === 'a' || id === 'b' ? rects[id] : undefined;
    return rect
      ? { ...rect, x: rect.left, y: rect.top, width: rect.right - rect.left, height: rect.bottom - rect.top, toJSON: () => ({}) } as DOMRect
      : original.call(this);
  });
  INSET_PRODUCERS.forEach((producer) => publishInset(producer, null));
});

afterEach(() => {
  cleanup();
  rectSpy?.mockRestore();
  rectSpy = undefined;
  while (windowSpies.length > 0) windowSpies.pop()?.mockRestore();
  vi.unstubAllGlobals();
  INSET_PRODUCERS.forEach((producer) => publishInset(producer, null));
});

describe('useInsetProducer (S3c-D4)', () => {
  it('6.4-1 it publishes the union of the rendered elements with the given edge on mount', () => {
    render(<Probe edge="bottom" />);
    expect(getInsets().hearing).toEqual({ edge: 'bottom', rect: { top: 5, bottom: 50, left: 100, right: 400 } });
    expect(Object.keys(getInsets())).toEqual(['hearing']);
  });

  it('6.4-2 it republishes on window resize and when a re-render changes the edge', () => {
    const observed: Array<{ callback: () => void; targets: Element[]; disconnects: number }> = [];
    class FakeResizeObserver {
      record = { callback: () => {}, targets: [] as Element[], disconnects: 0 };
      constructor(callback: () => void) {
        this.record.callback = callback;
        observed.push(this.record);
      }
      observe(target: Element): void { this.record.targets.push(target); }
      unobserve(): void {}
      disconnect(): void { this.record.disconnects += 1; }
    }
    vi.stubGlobal('ResizeObserver', FakeResizeObserver);
    const added = vi.spyOn(window, 'addEventListener');
    const removed = vi.spyOn(window, 'removeEventListener');
    windowSpies.push(added, removed);
    const resizeHandlers = (spy: typeof added): unknown[] => spy.mock.calls.filter(([type]) => type === 'resize').map(([, handler]) => handler);

    const view = render(<Probe edge="top" />);
    expect(getInsets().hearing?.rect).toEqual({ top: 5, bottom: 50, left: 100, right: 400 });
    expect(resizeHandlers(added)).toHaveLength(1);
    expect(resizeHandlers(removed)).toHaveLength(0);
    expect(observed).toHaveLength(1);
    expect(observed[0].targets.map((target) => target.getAttribute('data-testid'))).toEqual(['a', 'b']);

    rects.a = { ...rects.a, bottom: 80 };
    act(() => { window.dispatchEvent(new Event('resize')); });
    expect(getInsets().hearing?.rect.bottom).toBe(80);

    rects.b = { ...rects.b, right: 450 };
    act(() => observed[0].callback());
    expect(getInsets().hearing?.rect.right).toBe(450);

    view.rerender(<Probe edge="bottom" />);
    expect(getInsets().hearing).toEqual({ edge: 'bottom', rect: { top: 5, bottom: 80, left: 100, right: 450 } });
    expect(observed[0].disconnects).toBe(1);
    expect(observed).toHaveLength(2);
    expect(resizeHandlers(added)).toHaveLength(2);
    expect(resizeHandlers(removed)).toEqual([resizeHandlers(added)[0]]);
    expect(resizeHandlers(added)[1]).not.toBe(resizeHandlers(added)[0]);

    view.unmount();
    expect(observed[1].disconnects).toBe(1);
    expect(resizeHandlers(removed)).toEqual(resizeHandlers(added));

    const listener = vi.fn();
    const unsubscribe = subscribeInsets(listener);
    try {
      rects.a = { top: 1, bottom: 2, left: 3, right: 4 };
      act(() => { window.dispatchEvent(new Event('resize')); });
      expect(listener).not.toHaveBeenCalled();
      expect(getInsets().hearing).toBeUndefined();
    } finally {
      unsubscribe();
    }
  });

  it('6.4-3 with no rendered element it publishes null; unmount publishes null; a re-render publishes null at no point (the notifications are counted)', () => {
    const view = render(<Probe showA={false} showB={false} />);
    expect(getInsets().hearing).toBeUndefined();

    view.rerender(<Probe />);
    expect(getInsets().hearing).toBeDefined();
    const listener = vi.fn();
    const unsubscribe = subscribeInsets(listener);
    try {
      for (let tick = 1; tick <= 3; tick += 1) view.rerender(<Probe tick={tick} />);
      expect(listener).not.toHaveBeenCalled();
      expect(getInsets().hearing).toBeDefined();

      view.rerender(<Probe showA={false} showB={false} />);
      expect(listener).toHaveBeenCalledTimes(1);
      expect(getInsets().hearing).toBeUndefined();

      view.rerender(<Probe />);
      expect(listener).toHaveBeenCalledTimes(2);
      expect(getInsets().hearing).toBeDefined();

      view.unmount();
      expect(listener).toHaveBeenCalledTimes(3);
      expect(getInsets().hearing).toBeUndefined();
    } finally {
      unsubscribe();
    }
  });

  it('6.4-4 a non-finite measured rect publishes absence', () => {
    rects.a = { ...rects.a, top: Number.NaN };
    const view = render(<Probe showB={false} />);
    expect(getInsets().hearing).toBeUndefined();

    view.rerender(<Probe />);
    expect(getInsets().hearing).toBeUndefined();

    rects.a = { top: 10, bottom: 50, left: 100, right: 300 };
    act(() => { window.dispatchEvent(new Event('resize')); });
    expect(getInsets().hearing?.rect).toEqual({ top: 5, bottom: 50, left: 100, right: 400 });
    rects.b = { ...rects.b, left: Number.NEGATIVE_INFINITY };
    act(() => { window.dispatchEvent(new Event('resize')); });
    expect(getInsets().hearing).toBeUndefined();
  });
});
