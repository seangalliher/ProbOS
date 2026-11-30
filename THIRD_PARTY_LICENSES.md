# Third-party licenses

ProbOS is distributed under the Apache License, Version 2.0. The following
third-party components are referenced or optionally used at runtime. None
of them is shipped as a bundled binary in this OSS repository — operators
install the relevant runtime/model files locally per the linked READMEs.

## openWakeWord (AD-705)

- Project: <https://github.com/dscripka/openWakeWord>
- Author: David Scripka
- License: Apache License, Version 2.0
- Used by: `ui/src/audio/wakeWord.ts`
- Installation: `ui/public/models/wake-word/README.md`
- License text: `ui/public/models/wake-word/LICENSE-openwakeword.txt`

## Silero VAD (AD-705)

- Project: <https://github.com/snakers4/silero-vad>
- Author: Silero Team
- License: MIT
- Used by: `ui/src/audio/wakeWord.ts`
- Installation: `ui/public/models/vad/README.md`
- License text: `ui/public/models/vad/LICENSE-silero.txt`

## ONNX Runtime Web (AD-705)

- Project: <https://github.com/microsoft/onnxruntime>
- Author: Microsoft
- License: MIT
- Used by: `ui/src/audio/wakeWord.ts` (lazy-loaded; optional dependency)
- Installation: `npm install --prefix ui onnxruntime-web`

## transformers.js (BF-301, BF-1008 batch F)

- Project: <https://github.com/huggingface/transformers.js> (`@huggingface/transformers` 4.3.2 on npm, pinned exactly)
- Author: Hugging Face
- License: Apache-2.0
- Used by: `ui/src/audio/transformersWorker.ts` (browser speech-to-text in a Web Worker); bundled into `ui/dist` by `npm run build`.
- Runtime downloads: model weights from the Hugging Face hub and the ONNX Runtime Web wasm (about 5.6 MB over the wire) from `cdn.jsdelivr.net`, both cached in the browser. Audio never leaves the browser.
- Node-only dependencies, not in `ui/dist`: `sharp` 0.35.6 (Apache-2.0) with its prebuilt libvips binaries `@img/sharp-libvips-*` 1.3.5 (LGPL-3.0-or-later), and `onnxruntime-node` 1.30.0 (MIT). The browser build (`dist/transformers.web.js`) does not import them. They are installed unmodified in `ui/node_modules` only, as the License policy below allows for weak copyleft.

## Picovoice Porcupine — REJECTED (license incompatibility)

Pattern-absorption only. The free tier requires an AccessKey, which is
incompatible with this OSS project's Apache-2.0 / no-paid-license posture.
See the wake-word disposition table in `prompts/WAVE-137-DISPATCH.md` §2.

---

When adding a new third-party component:

1. Classify the license against the policy below, and reject any
   paid-license dependency (see Porcupine above).
2. Add an entry above with the project URL, author, license, and pointer
   to local installation docs.
3. If the component ships a binary (model weights, ONNX file, etc.), do
   NOT bundle it in this repo — document operator-side installation.
4. Surface the disposition in the relevant build prompt's License posture
   section before drafting deliverables.

## License policy (Captain, 2026-10-25)

ProbOS stays Apache-2.0, so no copyleft code may become part of ProbOS
itself. Copyleft software can still be used across a clear boundary.

| License class | Allowed how |
|---|---|
| Permissive (MIT, Apache-2.0, BSD, CC0, ISC) | As a normal dependency. |
| Weak copyleft (LGPL, MPL-2.0) | As a normal dependency (pip / npm), **unmodified**, loaded at runtime, never copied into the repo. A modified file or library carries copyleft duties, so don't modify it. |
| Strong copyleft (GPL-2.0 / GPL-3.0) | **Only outside ProbOS:** run as a separate process (a subprocess, a local service or another machine), installed by the operator (the gitignored `tools/` pattern used for Piper, rhubarb and ffmpeg), and called across a process or network boundary. Never imported into the ProbOS process, vendored, linked or committed. |
| AGPL | Case by case, by the Captain. Default: consume an operator-run service over its API only; never modify and serve it. |
| Paid or key-gated licenses | Rejected. |

Also:

