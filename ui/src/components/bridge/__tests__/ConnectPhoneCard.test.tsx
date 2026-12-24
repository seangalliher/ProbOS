/**
 * AD-708f: ConnectPhoneCard tests.
 *
 * BF-287: real ``useSettingsStore`` slice (not MagicMock). The store is seeded
 * directly. `window.location.port` is stubbed to make the client-side URL
 * deterministic. The copy cases replace `navigator.clipboard`, and through
 * `browser` also `window.isSecureContext`. BF-1121's cases replace
 * `console.warn`, and two of them use fake timers.
 */
import { describe, it, expect, beforeEach, afterEach, vi } from 'vitest';
import { render, screen, fireEvent, cleanup, waitFor, act } from '@testing-library/react';

import ConnectPhoneCard from '../ConnectPhoneCard';
import { useSettingsStore } from '../../../store/useSettingsStore';

const ORIGINAL_LOCATION = window.location;
const ORIGINAL_CLIPBOARD = navigator.clipboard;
const ORIGINAL_SECURE = Object.getOwnPropertyDescriptor(window, 'isSecureContext');

/** The browser's side of a copy: whether the page is a secure context, and its clipboard. */
function browser(secure: boolean, clipboard: unknown): void {
  Object.defineProperty(window, 'isSecureContext', { value: secure, configurable: true, writable: true });
  Object.defineProperty(navigator, 'clipboard', { value: clipboard, configurable: true, writable: true });
}

function seed(snapshot: any): void {
  useSettingsStore.setState({ snapshot, loaded: true } as any);
}

beforeEach(() => {
  useSettingsStore.setState({ snapshot: null, loaded: false } as any);
  // Stub the port so the client-side URL is deterministic (the component only
  // reads `window.location.port`).
  Object.defineProperty(window, 'location', {
    value: { ...window.location, port: '18900' },
    configurable: true,
    writable: true,
  });
});

afterEach(() => {
  cleanup();
  vi.restoreAllMocks();
  Object.defineProperty(window, 'location', {
    value: ORIGINAL_LOCATION,
    configurable: true,
    writable: true,
  });
  Object.defineProperty(navigator, 'clipboard', {
    value: ORIGINAL_CLIPBOARD,
    configurable: true,
    writable: true,
  });
  if (ORIGINAL_SECURE) Object.defineProperty(window, 'isSecureContext', ORIGINAL_SECURE);
  else delete (window as unknown as Record<string, unknown>).isSecureContext;
  useSettingsStore.setState({ snapshot: null, loaded: false } as any);
});

describe('ConnectPhoneCard (AD-708f)', () => {
  it('renders the .local address when discovery is enabled', () => {
    seed({ config: { discovery: { enabled: true, hostname: 'probos' } } });
    render(<ConnectPhoneCard />);
    expect(screen.getByTestId('connect-phone-card')).toBeTruthy();
    const url = screen.getByTestId('connect-phone-url').textContent ?? '';
    expect(url).toContain('http://probos.local');
    expect(url).toContain(':18900');
  });

  it('is absent when discovery is disabled', () => {
    seed({ config: { discovery: { enabled: false, hostname: 'probos' } } });
    render(<ConnectPhoneCard />);
    expect(screen.queryByTestId('connect-phone-card')).toBeNull();
  });

  it('is absent when the snapshot is null (byte-identical-off)', () => {
    useSettingsStore.setState({ snapshot: null, loaded: false } as any);
    render(<ConnectPhoneCard />);
    expect(screen.queryByTestId('connect-phone-card')).toBeNull();
  });

  it('copy button writes the URL to the clipboard', async () => {
    const writeText = vi.fn().mockResolvedValue(undefined);
    browser(true, { writeText });
    seed({ config: { discovery: { enabled: true, hostname: 'probos' } } });
    render(<ConnectPhoneCard />);
    fireEvent.click(screen.getByTestId('connect-phone-copy'));
    // onCopy is async; flush the microtask queue before asserting.
    await Promise.resolve();
    expect(writeText).toHaveBeenCalledWith('http://probos.local:18900');
  });

  it('does not throw when navigator.clipboard is undefined', () => {
    Object.defineProperty(navigator, 'clipboard', {
      value: undefined,
      configurable: true,
      writable: true,
    });
    seed({ config: { discovery: { enabled: true, hostname: 'probos' } } });
    render(<ConnectPhoneCard />);
    expect(() => fireEvent.click(screen.getByTestId('connect-phone-copy'))).not.toThrow();
  });
});

