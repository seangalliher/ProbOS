# Wake-word ONNX models (AD-705)

The wake-word voice loop (`ui/src/audio/wakeWord.ts`) lazy-loads an
[openWakeWord](https://github.com/dscripka/openWakeWord) ONNX model from this
directory at runtime. The model file is **NOT bundled** in the OSS repository:
it is operator-installed so the OSS image stays small and license-clean.

## Recommended model

`hey_jarvis_v0.1.onnx` (or any small openWakeWord stock model). The "Computer"
label in the HXI is independent of the underlying model — the user-visible
wake phrase is configured in `ui/src/audio/wakeWord.router.ts`
(`STATIC_WAKE_PHRASES`) and the substring-match fallback uses that list
verbatim.

## Installation

1. Download the ONNX model from
   <https://github.com/dscripka/openWakeWord/tree/main/openwakeword/resources/models>.
2. Place it as `ui/public/models/wake-word/<model>.onnx`.
3. Install the runtime: `npm install --prefix ui onnxruntime-web`.

## Fallback

The wake-word loop runs a Tier-2 substring-match fallback over continuous
browser SpeechRecognition. It does so even when a model file is present: the
in-browser detector's inference is not implemented, so `_loadOnnxRuntime`
returns false. In the fallback the browser's recognizer hears everything,
before the wake phrase too, and some browsers send that audio to their vendor.
The indicator says so in every fallback state (BF-1104): "Wake word on browser
speech recognition (offline detector not running); some browsers send all it
hears to their vendor".

## License

`hey_jarvis_v0.1.onnx` and other openWakeWord stock models are released under
Apache-2.0 by David Scripka. See `LICENSE-openwakeword.txt` in this directory.