- **Keep the boundary arm's-length.** Two programs that exchange intimate
  internal data structures can count as one work despite a process
  boundary. A simple request/response API (audio in, audio out) is fine;
  a plugin built around a GPL program's internals is not.
- **Model weights are licensed separately from code.** Check them on their
  own: CC-BY needs attribution here; non-commercial weights are not used
  by default.
- **Record the disposition** in the build prompt's License posture section,
  including which boundary a copyleft component sits behind.

This is project policy, not legal advice.

## pypdf (AD-720a-1)

- Project: <https://github.com/py-pdf/pypdf>
- License: BSD-3-Clause
- Used by: `src/probos/cognitive/text_extractor.py` (`_extract_pdf`)
- Installed via `pyproject.toml` `[project.dependencies]`: `pypdf>=4.0`.

## python-docx (AD-720a-1)

- Project: <https://github.com/python-openxml/python-docx>
- License: MIT
- Used by: `src/probos/cognitive/text_extractor.py` (`_extract_docx`)
- Installed via `pyproject.toml` `[project.dependencies]`: `python-docx>=1.1`.

## openpyxl (AD-720a-1)

- Project: <https://foss.heptapod.net/openpyxl/openpyxl>
- License: MIT
- Used by: `src/probos/cognitive/text_extractor.py` (`_extract_xlsx`)
- Installed via `pyproject.toml` `[project.dependencies]`: `openpyxl>=3.1`.

## cryptography (AD-706f)