// BF-1121 (#2034 F28): the check mark shows only when the browser confirmed the copy; otherwise the card says so.
describe('BF-1121 the copy says what the browser did', () => {
  const NOT_COPIED = 'The browser did not copy the address. Select it and copy it by hand.';
  const copyButton = () => screen.getByTestId('connect-phone-copy');
  /** The shapes the copy button draws: the check mark is one path, the copy glyph two rects. */
  const drawn = () => Array.from(copyButton().querySelectorAll('svg > *'), (shape) => shape.tagName);
  const CHECK = ['path'];
  const COPY = ['rect', 'rect'];

  /** A secure page whose clipboard confirms every write. */
  function browserConfirms() {
    const writeText = vi.fn().mockResolvedValue(undefined);
    browser(true, { writeText });
    return writeText;
  }

  beforeEach(() => {
    vi.spyOn(console, 'warn').mockImplementation(() => undefined);
    seed({ config: { discovery: { enabled: true, hostname: 'probos' } } });
  });

  const ROWS: Array<[string, boolean, () => void]> = [
    ['a page with no clipboard (an http address on the LAN)', false, () => undefined],
    ['a write the browser refuses', true, () => undefined],
    ['a write the browser refuses while the console throws', true, () => { throw new Error('no console'); }],
  ];

  it.each(ROWS)('C-1 %s: the card says so and shows no check mark', async (_label, secure, warn) => {
    vi.spyOn(console, 'warn').mockImplementation(warn);
    const writeText = vi.fn().mockRejectedValue(new DOMException('denied', 'NotAllowedError'));
    browser(secure, secure ? { writeText } : undefined);
    render(<ConnectPhoneCard />);
    expect(drawn()).toEqual(COPY);
    fireEvent.click(copyButton());
    expect(writeText).toHaveBeenCalledTimes(secure ? 1 : 0);
    expect((await screen.findByTestId('connect-phone-copy-status')).textContent?.trim()).toBe(NOT_COPIED);
    expect(drawn()).toEqual(COPY);
  });

  it('C-2 a copy that works after one that did not removes the text and shows the check mark', async () => {
    browser(false, undefined);
    render(<ConnectPhoneCard />);
    fireEvent.click(copyButton());
    expect(await screen.findByTestId('connect-phone-copy-status')).toBeInTheDocument();
    const writeText = browserConfirms();
    fireEvent.click(copyButton());
    expect(writeText).toHaveBeenCalledTimes(1);
    await waitFor(() => expect(drawn()).toEqual(CHECK));
    expect(screen.queryByTestId('connect-phone-copy-status')).toBeNull();
  });

  it('C-3 a copy that fails right after one that worked removes the check mark', async () => {
    const writeText = browserConfirms();
    render(<ConnectPhoneCard />);
    fireEvent.click(copyButton());
    expect(writeText).toHaveBeenCalledTimes(1);
    await waitFor(() => expect(drawn()).toEqual(CHECK));
    browser(false, undefined);
    fireEvent.click(copyButton());
    expect(await screen.findByTestId('connect-phone-copy-status')).toBeInTheDocument();
    expect(drawn()).toEqual(COPY);
  });

  it('C-4 an earlier copy that ends after a later one changes nothing', async () => {
    const writes: Array<{ resolve: () => void; reject: (reason: unknown) => void }> = [];
    const writeText = vi.fn(() => new Promise<void>((resolve, reject) => { writes.push({ resolve, reject }); }));
    browser(true, { writeText });
    render(<ConnectPhoneCard />);
    try {
      fireEvent.click(copyButton());
      fireEvent.click(copyButton());
      expect(writeText).toHaveBeenCalledTimes(2);
      writes[1].reject(new DOMException('denied', 'NotAllowedError'));
      expect(await screen.findByTestId('connect-phone-copy-status')).toBeInTheDocument();
      await act(async () => {
        writes[0].resolve();
        await new Promise((resolve) => { setTimeout(resolve, 0); });
      });
      expect(screen.getByTestId('connect-phone-copy-status')).toBeInTheDocument();
      expect(drawn()).toEqual(COPY);
    } finally {
      writes.forEach((write) => { write.resolve(); });
    }
  });

  describe("the check mark's 1.5 s", () => {
    beforeEach(() => { vi.useFakeTimers(); });
    afterEach(() => { vi.useRealTimers(); });

    const elapse = (ms: number) => act(async () => { await vi.advanceTimersByTimeAsync(ms); });

    it('C-5 each copy that works shows its check mark for 1.5 s', async () => {
      const writeText = browserConfirms();
      render(<ConnectPhoneCard />);
      fireEvent.click(copyButton());
      await elapse(0);
      expect(drawn()).toEqual(CHECK);
      await elapse(1000);
      fireEvent.click(copyButton());
      await elapse(0);
      expect(writeText).toHaveBeenCalledTimes(2);
      await elapse(1499);
      expect(drawn()).toEqual(CHECK);
      await elapse(1);
      expect(drawn()).toEqual(COPY);
    });

    it('C-6 a card that goes away while its check mark shows leaves no timer', async () => {
      browserConfirms();
      const { unmount } = render(<ConnectPhoneCard />);
      fireEvent.click(copyButton());
      await elapse(0);
      expect(drawn()).toEqual(CHECK);
      expect(vi.getTimerCount()).toBe(1);
      unmount();
      expect(vi.getTimerCount()).toBe(0);
    });
  });
});

describe('ConnectPhoneCard QR (AD-708f-1)', () => {
  it('renders a scannable QR (inline svg, not canvas) when discovery is enabled', () => {
    seed({ config: { discovery: { enabled: true, hostname: 'probos' } } });
    render(<ConnectPhoneCard />);
    const qr = screen.getByTestId('connect-phone-qr');
    expect(qr).toBeTruthy();
    expect(qr.querySelector('svg')).toBeTruthy();
    expect(qr.querySelector('canvas')).toBeNull();
  });

  it('the QR is absent when discovery is disabled', () => {
    seed({ config: { discovery: { enabled: false, hostname: 'probos' } } });
    render(<ConnectPhoneCard />);
    expect(screen.queryByTestId('connect-phone-qr')).toBeNull();
  });
});
