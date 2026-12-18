/**
 * BF-1029 slice 3 (#1964) — the class of an in-browser speech-model inference failure.
 *
 * The worker (./transformersWorker) classifies the error its pipeline call threw and posts only the class, one
 * of a fixed set; the error's own text never leaves the worker (BF-1011 A1). ./transformersStt keeps a posted
 * class only when it is one of the set. A leaf module, so both can import it and it can be tested directly,
 * as ./transcriptFilter is.
 *
 * What the rules read:
 * - onnxruntime-web reports a failed run as an Error whose message ends
 *   "ERROR_CODE: <n>, ERROR_MESSAGE: <text>" (lib/wasm/wasm-utils.ts, checkLastError); <n> is an
 *   OrtErrorCode, and 9 is ORT_NOT_IMPLEMENTED (include/onnxruntime/core/session/onnxruntime_error_code.h).
 * - A native exception the WASM build does not convert reaches JavaScript as a bare number, or as an Error
 *   whose message is only that number: BF-1011 measured "1291151464" for Xenova/whisper-medium.en.
 * - A WebAssembly trap is a WebAssembly.RuntimeError, whose name is "RuntimeError".
 */
import type { TransformersSttErrorClass } from './transformersSttStatus';

const ERROR_CLASSES: readonly TransformersSttErrorClass[] = [
  'out-of-memory', 'unsupported-op', 'native-exception', 'backend-error', 'unknown',
];
/** Only the first this-many characters of a message are read. */
const MESSAGE_SCAN_LIMIT = 2000;
const MEMORY_PATTERN = /out of memory|bad_alloc|allocation failed|failed to allocate|could not allocate|aborted\(oom\)/i;
const UNSUPPORTED_PATTERN = /not implemented|could not find an implementation|unsupported/i;
const ORT_CODE_PATTERN = /ERROR_CODE: (\d+)/;
const ORT_NOT_IMPLEMENTED = 9;
const NATIVE_POINTER_PATTERN = /^\d+$/;

/** True for exactly the five classes. */
export function isSttErrorClass(value: unknown): value is TransformersSttErrorClass {
  return typeof value === 'string' && (ERROR_CLASSES as readonly string[]).includes(value);
}

/** The class of what a pipeline call threw. The first rule that matches wins: memory, then an unsupported
 *  operation, then a bare native exception, then any other ORT error or WebAssembly trap; anything else is
 *  unknown. Never throws: the worker calls it while completing the job. */
export function classifyInferenceError(error: unknown): TransformersSttErrorClass {
  if (typeof error === 'number') return 'native-exception';
  let name: unknown;
  let raw: unknown = error;
  if (typeof error === 'object' && error !== null) {
    try {
      ({ name, message: raw } = error as { name?: unknown; message?: unknown });
    } catch {
      return 'unknown'; // a throwing getter: the worker must still complete the job
    }
  }
  const message = typeof raw === 'string' ? raw.slice(0, MESSAGE_SCAN_LIMIT) : '';
  if (MEMORY_PATTERN.test(message)) return 'out-of-memory';
  const code = ORT_CODE_PATTERN.exec(message);
  if ((code !== null && Number(code[1]) === ORT_NOT_IMPLEMENTED) || UNSUPPORTED_PATTERN.test(message)) return 'unsupported-op';
  if (NATIVE_POINTER_PATTERN.test(message.trim())) return 'native-exception';
  if (code !== null || name === 'RuntimeError') return 'backend-error';
  return 'unknown';
}
