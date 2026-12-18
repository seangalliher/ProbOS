/** BF-1029 slice 2 (#1964): the speech-model preload registry (File 2 of the build prompt, section 4).
 *
 * The real ``../speechModelPreload`` with loaders written here. ``../transformersStt`` is not imported, so no
 * other loader is registered. Each case removes what it registered. The first line of each case's comment names
 * the case; the second, its premise.
 */
import { afterEach, describe, expect, it, vi } from 'vitest';
import { registerSpeechModelPreloader, requestSpeechModelPreload } from '../speechModelPreload';

const removers: Array<() => void> = [];

function register(loader: () => void): () => void {
  const remove = registerSpeechModelPreloader(loader);
  removers.push(remove);
  return remove;
}

afterEach(() => {
  for (const remove of removers.splice(0).reverse()) remove();
  vi.restoreAllMocks();
});

describe('BF-1029 S2 the speech-model preload registry', () => {
  // L1 (§4): a request with no loader registered does nothing and does not throw.
  // Premise: a registered loader runs on a request, so the registry is live before the loader is removed.
  it('a_request_with_no_loader_registered_does_nothing', () => {
    const warn = vi.spyOn(console, 'warn').mockImplementation(() => {});
    const loader = vi.fn();
    const remove = register(loader);
    requestSpeechModelPreload();
    expect(loader, 'the registered loader ran').toHaveBeenCalledTimes(1);

    remove();
    expect(() => requestSpeechModelPreload()).not.toThrow();
    expect(loader).toHaveBeenCalledTimes(1);
    expect(warn).not.toHaveBeenCalled();
  });

  // L2 (§4): a registered loader runs once per request.
  // Premise: the loader has not run before the first request.
  it('a_registered_loader_runs_once_per_request', () => {
    const warn = vi.spyOn(console, 'warn').mockImplementation(() => {});
    const loader = vi.fn();
    register(loader);
    expect(loader).not.toHaveBeenCalled();

    requestSpeechModelPreload();
    requestSpeechModelPreload();
    expect(loader).toHaveBeenCalledTimes(2);
    expect(warn).not.toHaveBeenCalled();
  });

  // L3 (§4): a loader that throws is logged once and the request returns normally.
  // Premise: the loader ran, so the throw happened inside the request.
  it('a_throwing_loader_is_logged_and_the_request_does_not_throw', () => {
    const warn = vi.spyOn(console, 'warn').mockImplementation(() => {});
    const loader = vi.fn(() => { throw new Error('worker factory failed'); });
    register(loader);

    expect(() => requestSpeechModelPreload()).not.toThrow();
    expect(loader, 'the loader ran and threw').toHaveBeenCalledTimes(1);
    expect(warn).toHaveBeenCalledTimes(1);
    expect(warn).toHaveBeenCalledWith('Speech model preload failed; the next mic press tries again.');
  });

  // L4 (§4): removing an earlier registration keeps the later one.
  // Premise: while both are registered, a request runs the later loader only.
  it('removing_an_earlier_registration_keeps_the_later_one', () => {
    const earlier = vi.fn();
    const later = vi.fn();
    const removeEarlier = register(earlier);
    const removeLater = register(later);
    requestSpeechModelPreload();
    expect(later, 'the later loader runs').toHaveBeenCalledTimes(1);
    expect(earlier).not.toHaveBeenCalled();

    removeEarlier();
    requestSpeechModelPreload();
    expect(later).toHaveBeenCalledTimes(2);
    removeLater();
    requestSpeechModelPreload();
    expect(later).toHaveBeenCalledTimes(2);
    expect(earlier).not.toHaveBeenCalled();
  });
});
