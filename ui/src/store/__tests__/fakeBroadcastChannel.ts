type Listener = (event: MessageEvent) => void;
const buses = new Map<string, Set<FakeBroadcastChannel>>();

/** One instance per document; instances that share a name are tabs of one browser profile at one address.
 *  Delivery follows the HTML standard: a structured clone, never to the posting object, after the current turn
 *  (a microtask here, so a test settles quickly). */
export class FakeBroadcastChannel {
  static reset(): void { buses.clear(); }
  static openCount(name: string): number { return buses.get(name)?.size ?? 0; }
  readonly name: string;
  onmessage: Listener | null = null;
  private readonly listeners = new Set<Listener>();
  private closed = false;
  constructor(name: string) {
    this.name = name;
    const bus = buses.get(name) ?? new Set<FakeBroadcastChannel>();
    bus.add(this);
    buses.set(name, bus);
  }
  postMessage(data: unknown): void {
    if (this.closed) throw new DOMException('The channel is closed', 'InvalidStateError');
    const copy = structuredClone(data);
    for (const other of buses.get(this.name) ?? []) {
      if (other !== this) queueMicrotask(() => other.deliver(copy));
    }
  }
  addEventListener(type: string, listener: Listener): void { if (type === 'message') this.listeners.add(listener); }
  removeEventListener(type: string, listener: Listener): void { if (type === 'message') this.listeners.delete(listener); }
  close(): void { this.closed = true; buses.get(this.name)?.delete(this); }
  private deliver(data: unknown): void {
    if (this.closed) return;
    const event = new MessageEvent('message', { data });
    this.onmessage?.(event);
    for (const listener of [...this.listeners]) listener(event);
  }
}
