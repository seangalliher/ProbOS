/* ProbOS HXI — Copy link tests (AD-1308 slice 2a, 6.6)
 *
 * Case 1 is the pure half: copyText (components/ui/clipboard.ts), which needs no
 * component, so it imports only that module. The room's Copy link control
 * itself (cases 2-5) is added to this file with the room, in M3.
 */
import { afterEach, describe, expect, it, vi } from 'vitest';

import { copyText } from '../../ui/clipboard';

// What the cases replace, put back exactly afterwards (jsdom defines neither).
const ORIGINAL_SECURE = Object.getOwnPropertyDescriptor(window, 'isSecureContext');
const ORIGINAL_CLIPBOARD = Object.getOwnPropertyDescriptor(navigator, 'clipboard');

function environment(secure: boolean, clipboard: unknown): void {
  Object.defineProperty(window, 'isSecureContext', { value: secure, configurable: true, writable: true });
  Object.defineProperty(navigator, 'clipboard', { value: clipboard, configurable: true, writable: true });
}

function restore(target: object, key: string, original: PropertyDescriptor | undefined): void {
  if (original) Object.defineProperty(target, key, original);
  else delete (target as Record<string, unknown>)[key];
}

afterEach(() => {
  restore(window, 'isSecureContext', ORIGINAL_SECURE);
  restore(navigator, 'clipboard', ORIGINAL_CLIPBOARD);
  vi.restoreAllMocks();
});

describe('Copy link', () => {
  it('6.6-1 copyText returns false outside a secure context and when clipboard is missing, true when writeText resolves, false when it rejects', async () => {
    const writeText = vi.fn<(text: string) => Promise<void>>().mockResolvedValue(undefined);

    // Outside a secure context the write is not even attempted.
    environment(false, { writeText });
    expect(await copyText('x')).toBe(false);
    expect(writeText).not.toHaveBeenCalled();

    // A secure context with no clipboard, or a clipboard without writeText.
    environment(true, undefined);
    expect(await copyText('x')).toBe(false);
    environment(true, {});
    expect(await copyText('x')).toBe(false);

    // It answers true only after the write has resolved.
    let confirm: () => void = () => undefined;
    const confirmed = new Promise<void>((resolve) => { confirm = resolve; });
    const slowWrite = vi.fn((_text: string) => confirmed);
    environment(true, { writeText: slowWrite });
    let answered = false;
    const answer = copyText('https://probos.example/#view=crew&agent=a1').then((value) => {
      answered = true;
      return value;
    });
    await new Promise<void>((resolve) => setTimeout(resolve, 0));
    expect(slowWrite).toHaveBeenCalledWith('https://probos.example/#view=crew&agent=a1');
    expect(answered).toBe(false);
    confirm();
    expect(await answer).toBe(true);

    // A write that resolves at once is true; a refused one (rejected, or thrown at the call) is false, logged and never thrown.
    environment(true, { writeText });
    expect(await copyText('x')).toBe(true);
    expect(writeText).toHaveBeenCalledWith('x');
    const warn = vi.spyOn(console, 'warn').mockImplementation(() => undefined);
    environment(true, { writeText: () => Promise.reject(new DOMException('denied', 'NotAllowedError')) });
    expect(await copyText('x')).toBe(false);
    environment(true, { writeText: () => { throw new Error('blocked by policy'); } });
    expect(await copyText('x')).toBe(false);
    expect(warn).toHaveBeenCalledTimes(2);
  });
});
