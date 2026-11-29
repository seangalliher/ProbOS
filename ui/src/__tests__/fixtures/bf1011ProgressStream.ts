// BF-1011 A2: the recorded transformers.js 3.8.1 load of Xenova/whisper-small.en (producer values).
import raw from './bf1011_progress_stream_whisper_small.json?raw';

export const RECORDED_MODEL = 'Xenova/whisper-small.en';
const recorded = (JSON.parse(raw) as { events: Array<Record<string, unknown>> }).events;

/** The events in recorded order, without `t`, with `name`/`model` re-pointed at `model` when present. */
export function recordedWhisperLoad(model: string = RECORDED_MODEL): Array<Record<string, unknown>> {
  return recorded.map(({ t: _t, ...event }) => ({
    ...event,
    ...(event.name !== undefined ? { name: model } : {}),
    ...(event.model !== undefined ? { model } : {}),
  }));
}
