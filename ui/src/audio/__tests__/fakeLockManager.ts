/** BF-1027 (#1961): a Web Locks fake for the call speaker election. One instance stands for one browser
 *  profile at one address; coordinators that share it act as tabs. Grants run on a microtask, and
 *  `pauseGrants()` / `resumeGrants()` hold them so an in-flight takeover can be observed. Not a test file. */
type Callback = (lock: Lock | null) => unknown;
interface Entry { name: string; cb: Callback; resolve: (v: unknown) => void; reject: (r: unknown) => void }
interface Held { name: string; done: boolean; reject: (r: unknown) => void }

export interface FakeLocks {
  manager: LockManager;
  held(name: string): number;
  queued(name: string): number;
  readonly aborted: number;
  pauseGrants(): void;
  resumeGrants(): void;
}

export function fakeLockManager(): FakeLocks {
  const held = new Map<string, Held>();
  const queue: Entry[] = [];
  let aborted = 0;
  let paused: (() => void)[] | null = null;
  const abortError = (): DOMException => new DOMException('The lock request is aborted', 'AbortError');
  const schedule = (run: () => void): void => { if (paused) paused.push(run); else queueMicrotask(run); };
  const pump = (name: string): void => {
    if (held.has(name)) return;
    const index = queue.findIndex(entry => entry.name === name);
    if (index >= 0) grant(queue.splice(index, 1)[0]);
  };
  const finish = (record: Held, settle: () => void): void => {
    if (record.done) return; // stolen: already rejected
    record.done = true;
    if (held.get(record.name) === record) held.delete(record.name);
    settle();
    pump(record.name);
  };
  function grant(entry: Entry): void {
    const record: Held = { name: entry.name, done: false, reject: entry.reject };
    held.set(entry.name, record);
    schedule(() => {
      let result: unknown;
      try { result = entry.cb({ name: entry.name, mode: 'exclusive' } as Lock); }
      catch (error) { finish(record, () => entry.reject(error)); return; }
      Promise.resolve(result).then(
        value => finish(record, () => entry.resolve(value)),
        error => finish(record, () => entry.reject(error)),
      );
    });
  }
  const manager = {
    request(name: string, options: LockOptions, cb: Callback): Promise<unknown> {
      return new Promise((resolve, reject) => {
        // BF-1027 R1: the option sets the browser refuses, and a signal already aborted (W3C Web Locks, request()).
        if ((options.steal && options.ifAvailable) || (options.signal && (options.steal || options.ifAvailable))) {
          reject(new DOMException('The lock request options are not supported together', 'NotSupportedError'));
          return;
        }
        if (options.signal?.aborted) { reject(abortError()); return; }
        const entry: Entry = { name, cb, resolve, reject };
        if (options.steal) {
          const current = held.get(name);
          if (current) { current.done = true; held.delete(name); current.reject(abortError()); }
          grant(entry);
          return;
        }
        if (held.has(name) || queue.some(q => q.name === name)) {
          if (options.ifAvailable) {
            schedule(() => { Promise.resolve().then(() => cb(null)).then(resolve, reject); });
            return;
          }
          options.signal?.addEventListener('abort', () => {
            const index = queue.indexOf(entry);
            if (index >= 0) { queue.splice(index, 1); aborted += 1; reject(abortError()); }
          }, { once: true });
          queue.push(entry);
          return;
        }
        grant(entry);
      });
    },
    query: async () => ({
      held: [...held.keys()].map(name => ({ name, mode: 'exclusive' as const })),
      pending: queue.map(entry => ({ name: entry.name, mode: 'exclusive' as const })),
    }),
  } as unknown as LockManager;
  return {
    manager,
    held: name => (held.has(name) ? 1 : 0),
    queued: name => queue.filter(entry => entry.name === name).length,
    get aborted() { return aborted; },
    pauseGrants: () => { paused ??= []; },
    resumeGrants: () => { const runs = paused ?? []; paused = null; runs.forEach(run => queueMicrotask(run)); },
  };
}