- Project: <https://github.com/pyca/cryptography>
- License: Apache-2.0 OR BSD-3-Clause (dual-licensed; verified via `pip show cryptography` License-Expression field)
- Version pinned: `cryptography>=50.0.2` (locked: 50.0.2; the security floor, #1881)
- Used by: `src/probos/tools/browser/credentials.py` (`cryptography.fernet.Fernet` for symmetric authenticated encryption of stored credentials)
- Installed via `pyproject.toml` `[project.dependencies]`: `cryptography>=50.0.2`.


## moondream (AD-742a)

- Project: <https://github.com/vikhyat/moondream>
- Author: vikhyat (Vikhyat Korrapati)
- License: Apache License, Version 2.0
- Model card: <https://huggingface.co/vikhyatk/moondream2>
- Used by: `src/probos/perception/consumer.py` `_describe` path as the
  default per-frame vision_fast model (`llm_model_vision_fast: moondream`)
- Installation: operator-pullable via `ollama pull moondream`. NOT bundled.


## facenet-pytorch (AD-742b)

- Project: <https://github.com/timesler/facenet-pytorch>
- Author: Tim Esler
- License: MIT (verified via `License :: OSI Approved :: MIT License` classifier and `LICENSE.md` shipped with the wheel)
- Pretrained weights: VGGFace2 / CASIA-WebFace, distributed by timesler/facenet-pytorch under Apache License 2.0
- Used by: `src/probos/perception/identity.py` (`IdentityResolver` — MTCNN face detection + InceptionResnetV1 face embedding)
- Installed via `pyproject.toml` `[project.dependencies]`: `facenet-pytorch>=2.5`.
- Privacy posture: only a 512-float embedding is persisted at `data/captain_identity.json`. Reference photo bytes are discarded after enrollment. File is gitignored.


## Silero VAD (AD-733c-7)

- Project: <https://github.com/snakers4/silero-vad>
- Authors: Silero Team (snakers4)
- License: MIT (https://github.com/snakers4/silero-vad/blob/master/LICENSE)
- Used by: `ui/src/audio/voiceActivity.ts` (lazy-loaded via existing `onnxruntime-web` resident dependency)
- Installation: operator-pullable via `./scripts/silero-vad-fetch.ps1`. Model bytes are NOT bundled in the repo (gitignored under `data/silero-vad/` via the existing `data/*` rule).
- Privacy posture: audio bytes never leave the browser. Only a boolean speech-detected event POSTs to `/api/perception/voice-activity`.


## whisper.cpp (AD-721b-3 / AD-705a)

- Project: <https://github.com/ggerganov/whisper.cpp>
- Author: Georgi Gerganov and contributors
- License: MIT (https://github.com/ggerganov/whisper.cpp/blob/master/LICENSE)
- Used by: `ui/src/audio/whisperLoader.ts` (AD-721b-3 lazy `<script>` injection of UMD glue) and `ui/src/audio/whisperStt.ts` (AD-705a offline STT).
- Installation: operator-pullable via `./scripts/whisper-tiny-en-fetch.ps1` (downloads `whisper.js` + `whisper.wasm`). Bytes are NOT bundled in the repo (gitignored under `data/whisper/` via the existing `data/*` rule).
- Privacy posture: audio bytes never leave the browser. Whisper inference runs in WASM; only the transcript string crosses the wire (via the existing `agent_chat` keyboard path).

## OpenAI Whisper (model weights — AD-705a)

- Project: <https://github.com/openai/whisper>
- Author: OpenAI
- License: MIT (https://github.com/openai/whisper/blob/main/LICENSE)
- Used by: `ui/src/audio/whisperLoader.ts` (AD-721b-3 loads `ggml-tiny.en.bin` — GGML conversion of the OpenAI Whisper tiny.en checkpoint).
- Installation: operator-pullable via `./scripts/whisper-tiny-en-fetch.ps1` (SHA-256 pinned). ~75 MB. Bytes are NOT bundled in the repo (gitignored under `data/whisper/`).
- Privacy posture: model weights live on the operator's disk; the browser fetches them from the same `/data/...` static route the Silero VAD model uses.

## openWakeWord (AD-705c)

- Project: <https://github.com/dscripka/openWakeWord>
- Author: David Scripka
- License: Apache 2.0 (https://github.com/dscripka/openWakeWord/blob/main/LICENSE)
- Used by: `src/probos/voice/wake_word_trainer.py` (Captain custom wake-word training pipeline) and the existing `ui/src/audio/wakeWord.ts` ONNX loader path (preferred `captain.onnx` over the stock community model).
- Installation: **NOT** in `pyproject.toml`. Operator runs `pip install openwakeword[training]` separately. The trainer honest-degrades (returns `WakeWordTrainingReport(status='error', error_message=...)`) when the import fails.
- Privacy posture: training audio NEVER leaves the local runtime. Samples land under `data/wake-word/training-samples/` (gitignored under `data/*`); deleted after train when `wake_word.retain_training_samples = False` (default).

## Kokoro speech: kokoro-onnx, Kokoro-82M, and its phonemizer (AD-738g)

- Projects: <https://github.com/thewh1teagle/kokoro-onnx> (kokoro-onnx 0.6.1, MIT), <https://huggingface.co/hexgrad/Kokoro-82M> (weights, Apache-2.0), <https://github.com/microsoft/onnxruntime> (MIT), <https://github.com/bootphon/phonemizer> (phonemizer 3.6.0, GPL-3.0-or-later per its package metadata), espeak-ng (GPL-3.0-or-later; bundled as `espeak-ng.dll` and `espeak-ng-data` by `espeakng-loader` 0.2.4, whose wheel ships no licence file).
- Used by: `scripts/kokoro_worker.py`, a ProbOS-authored worker that runs in a separate process. `src/probos/audio/tts/kokoro_backend.py` starts it through the resident voice service (`src/probos/audio/tts/resident.py`) and exchanges only text, a voice id and a speed in, and a WAV file path out (one JSON line each way). Since AD-738g S3a the worker may also leave `<wav>.timing.json` beside the WAV: phoneme symbols and times, which are data; `src/probos/avatars/phoneme_visemes.py` (standard library only) reads it.
- Installation: **not** in `pyproject.toml`. The operator runs `scripts/kokoro-fetch.ps1`, which makes a separate venv at `tools/kokoro/venv` (gitignored under `/tools/`) with `uv pip install kokoro-onnx==0.6.1`, and downloads `kokoro-v1.0.onnx` (325,532,387 B) and `voices-v1.0.bin` (28,214,398 B) from the kokoro-onnx release `model-files-v1.0`, SHA-256 pinned. With `-TimedModel` (AD-738g S3a, opt-in) it also downloads, SHA-256 pinned, release `model-files-v1.1`'s `kokoro-v1.0.onnx` (325,505,369 B; the same weights re-exported with a `duration` output), saved as `kokoro-v1.1.onnx` beside the first; it is used only when `tts.kokoro.model_path` names it. Both exports are Apache-2.0 Kokoro-82M weights; no new package or licence.
- License posture (policy above): the GPL components are installed by the operator, run only in that separate process and are never imported into the ProbOS process, vendored or committed. The worker runs from its own venv, which does not contain `probos` (the install script checks that it cannot import it); `python -I` only keeps `PYTHON*` variables, the user site and the script and working directories out. The ProbOS venv does not contain these packages. The boundary is a simple request/response exchange. The weights are Apache-2.0.

## Music host: pedalboard, sounddevice, PortAudio, numpy (AD-1378)

- Projects: <https://github.com/spotify/pedalboard> (pedalboard 0.9.26, GPL-3.0: its wheel's classifier and its `licenses/LICENSE` are the GNU GPL v3. It statically links JUCE 6, dual-licensed commercial and GPLv3, and the VST3 SDK bundled with JUCE, which Steinberg licenses under the GPLv3; its README also lists Rubber Band and FFTW (GPLv2 or newer), libmp3lame (LGPLv2, upgraded to GPLv3 for inclusion), libgsm (ISC) and dr_wav (public domain)), <https://github.com/spatialaudio/python-sounddevice> (sounddevice 0.5.6, MIT), <http://www.portaudio.com/> (PortAudio, by Ross Bencina and Phil Burk, MIT-style: the README of the PortAudio builds in sounddevice's Windows wheel says "MIT License", and the wheel ships no separate PortAudio licence file; the same README names Steinberg's ASIO API for the `*-asio.dll` builds without a licence text, which is **to confirm** before anyone enables ASIO: sounddevice loads those builds only when `SD_ENABLE_ASIO` is set, and the worker uses WASAPI only), <https://numpy.org/> (numpy 2.5.5, BSD-3-Clause: its wheel's `License-Expression` is `BSD-3-Clause AND 0BSD AND MIT AND Zlib AND CC0-1.0`, and its `LICENSE.txt` lists the DLL parts the Windows wheel bundles: OpenBLAS (BSD-3-Clause), LAPACK (BSD-3-Clause-Open-MPI) and the GCC runtime library (GPL-3.0-or-later WITH GCC-exception-3.1)). Each licence was read on 2026-11-29 from the installed wheels' metadata and licence files in the spike's venv.
- Used by: `scripts/musichost_worker.py`, a ProbOS-authored worker that runs in a separate process and imports these packages only inside its engine loader. `src/probos/audio/expressive/host_client.py` starts it (`python -I scripts/musichost_worker.py --host-config <host.json>`, from the operator's venv) and exchanges only note events (MIDI pitch, onset, duration, velocity, join), control curves by name and status, one JSON line each way. `scripts/musichost_smoke.py` runs in the ProbOS venv and reaches the worker only through that client.
- Installation: **not** in `pyproject.toml` (pedalboard and sounddevice are in no ProbOS dependency list; numpy is already one of ProbOS's own core dependencies there, `numpy>=2.0`, and the host's venv holds its own copy at the pinned version). The operator runs `scripts/musichost-fetch.ps1`, which makes a separate venv at `tools/musichost/venv` (gitignored under `/tools/`) with `uv pip install pedalboard==0.9.26 sounddevice==0.5.6 numpy==2.5.5` (the versions of the spike's venv, 2026-11-29), and writes `tools/musichost/host.example.json` if it is absent. It never writes `host.json` and downloads no plug-in.
- License posture (policy above): pedalboard, which is GPL-3.0, is installed by the operator, runs only in the worker's separate process and is reached only through that pipe; no module under `src/probos` imports pedalboard, sounddevice or numpy (AD-1378, D3), and the ProbOS venv contains neither pedalboard nor sounddevice (it has numpy, a permissive core dependency of ProbOS's own). The worker runs from its own venv, which does not contain `probos` (the install script checks that it cannot import it). The boundary is a simple request/response exchange of note events, control names and status, not a plug-in built around pedalboard's internals. sounddevice, PortAudio and numpy are permissive.
- Plug-ins: the Captain's plug-ins are his, installed by him and never bundled.