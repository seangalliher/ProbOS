/**
 * BF-1029 slice 3 (#1964): the class of an in-browser speech-model inference failure, and the status field
 * that carries it. The messages are the shapes the rules name: onnxruntime-web's run error, a WebAssembly
 * trap, a bare native exception (BF-1011 measured "1291151464" for whisper-medium.en) and a JavaScript
 * allocation error.
 */
import { describe, expect, it, vi } from 'vitest';
import { classifyInferenceError, isSttErrorClass } from '../sttErrorClass';
import {
  getTransformersSttStatus,
  onTransformersSttStatus,
  setTransformersSttStatus,
  _resetTransformersSttStatus,
} from '../transformersSttStatus';

const MEDIUM = 'Xenova/whisper-medium.en';
const ort = (code: number, text: string): Error =>
  new Error(`failed to call OrtRun(). ERROR_CODE: ${code}, ERROR_MESSAGE: ${text}`);

describe('BF-1029 S3 classifyInferenceError', () => {
  it.each<[string, unknown]>([
    ['an ORT run error naming bad_alloc', ort(6, 'std::bad_alloc')],
    ['a JavaScript allocation error', new RangeError('Array buffer allocation failed')],
    ['an Emscripten out-of-memory abort', new WebAssembly.RuntimeError('Aborted(OOM). Build with -sASSERTIONS for more info.')],
    ['an ORT allocator failure', ort(1, 'Failed to allocate memory for requested buffer of size 6553600')],
    ['a plain out-of-memory message', new Error('Out of memory')],
    ['a could-not-allocate message', new Error('could not allocate 268435456 bytes')],
    ['a thrown string naming bad_alloc', 'std::bad_alloc'],
  ])('E1 out-of-memory: %s', (_label, error) => {
    expect(classifyInferenceError(error)).toBe('out-of-memory');
  });

  it.each<[string, unknown]>([
    ['ORT code 9 (ORT_NOT_IMPLEMENTED) with no text', ort(9, '')],
    ['a missing kernel', ort(1, "Could not find an implementation for ConvInteger(10) node with name '/conv/ConvInteger'")],
    ['a not-implemented message', new Error('Operator Gelu is not implemented on this backend')],
    ['an unsupported data type', ort(2, 'Unsupported data type: float16')],
  ])('E2 unsupported-op: %s', (_label, error) => {
    expect(classifyInferenceError(error)).toBe('unsupported-op');
  });

  it.each<[string, unknown]>([
    ['a thrown number', 1291151464],
    ['an Error whose message is only the number', new Error('1291151464')],
  ])('E3 native-exception: %s', (_label, error) => {
    expect(classifyInferenceError(error)).toBe('native-exception');
  });

  it.each<[string, unknown]>([
    ['an ORT run error of another kind', ort(6, 'Non-zero status code returned while running Softmax node.')],
    ['a WebAssembly trap', new WebAssembly.RuntimeError('memory access out of bounds')],
  ])('E4 backend-error: %s', (_label, error) => {
    expect(classifyInferenceError(error)).toBe('backend-error');
  });

  it.each<[string, unknown]>([
    ['an Error of no known shape', new Error('controlled inference failure')],
    ['a thrown string of no known shape', 'boom'],
    ['null', null],
    ['undefined', undefined],
    ['an object with no message', {}],
    ['a non-string message', { message: 42 }],
    ['an object whose message getter throws', Object.defineProperty({}, 'message', { get: () => { throw new Error('getter'); } })],
  ])('E5 unknown: %s', (_label, error) => {
    expect(classifyInferenceError(error)).toBe('unknown');
  });

  it('E6 memory wins over ORT code 9', () => {
    expect(classifyInferenceError(ort(9, 'std::bad_alloc'))).toBe('out-of-memory');
  });

  it('E7 reads only the first 2000 characters of a message', () => {
    expect(classifyInferenceError(new Error(`${'x'.repeat(1980)} bad_alloc`))).toBe('out-of-memory');
    expect(classifyInferenceError(new Error(`${'x'.repeat(2000)} bad_alloc`))).toBe('unknown');
  });

  it('E8 isSttErrorClass accepts exactly the five classes', () => {
    for (const value of ['out-of-memory', 'unsupported-op', 'native-exception', 'backend-error', 'unknown']) {
      expect(isSttErrorClass(value)).toBe(true);
    }
    for (const value of ['OOM', 'Out-of-memory', '', undefined, null, 1, {}]) {
      expect(isSttErrorClass(value)).toBe(false);
    }
  });
});

describe('BF-1029 S3 the status field', () => {
  it('ST1 the status store tells its listeners when only the class changes', () => {
    _resetTransformersSttStatus();
    const listener = vi.fn();
    const unsubscribe = onTransformersSttStatus(listener);
    try {
      setTransformersSttStatus({ state: 'error', model: MEDIUM, failure: 'inference-failed' });
      expect(listener).toHaveBeenCalledTimes(1);
      setTransformersSttStatus({ state: 'error', model: MEDIUM, failure: 'inference-failed', errorClass: 'unknown' });
      expect(listener).toHaveBeenCalledTimes(2);
      expect(getTransformersSttStatus()).toEqual({
        state: 'error', model: MEDIUM, failure: 'inference-failed', errorClass: 'unknown',
      });
      setTransformersSttStatus({ state: 'error', model: MEDIUM, failure: 'inference-failed', errorClass: 'unknown' });
      expect(listener).toHaveBeenCalledTimes(2);
    } finally {
      unsubscribe();
      _resetTransformersSttStatus();
    }
  });
});
