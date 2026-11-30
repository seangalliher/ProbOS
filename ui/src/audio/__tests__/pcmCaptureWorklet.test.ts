/**
 * AD-1378 (#1935) S1-H (S-4, P4): the PCM capture worklet takes channel 0 of its input and nothing else.
 * The worklet is plain JS run in AudioWorkletGlobalScope, so the two globals it needs are stubbed.
 */
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';

interface Processor {
  port: { postMessage: ReturnType<typeof vi.fn> };
  process(inputs: Float32Array[][]): boolean;
}

let Captured: (new () => Processor) | undefined;

class StubAudioWorkletProcessor {
  port = { postMessage: vi.fn() };
}

async function newProcessor(): Promise<Processor> {
  vi.resetModules();
  vi.stubGlobal('AudioWorkletProcessor', StubAudioWorkletProcessor);
  vi.stubGlobal('registerProcessor', (_name: string, processor: new () => Processor) => {
    Captured = processor;
  });
  // @ts-expect-error TS7016: the worklet is plain JS, loaded here for its side effect (registerProcessor).
  await import('../pcmCaptureWorklet.js');
  if (Captured === undefined) throw new Error('the worklet did not register a processor');
  return new Captured();
}

const BLOCK = 128;

/** Block `index` of a ramp: sample n of the stream is n / 1000, so the first 480 are known exactly. */
function ramp(index: number): Float32Array {
  return Float32Array.from({ length: BLOCK }, (_, i) => (index * BLOCK + i) / 1000);
}

beforeEach(() => {
  Captured = undefined;
});

afterEach(() => {
  vi.unstubAllGlobals();
});

describe('pcmCaptureWorklet', () => {
  it('registers under the name voiceActivity.ts constructs', async () => {
    const names: string[] = [];
    vi.resetModules();
    vi.stubGlobal('AudioWorkletProcessor', StubAudioWorkletProcessor);
    vi.stubGlobal('registerProcessor', (name: string) => { names.push(name); });
    // @ts-expect-error TS7016: the worklet is plain JS, loaded here for its side effect (registerProcessor).
    await import('../pcmCaptureWorklet.js');
    expect(names).toEqual(['pcm-capture']);
  });

  it('two_channel_input_forwards_channel_0_unchanged', async () => {
    const processor = await newProcessor();
    const expected = Float32Array.from({ length: 480 }, (_, i) => i / 1000);
    for (let block = 0; block < 4; block += 1) {
      const ch1 = new Float32Array(BLOCK).fill(-1);
      expect(processor.process([[ramp(block), ch1]])).toBe(true);
    }
    expect(processor.port.postMessage).toHaveBeenCalledTimes(1);
    const frame = processor.port.postMessage.mock.calls[0][0] as Float32Array;
    expect(frame).toBeInstanceOf(Float32Array);
    expect(frame).toHaveLength(480);
    expect(Array.from(frame)).toEqual(Array.from(expected));
    expect(Array.from(frame)).not.toContain(-1);
  });

  it('mono_input_forwards_frame', async () => {
    const processor = await newProcessor();
    const expected = Float32Array.from({ length: 480 }, (_, i) => i / 1000);
    for (let block = 0; block < 4; block += 1) processor.process([[ramp(block)]]);
    expect(processor.port.postMessage).toHaveBeenCalledTimes(1);
    expect(Array.from(processor.port.postMessage.mock.calls[0][0] as Float32Array)).toEqual(Array.from(expected));
  });

  it('keeps_the_remainder_for_the_next_frame', async () => {
    const processor = await newProcessor();
    for (let block = 0; block < 8; block += 1) processor.process([[ramp(block), new Float32Array(BLOCK).fill(-1)]]);
    // 8 blocks of 128 samples = 1024 samples: two frames of 480, 64 samples held back.
    expect(processor.port.postMessage).toHaveBeenCalledTimes(2);
    const second = processor.port.postMessage.mock.calls[1][0] as Float32Array;
    expect(Array.from(second)).toEqual(Array.from(Float32Array.from({ length: 480 }, (_, i) => (480 + i) / 1000)));
  });

  it('an_input_with_no_channel_posts_nothing_and_keeps_running', async () => {
    const processor = await newProcessor();
    expect(processor.process([[]])).toBe(true);
    expect(processor.process([])).toBe(true);
    expect(processor.port.postMessage).not.toHaveBeenCalled();
  });
});
