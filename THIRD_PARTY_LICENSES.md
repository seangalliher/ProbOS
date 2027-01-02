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

## markdown-it-py (AD-1428 S4)

- Project: <https://github.com/executablebooks/markdown-it-py>
- Author: Chris Sewell
- License: MIT
- Used by: `src/probos/cognitive/hidden_profile_probe.py` (`_own_lines`, its `commonmark` preset parser) and `src/probos/cognitive/quiet_voices.py` (`_words`, the same preset; AD-1460)
- Installed via `pyproject.toml` `[project.dependencies]`: `markdown-it-py>=2.2.0` (already installed as a required dependency of `rich`).

## meteorjson and meteorjson-orjson (BF-1037 S6, #2029)

- Project: <https://github.com/trailofbits/meteorjson> (PyPI `meteorjson` 3.13.0 and `meteorjson-orjson` 0.1.0, both released 2026-12-09)
- Author: Trail of Bits; a temporary fork of orjson, maintained to 2027-05-31 (its README)
- License: `meteorjson` is `MPL-2.0 AND (Apache-2.0 OR MIT)` (PyPI licence expression; licence files `LICENSE-MPL-2.0`, `LICENSE-APACHE`, `LICENSE-MIT`); `meteorjson-orjson` is `MPL-2.0`. Weak copyleft: used unmodified as a normal dependency, as the License policy above allows; no file of either is copied into this repository.
- Used by: no ProbOS module imports either. `meteorjson-orjson` installs a startup file, `meteorjson_orjson_startup.pth`, whose import hook makes `import orjson` load `meteorjson`; chromadb (`chromadb/api/base_http_client.py`) and discord.py (`discord/utils.py`, with the `discord` extra) import orjson.
- Installed via `pyproject.toml` `[project.dependencies]`: `meteorjson[orjson]>=3.13.0,<4`, with `[tool.uv] exclude-dependencies = ["orjson"]` keeping upstream orjson out of `uv.lock`.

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
- Weights ProbOS loads (#1905 F14; sources read 2026-12-02):
  - Face embedding: `InceptionResnetV1(pretrained="vggface2")` (`src/probos/perception/identity.py`) downloads `20180402-114759-vggface2.pt` from the project's `v2.2.9` release (`models/inception_resnet_v1.py` L316 at tag `v2.5.3`). No licence is stated for these weights: the facenet-pytorch README at tag `v2.5.3` names none (it says they are pretrained on VGGFace2 and ported from David Sandberg's facenet, L12-14; download links L84-91). Sandberg's facenet README at commit `096ed770f163957c1e56efa7feeb194773920f6e` states no licence for its pretrained models and asks users to credit the training dataset (L25-31). Credited here: VGGFace2, as cited in the facenet-pytorch README at tag `v2.5.3` (L242).
  - VGGFace2's own terms could not be read: its page says the download links are no longer available (<https://www.robots.ox.ac.uk/~vgg/data/vgg_face2/>, a live page, not pinnable, read 2026-12-02).
  - Face detection: MTCNN's `pnet.pt`, `rnet.pt` and `onet.pt` ship inside the facenet-pytorch wheel (`facenet_pytorch/data/`), whose licence file is MIT (`LICENSE.md` L1-3 at tag `v2.5.3`). No separate terms for them were read.
- Disposition: kept, opt-in (the Captain's decision, 2026-12-02, #1905 comment 7353462274). Face identity runs only when the configuration sets `perception.identity_resolver_enabled: true`; the code default is `false` (`PerceptionConfig`, `src/probos/config.py`). Turning it on accepts weights with no stated licence, trained on VGGFace2, whose own page no longer offers it (above), and biometric processing of the people on camera. This repository's `config/system.yaml`, which a source checkout loads when there is no `~/.probos/config.yaml`, turns it on. Nothing is bundled or redistributed; the operator's install downloads the weights. <!-- F14-DISPOSITION-FACENET -->
- Used by: `src/probos/perception/identity.py` (`IdentityResolver` — MTCNN face detection + InceptionResnetV1 face embedding)
- Installed via `pyproject.toml` `[project.dependencies]`: `facenet-pytorch>=2.5`.
- Privacy posture: only a 512-float embedding is persisted at `data/captain_identity.json`. Reference photo bytes are discarded after enrollment. File is gitignored.


## multi-qa-MiniLM-L6-cos-v1 (AD-584)

- Model: <https://huggingface.co/sentence-transformers/multi-qa-MiniLM-L6-cos-v1>, loaded by name through sentence-transformers (`_MODEL_NAME`, `src/probos/knowledge/embeddings.py`); the vessel's default embedding model (`embedding_model`, `src/probos/config.py`). The operator's install downloads it from the Hugging Face hub; nothing is in this repository.
- Licence: none stated. The model card at commit `b207367332321f8e44f96e224ef15bc607f4dbf0` (`README.md`) has no `license` key in its front matter (L1-24) and no licence text (read 2026-12-02).
- Training data: the same card lists `ms_marco` among its datasets (L12) and MS MARCO triplets among its 215M training pairs (L27, L240). MS MARCO's terms state that the MS MARCO and ORCAS datasets are intended for non-commercial research purposes only (`README.md` L4, "Terms and Conditions", microsoft/msmarco at commit `03cadba0463c59c7db578a6c74c5b359dcbc0f2f`, read 2026-12-02).
- Disposition: kept as the default (the Captain's decision, 2026-12-02, #1905 comment 7353462274). The status of weights trained partly on MS MARCO is unsettled. Nothing is bundled or redistributed (the operator's install downloads the model), and any commercial distribution needs legal review first. Replacing it, which re-embeds every store, is not planned now; #2030 studies replacements. <!-- F14-DISPOSITION-EMBEDDING -->


## all-MiniLM-L6-v2 (Chroma's fallback embedding model)

- Model: loaded only when `multi-qa-MiniLM-L6-cos-v1` cannot be (`get_embedding_function`, `src/probos/knowledge/embeddings.py`), through Chroma's `DefaultEmbeddingFunction`. chromadb 1.5.8 (`chromadb/utils/embedding_functions/onnx_mini_lm_l6_v2.py` L38-45) downloads `onnx.tar.gz` from Chroma's own storage (`chroma-onnx-models.s3.amazonaws.com`) into `~/.cache/chroma/onnx_models/all-MiniLM-L6-v2` and checks it against a pinned sha256; nothing is in this repository.
- Source: Chroma's conversion repository names the converted model as `sentence-transformers/all-MiniLM-L6-v2` (chroma-core/onnx-embedding at commit `430c933ad0fb3993d043fe96c11c6ee8d1ebaa11`, `README.md` L3, read 2026-12-02). No separate terms were read for Chroma's converted archive.
- Licence of the source model: its model card at commit `1110a243fdf4706b3f48f1d95db1a4f5529b4d41` (`README.md`) states `license: apache-2.0` (L5, read 2026-12-02).
- Training data: the same card lists `ms_marco` among its datasets (L15) and MS MARCO triplets in its training-data table (L152); MS MARCO's terms are cited under `multi-qa-MiniLM-L6-cos-v1` above.
- Disposition: kept as the default model's fallback, on the embedding model's terms above (the Captain's decision of 2026-12-02, #1905 comment 7353462274, names the default model; this entry follows it): its card states Apache-2.0, its training data also includes MS MARCO, and it loads only when the default cannot. Nothing is bundled or redistributed (the operator's install downloads it), and any commercial distribution needs legal review first. <!-- F14-DISPOSITION-CHROMA-FALLBACK -->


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
- Voices (AD-738f S2): the 28 English voices in voices-v1.0.bin are voices of the Apache-2.0 Kokoro-82M release; the model card does not say which training audio made which voice, and the voices route returns that statement as `license_note` for the HXI profile picker (`src/probos/audio/tts/kokoro_catalogue.py`). No new package or licence.

## Music host: pedalboard, sounddevice, PortAudio, numpy (AD-1378)

- Projects: <https://github.com/spotify/pedalboard> (pedalboard 0.9.26, GPL-3.0: its wheel's classifier and its `licenses/LICENSE` are the GNU GPL v3. It statically links JUCE 6, dual-licensed commercial and GPLv3, and the VST3 SDK bundled with JUCE, which Steinberg licenses under the GPLv3; its README also lists Rubber Band and FFTW (GPLv2 or newer), libmp3lame (LGPLv2, upgraded to GPLv3 for inclusion), libgsm (ISC) and dr_wav (public domain)), <https://github.com/spatialaudio/python-sounddevice> (sounddevice 0.5.6, MIT), <http://www.portaudio.com/> (PortAudio, by Ross Bencina and Phil Burk, MIT-style: the README of the PortAudio builds in sounddevice's Windows wheel says "MIT License", and the wheel ships no separate PortAudio licence file; the same README names Steinberg's ASIO API for the `*-asio.dll` builds without a licence text, which is **to confirm** before anyone enables ASIO: sounddevice loads those builds only when `SD_ENABLE_ASIO` is set, and the worker uses WASAPI only), <https://numpy.org/> (numpy 2.5.5, BSD-3-Clause: its wheel's `License-Expression` is `BSD-3-Clause AND 0BSD AND MIT AND Zlib AND CC0-1.0`, and its `LICENSE.txt` lists the DLL parts the Windows wheel bundles: OpenBLAS (BSD-3-Clause), LAPACK (BSD-3-Clause-Open-MPI) and the GCC runtime library (GPL-3.0-or-later WITH GCC-exception-3.1)). Each licence was read on 2026-11-29 from the installed wheels' metadata and licence files in the spike's venv.
- Used by: `scripts/musichost_worker.py`, a ProbOS-authored worker that runs in a separate process and imports these packages only inside its engine loader. `src/probos/audio/expressive/host_client.py` starts it (`python -I scripts/musichost_worker.py --host-config <host.json>`, from the operator's venv) and exchanges only note events (MIDI pitch, onset, duration, velocity, join), control curves by name and status, one JSON line each way. `scripts/musichost_smoke.py` runs in the ProbOS venv and reaches the worker only through that client.
- Installation: **not** in `pyproject.toml` (pedalboard and sounddevice are in no ProbOS dependency list; numpy is already one of ProbOS's own core dependencies there, `numpy>=2.0`, and the host's venv holds its own copy at the pinned version). The operator runs `scripts/musichost-fetch.ps1`, which makes a separate venv at `tools/musichost/venv` (gitignored under `/tools/`) with `uv pip install pedalboard==0.9.26 sounddevice==0.5.6 numpy==2.5.5` (the versions of the spike's venv, 2026-11-29), and writes `tools/musichost/host.example.json` if it is absent. It never writes `host.json` and downloads no plug-in.
- License posture (policy above): pedalboard, which is GPL-3.0, is installed by the operator, runs only in the worker's separate process and is reached only through that pipe; no module under `src/probos` imports pedalboard, sounddevice or numpy (AD-1378, D3), and the ProbOS venv contains neither pedalboard nor sounddevice (it has numpy, a permissive core dependency of ProbOS's own). The worker runs from its own venv, which does not contain `probos` (the install script checks that it cannot import it). The boundary is a simple request/response exchange of note events, control names and status, not a plug-in built around pedalboard's internals. sounddevice, PortAudio and numpy are permissive.
- Plug-ins: the Captain's plug-ins are his, installed by him and never bundled.

## HarfBuzz-Subset in the cowork image: libharfbuzz-subset0 (#1905 C4)

- Project: <https://github.com/harfbuzz/harfbuzz>
- Authors: the HarfBuzz contributors; its `COPYING` lists the copyright holders.
- License: the "Old MIT" licence, permissive: HarfBuzz's `COPYING` at tag `10.2.0` begins "HarfBuzz is licensed under the so-called "Old MIT" license". Debian's `debian/copyright` for `harfbuzz` 10.2.0-1+deb13u1 gives `Files: *` MIT, `src/hb-unicode-emoji-table.hh` Unicode and `src/hb-ucd.cc` ISC; its GPL and LGPL stanzas name build scripts (autotools files, `m4/`, `gtk-doc`) and test fonts, not the library's sources. Both read 2026-12-04.
- Used by: WeasyPrint 70.0 inside the cowork image, which loads `libharfbuzz-subset.so.0` at run time to subset fonts (without it, WeasyPrint subsets with fontTools and logs a warning). No module under `src/probos` loads it; ProbOS reaches the image only by running it as a container (`src/probos/security/container_sandbox.py`).
- Installation: the operator's `docker build` of `docker/cowork-base` installs the Debian package with apt (`docker/cowork-base/Dockerfile`, the WeasyPrint group). The base image is `python:3.12-slim`; the image's CI run of 2026-12-04 resolved 10.2.0-1+deb13u1 (Debian 13, trixie). Nothing is bundled in this repository.
- License posture (policy above): permissive; a shared library in an image the operator builds, never imported into the ProbOS process, vendored or committed.
- The image's other components: the entries headed `Cowork image:` below register the other apt packages the Dockerfile names and the pins of `docker/cowork-base/requirements.txt` (#1905 F18).

## Cowork image: Chromium's system libraries, the Dockerfile's Playwright group (#1905 C4, F18)

- Source of this entry and the two apt entries after it: each package's own record in the image that GitHub Actions run 47422553777 built on 2026-12-04 from `docker/cowork-base` tree `a447aa0b` (Debian 13, trixie), read offline that day: the package database (version, source package, homepage, `Provides`) and the package's `/usr/share/doc/<package>/copyright`. Of each copyright file the data read is its `License:` lines with their counts (at most 40 distinct rows, none cut), the first 16 lines of its `Files: *` stanza, the first 30 lines that name a licence and the first 40 lines of the file; a stanza whose file list falls outside them is marked **to confirm**.
- Projects, licences and copyright holders:
  - Mozilla NSS and NSPR: `libnss3` 2:3.110-1+deb13u5 (source `nss`, <https://developer.mozilla.org/en-US/docs/Mozilla/Projects/NSS>) and `libnspr4` 2:4.36-1 (source `nspr`, <http://www.mozilla.org/projects/nspr/>). Both records: `Files: *` MPL-2.0, copyright Netscape Communications Corporation. NSS's record also gives Zlib for `nss/lib/zlib/*` and has BSD-3 and public-domain stanzas (**to confirm** which files).
  - D-Bus: `libdbus-1-3` 1.16.2-2 (source `dbus`, <https://dbus.freedesktop.org/>). The record's comment: "The effective license of the majority of the package, including the shared library, is "GPL-2+ or AFL-2.1". Certain utilities are "GPL-2+" only." Its `Files: *` stanza lists the dbus contributors, Red Hat and others; the record also has Expat, Tcl-BSDish, BSD-3-clause, LGPL-2.1+ and g10-permissive stanzas.
  - The accessibility libraries, from the source package `at-spi2-core` 2.56.2-1+deb13u2 (<https://wiki.gnome.org/Accessibility>): the Dockerfile names `libatk1.0-0`, `libatk-bridge2.0-0` and `libatspi2.0-0`; Debian 13 installs `libatk1.0-0t64`, `libatk-bridge2.0-0t64` and `libatspi2.0-0t64`, each of which `Provides` the named package at the same version, and the named packages themselves are not installed. Their three records are the same size with the same licence lines: `Files: *` LGPL-2+ (Sun Microsystems, Ximian, IBM, Novell, Codethink), and LGPL-2.1+, GPL-2, GPL-2+, "AFL-2.1 or GPL-2+", AFL-2.1 and public-domain stanzas (**to confirm** which files).
  - CUPS: the Dockerfile names `libcups2`; Debian 13 installs `libcups2t64` 2.4.10-3+deb13u2, which `Provides` it (`libcups2` itself is not installed; source `cups`, <https://github.com/OpenPrinting/cups/>). `Files: *` Apache-2.0-with-GPL2-LGPL2-Exception (Michael R Sweet, Apple Inc., Easy Software Products), a stanza whose text begins with the Apache License 2.0 notice; the exception's own text is **to confirm**. The record also gives Zlib for `cups/md5.c` and `cups/md5-internal.h` and FSFUL for `configure`, and has Apache-2.0 and BSD-2-Clause stanzas.
  - ALSA: the Dockerfile names `libasound2`; Debian 13 installs `libasound2t64` 1.2.14-1+deb13u1, which `Provides` it (`libasound2` itself is not installed; source `alsa-lib`, <https://www.alsa-project.org/>). `Files: *` and `debian/*` LGPL-2.1+, and no other licence in the record; `Files: *` copyright 1998-2025 "Jarsolav Kysela" (the record's spelling) and others.
  - X11, DRM and keyboard libraries: `libdrm2` 2.4.124-2 (source `libdrm`, <https://gitlab.freedesktop.org/mesa/drm/>), `libxcomposite1` 1:0.4.6-1, `libxdamage1` 1:1.1.6-1+b2 (<https://www.x.org>), `libxfixes3` 1:6.0.0-2+b4, `libxrandr2` 2:1.5.4-1+b3 and `libxkbcommon0` 1.7.0-2 (<https://www.xkbcommon.org/>). The records of `libxcomposite1`, `libxfixes3` and `libxrandr2` state no homepage; their copyright files name the download source `xorg.freedesktop.org/releases/individual/lib/`. These six copyright files are not in Debian's machine-readable format and have no `License:` field; in the data read they hold permission notices of two forms, "Permission is hereby granted, free of charge, ..." and "Permission to use, copy, modify, ... for any purpose ... without fee", from Keith Packard, Oracle, Compaq, Hewlett-Packard, Intel, Red Hat, Dave Airlie, Eric Anholt, Adam Jackson, Precision Insight, VA Linux Systems, Tungsten Graphics, The Open Group, Dan Nicholson and Silicon Graphics. `libdrm2`'s record is 316 lines, of which the data shows the first 40 and the notice lines up to line 185: the rest is **to confirm**.
  - Mesa's GBM: `libgbm1` 25.0.7-2+deb13u1 (source `mesa`, <https://mesa3d.org/>). Its `Files: *` stanza lists Mesa's copyright holders (Advanced Micro Devices, Apple, ATI, Broadcom, Google and others) beyond the data read; the record's first `License:` line, at its line 106, is MIT (**to confirm** that it closes that stanza). The record also has "GPL-2 or MIT", GPL-2, GPL-1+, GPL, BSD-2-clause, BSD-3-google, Apache-2.0, BSL, Khronos, MLAA and SGI stanzas (**to confirm** which files).
  - Pango and cairo: `libpango-1.0-0` 1.56.3-1 (source `pango1.0`, <https://www.pango.org/>) and `libcairo2` 1.18.4-1+b1 (source `cairo`, <https://cairographics.org/>). Pango: `Files: *` "LGPL-2+ and LGPL-2.1+" (Red Hat, Red Hat Software, Imendio, Novell, Sun Microsystems and others); its record also has LGPL-2+, LGPL-2.1+, TCL, ICU, Unicode, Chromium-BSD-style, Apache-2, Bitstream-Vera and OFL-1.1 stanzas (**to confirm** which files) and an "Example" licence for `examples/cairoshape.c` and `examples/cairotwisted.c`. Cairo's copyright file is not in the machine-readable format; it says that every source file of cairo may be redistributed or modified under either the GNU LGPL version 2.1 or the Mozilla Public License version 1.1, some files under further terms as well; its head names the copyright holders Tom Tromey, the University of Southern California's Information Sciences Institute, Keith Packard, Calum Robinson, Richard D. Worth, Red Hat, Inc. and David Reveman, with a permission notice from David Reveman. `libpangocairo-1.0-0` and `libpangoft2-1.0-0`, from the same Pango source, are in the WeasyPrint entry below.
- Used by: Playwright's Chromium inside the cowork image (the Dockerfile's comment over the group: "Playwright (Chromium runtime deps)"); a TaskSession's browser launches that Chromium in the container (`src/probos/task_sessions/browser.py`). No module under `src/probos` names or loads these libraries; ProbOS reaches the image only by running it as a container (`src/probos/security/container_sandbox.py`).
- Installation: the operator's `docker build` of `docker/cowork-base` installs the named packages with `apt-get install -y --no-install-recommends` in one layer (`docker/cowork-base/Dockerfile`), from the Debian release of the base image `python:3.12-slim`. apt also installs the packages these depend on; they, and the base image itself (Debian and CPython), are not listed here. Nothing is bundled in this repository.
- License posture (policy above): weak copyleft: NSS and NSPR (MPL-2.0), the accessibility libraries (`Files: *` LGPL-2+), ALSA (LGPL-2.1+), Pango ("LGPL-2+ and LGPL-2.1+") and cairo (LGPL 2.1, or MPL 1.1). Strong copyleft: D-Bus, classed by the "GPL-2+" arm of its "GPL-2+ or AFL-2.1", the stricter arm, whose conditions this posture meets, so the AFL-2.1 arm needs no class of its own; the GPL stanzas marked to confirm above are classed the same way, whatever files they name. Permissive: CUPS (Apache-2.0 with its named exception), the X11, DRM and keyboard notices, Mesa's MIT, and the Zlib, FSFUL, Expat and BSD stanzas. Each other stanza named above sits behind the same boundary; the OFL-1.1 stanza in Pango's record is the fonts' question in the next entry. The posture meets each row that applies: every package is an unmodified Debian package in an image the operator builds, used only by processes inside the container, never by the ProbOS process; ProbOS starts the container and passes it a command, and never imports, links, vendors, modifies or commits any of them.

## Cowork image: WeasyPrint's Pango libraries and the Liberation fonts, the Dockerfile's WeasyPrint group (#1905 C4, F18)

- Projects, licences and copyright holders (source and extent of the data as in the entry above):
  - `libpangocairo-1.0-0` and `libpangoft2-1.0-0` 1.56.3-1, from the same source package `pango1.0` (<https://www.pango.org/>) as `libpango-1.0-0` above; their records are the same size as its record and carry the same licence lines and `Files: *` holders: `Files: *` "LGPL-2+ and LGPL-2.1+", and the other stanzas listed there.
  - The Liberation fonts: `fonts-liberation` 1:2.1.5-3 (<https://github.com/liberationfonts>). `Files: *` SIL-OFL-1.1, the SIL Open Font License 1.1; copyright "Digitized data copyright (c) 2010 Google Corporation with Reserved Font Arimo, Tinos and Cousine" and "Copyright (c) 2012 Red Hat, Inc. with Reserved Font Name Liberation". The licence's preamble, as the record gives it, says the fonts "can be bundled, embedded, redistributed and/or sold with any software", that "The fonts and derivatives, however, cannot be released under any other type of license", and that this requirement "does not apply to any document created using the fonts or their derivatives". The record also has a GPL-2+ stanza (at its line 115) whose file list the data does not show: **to confirm** which files it names.
- Used by: WeasyPrint inside the cowork image (the Dockerfile's comment over the group: "WeasyPrint / cairo / fontconfig"); `libharfbuzz-subset0`, the group's remaining package, has its own entry above. No module under `src/probos` names or loads them; ProbOS reaches the image only by running it as a container (`src/probos/security/container_sandbox.py`).
- Installation: the same apt layer as the entry above (`docker/cowork-base/Dockerfile`, the WeasyPrint group). Nothing is bundled in this repository.
- License posture (policy above): Pango's libraries are weak copyleft, unmodified, in an image the operator builds, never loaded by the ProbOS process. The fonts' SIL-OFL-1.1 fits no row of the table: **to confirm** (the Captain's). Recommended: class it with weak copyleft, whose conditions the image already meets (the fonts are installed unmodified and never copied into the repository): its restrictive term keeps the fonts and their derivatives under the same licence, while documents made with the fonts, which is what WeasyPrint produces, are outside it. The GPL-2+ stanza to confirm sits behind the same boundary as the rest.

## Cowork image: ca-certificates, curl and tini, the Dockerfile's convenience group (#1905 C4, F18)

- Projects, licences and copyright holders (source and extent of the data as in the Chromium entry above):
  - `ca-certificates` 20250419+deb13u1. Its record states no homepage; its copyright file names its source as <http://ftp.debian.org/debian/pool/main/c/ca-certificates/>. The copyright file has no `Files: *` stanza: it gives GPL-2+ for `debian/*`, `examples/*`, `Makefile`, `mozilla/*` and `sbin/*` (Fumitoshi UKAI, Philipp Kern, Michael Shuler and other Debian contributors) and MPL-2.0 for `mozilla/certdata.txt` and `mozilla/nssckbi.h` (copyright "Mozilla Contributors").
  - `curl` 8.14.1-2+deb13u7 (<https://curl.se/>). `Files: *` `curl`, a licence the record names after the project and whose text the data does not show: **to confirm**; copyright Daniel Stenberg and others (1996-2025). The record also has ISC, X11, BSD-3-clause, BSD-4-Clause-UC, FSFULLR and OLDAP-2.8 (`debian/tests/LDAP-bindata.c`) stanzas, and GPL-2+ and GPL-3+ stanzas with an Autoconf-data or a Libtool exception (**to confirm** which files).
  - `tini` 0.19.0-3+b8 (<https://github.com/krallin/tini>). `Files: *` and `debian/*` Expat, whose text in the record is the notice "Permission is hereby granted, free of charge, ..."; copyright 2015 Thomas Orozco.
- Used by: the image itself. tini is its entrypoint (`ENTRYPOINT ["/usr/bin/tini", "--", "/usr/local/bin/cowork-entrypoint"]`, `docker/cowork-base/Dockerfile`), and `DockerContainerSandbox` does not override it, so a TaskSession's command runs under it; ca-certificates and curl are for what runs in the container (the Dockerfile's comment over the group: "build/runtime convenience"). No module under `src/probos` loads any of the three; the one module that names `curl`, `src/probos/agents/shell_command.py` (the set of host commands in `ShellCommandAgent._command_exists`), names the host's own command, not the image's package; ProbOS reaches the image only by running it as a container (`src/probos/security/container_sandbox.py`).
- Installation: the same apt layer as the entries above. Nothing is bundled in this repository.
- License posture (policy above): tini is permissive (Expat). ca-certificates' `mozilla/certdata.txt` and `mozilla/nssckbi.h` are weak copyleft (MPL-2.0) and the files of its GPL-2+ stanza strong copyleft; both stay inside the image, unmodified. curl's own licence is **to confirm**: its text was not in the data read; recommended: read the `curl` stanza's text from the package's copyright file at the next image run and class it by that text. curl's GPL stanzas, whatever files they name, and its other stanzas sit behind the same boundary.

## Cowork image: the Python cohort, the pins of docker/cowork-base/requirements.txt (#1905 C4, F18)

- Source: each distribution's metadata (`importlib.metadata`: version, summary, home page and project URLs, author and maintainer fields, `License` or `License-Expression`, licence classifiers, licence files) and the first 500 characters of its first licence file, in the image of run 47422553777 (Python 3.12.16), read offline on 2026-12-04. Each version below is the one installed, which equals its pin.
- Projects, licences and authors, by the file's own groups:
  - office documents: python-docx 1.1.2 (<https://github.com/python-openxml/python-docx>, MIT, Steve Canny), openpyxl 3.1.5 (<https://openpyxl.readthedocs.io>, source <https://foss.heptapod.net/openpyxl/openpyxl>, MIT; the author field reads "See AUTHORS"), python-pptx 0.6.23 (<https://github.com/scanny/python-pptx>, MIT, Steve Canny) and xlsxwriter 3.2.0 (<https://github.com/jmcnamara/XlsxWriter>, BSD-2-Clause, John McNamara). python-docx and openpyxl also have their own entries above, for ProbOS's own use; this entry covers the image's copies.
  - PDF: weasyprint 70.0 (<https://weasyprint.org/>; the classifier `License :: OSI Approved :: BSD License`, and its licence file begins "BSD 3-Clause License"; Simon Sapin, maintained by CourtBouillon) and reportlab 4.2.5 (<https://www.reportlab.com/>; its `License` field reads "BSD license (see license.txt for details), Copyright (c) 2000-2022, ReportLab Inc."; Andy Robinson, Robin Becker, the ReportLab team and the community). reportlab's distribution also carries `reportlab/fonts/DarkGarden-copying-gpl.txt`, `reportlab/fonts/DarkGarden-copying.txt` and `reportlab/fonts/bitstream-vera-license.txt`, whose texts the data does not show: **to confirm**.
  - images: Pillow 13.0.0 (<https://python-pillow.org>, `License-Expression` MIT-CMU; Jeffrey 'Alex' Clark). Its `LICENSE` is 70,282 characters, of which the data shows the first 500: **to confirm** what the rest lists.
  - data and markup: pandas 2.2.3 (<https://pandas.pydata.org>, BSD 3-Clause, The Pandas Development Team; its licence file is 62,384 characters, of which the data shows the first 500: **to confirm** the rest), markdown 3.8.1 (<https://Python-Markdown.github.io/>, `License-Expression` BSD-3-Clause; Manfred Stienstra and Yuri Takhteyev, maintained by Waylan Limberg and Isaac Muse), beautifulsoup4 4.12.3 (<https://www.crummy.com/software/BeautifulSoup/bs4/>, MIT, Leonard Richardson), lxml 6.1.0 (<https://lxml.de/>, BSD-3-Clause, the lxml dev team; its distribution also carries `LICENSES.txt`, not read: **to confirm**), pyyaml 6.0.2 (<https://pyyaml.org/>, MIT, Kirill Simonov) and jinja2 3.1.6 (<https://github.com/pallets/jinja/>; the classifier `License :: OSI Approved :: BSD License`, and its licence file is a BSD licence text that begins "Copyright 2007 Pallets"; maintained by Pallets).
  - HTTP and the browser: httpx 0.28.1 (<https://github.com/encode/httpx>, BSD-3-Clause, Tom Christie), requests 2.33.0 (<https://github.com/psf/requests>, Apache-2.0, with a `NOTICE` file; Kenneth Reitz, maintained by Ian Stapleton Cordasco and Nate Prewitt) and playwright 1.47.0 (<https://github.com/Microsoft/playwright-python>, Apache-2.0, Microsoft Corporation; its distribution also carries `playwright/driver/LICENSE`, `playwright/driver/package/LICENSE`, `playwright/driver/package/NOTICE` and `playwright/driver/package/ThirdPartyNotices.txt`, not read: **to confirm**).
- Used by: scripts a TaskSession runs in the cowork image, and the image's smoke (`docker/cowork-base/smoke/cowork_smoke.py`), which checks every pin installed at its version; Playwright drives the image's Chromium for a TaskSession's browser (`src/probos/task_sessions/browser.py`). The ProbOS process imports none of the image's copies: it reaches the image only by running it as a container (`src/probos/security/container_sandbox.py`).
- Installation: the operator's `docker build` of `docker/cowork-base` copies `docker/cowork-base/requirements.txt` into the image and runs `pip install --no-cache-dir -r` on it (`docker/cowork-base/Dockerfile`). pip also installs what these packages require; those are not pinned and not listed here (each image run prints `pip freeze --all`). Playwright's Chromium, downloaded by `python -m playwright install chromium` in the next layer, is neither a pin nor an apt package and is not listed here, nor is the base image `python:3.12-slim` (Debian and CPython). Nothing is bundled in this repository.
- License posture (policy above): all sixteen are permissive by the licence their metadata declares (MIT, MIT-CMU, BSD-2-Clause, BSD-3-Clause, BSD, Apache-2.0), installed unmodified in an image the operator builds, never imported into the ProbOS process from the image, vendored or committed. The files marked to confirm may name other licences for parts these distributions bundle (one is named `DarkGarden-copying-gpl.txt`); whatever they name sits behind the same boundary as the apt packages above.

## Hearing worker: librosa and its dependencies, sounddevice, PortAudio, numpy (AD-1378 S1)

- Projects (27 packages, the versions `scripts/hearing-fetch.ps1` resolved into `tools/hearing/pins.txt`; the licences are those the S1 contract, `prompts/ad-1378-s1-hearing-the-violin.md` section 3, recorded on 2026-11-29, read from each package's `METADATA` for the 13 listed last):
  - the engine: <https://github.com/librosa/librosa> (librosa 1.0.1, ISC), <https://github.com/numba/numba> (numba 0.68.1, BSD-2-Clause) and <https://github.com/numba/llvmlite> (llvmlite 0.50.0, BSD-2-Clause; it bundles LLVM, Apache-2.0 with LLVM exception);
  - what librosa requires: <https://scipy.org/> (scipy 1.18.1, BSD-3-Clause), <https://scikit-learn.org/> (scikit-learn 1.9.1, BSD-3-Clause), <https://github.com/joblib/joblib> (joblib 1.6.0, BSD-3-Clause), <https://github.com/scientific-python/lazy-loader> (lazy-loader 0.6, BSD-3-Clause), <https://github.com/fatiando/pooch> (pooch 1.9.0, BSD-3-Clause), <https://github.com/micheles/decorator> (decorator 5.3.2, BSD-2-Clause), <https://github.com/msgpack/msgpack-python> (msgpack 1.2.4, Apache-2.0), <https://github.com/bastibe/python-soundfile> (soundfile 0.14.0, BSD-3-Clause, **bundling libsndfile, LGPL-2.1-or-later, although soundfile's `METADATA` does not name it**) and <https://github.com/dofuuz/python-soxr> (soxr 1.2.0, **LGPL-2.1-or-later**, bundling a patched libsoxr, LGPL-2.1-or-later, and PFFFT, BSD-like);
  - capture: <https://github.com/spatialaudio/python-sounddevice> (sounddevice 0.5.6, MIT), <http://www.portaudio.com/> (PortAudio, by Ross Bencina and Phil Burk, MIT-style, in sounddevice's Windows wheel; the ASIO builds that wheel carries are not enabled by anything in ProbOS, and their licence is **to confirm** before anyone enables them, as in the Music host entry above. sounddevice 0.5.6 (its own `src/sounddevice.py` at the `0.5.6` tag, read 2026-11-30; no copy is installed in the ProbOS venv) picks a bundled `*-asio.dll` build whenever `SD_ENABLE_ASIO` is set in the process environment and it falls back from a system PortAudio to its bundled one, whatever host API the profile names. The worker inherits the vessel's whole environment (`trusted_command_env()`, BF-892, passed by `HearingListener`) and the profile may name any host API, so WASAPI is the **recommended** host API, not an enforced one: do not set `SD_ENABLE_ASIO` in the vessel's environment until the ASIO builds' licence is confirmed) and <https://numpy.org/> (numpy 2.5.5, BSD-3-Clause with its listed parts: the same version, and so the same wheel and licence files, as the Music host entry reads above);
  - the rest of the 27, from each package's `METADATA`: **certifi 2026.11.20, MPL-2.0** (weak copyleft), requests 2.34.2 (Apache-2.0), urllib3 2.8.0 (MIT), idna 3.20 (BSD-3-Clause), charset-normalizer 3.5.3 (MIT), packaging 26.4 (Apache-2.0 OR BSD-2-Clause), platformdirs 4.14.9 (MIT), cffi 2.1.1 (MIT-0), pycparser 3.12 (BSD-3-Clause), cloudpickle 3.1.3 (BSD-3-Clause), narwhals 2.29.0 (MIT), threadpoolctl 3.8.0 (BSD-3-Clause) and typing-extensions 4.16.0 (PSF-2.0).
  - **To confirm:** the licences of the native libraries that the scipy, scikit-learn, numba and llvmlite wheels bundle were not read for this entry; the table above gives each package's own licence only. Every package sits in the operator's separate venv, reached only through the pipe.
- Used by: `scripts/hearing_worker.py`, a ProbOS-authored worker that runs in a separate process. `src/probos/audio/hearing/listener.py` starts it (`python -I scripts/hearing_worker.py --profile <hearing.json>`, from the operator's venv, one listen per process) and exchanges only one request line in and numbers out (frame pitches, voicing, levels and onset times: no audio samples). The worker imports only the standard library at module level; librosa, numpy, sounddevice and soundfile are deferred inside functions (its loaders and helper functions such as `refine_pitch`, `rms_dbfs` and `measure_window`), with no third-party module-level imports. `scripts/hearing_smoke.py` runs in the ProbOS venv; only its `--listen` mode reaches the worker through that client, while its other modes (`--devices`, `--selftest`, `--clip`, `--level`, `--capture-clip`) launch the worker directly as a subprocess.
- Installation: **not** in `pyproject.toml`. The operator runs `scripts/hearing-fetch.ps1`, which makes a separate Python 3.12 venv at `tools/hearing/venv` (gitignored under `/tools/`) with `uv pip install librosa==1.0.1 sounddevice==0.5.6 numpy==2.5.5`, writes what resolved (the 27 packages) to `tools/hearing/pins.txt`, and writes `tools/hearing/hearing.example.json` if it is absent. It never writes `hearing.json`, downloads no model and no audio. Everything is off until the operator sets `hearing.enabled` and names the roles in `hearing.crew_allowlist`.
- License posture (policy above): the weak-copyleft components (soxr, libsoxr and libsndfile under LGPL-2.1-or-later, and certifi under MPL-2.0) are installed by the operator, unmodified, in the worker's separate venv, and are never copied into the repo; the rest are permissive. No module under `src/probos` imports librosa, numba, sounddevice or soundfile (searched 2026-11-30, and held by `test_no_src_module_imports_audio_or_dsp_packages` in `tests/test_ad1378_s1_boundaries.py`, which also covers llvmlite, scipy.signal, soxr, aubio, essentia and pedalboard), none of `src/probos/audio/hearing` imports numpy (searched 2026-11-30; `test_module_imports_stdlib_only` in `tests/test_ad1378_s1_features.py` holds it for the package, `features`, `protocol` and `compare`, and `listener` and `control` have no test of their own for it), and the worker's tests hold its module-level imports to the standard library, with the third-party imports deferred inside functions (`test_worker_imports_no_probos_and_only_stdlib_at_module_level` in `tests/test_ad1378_s1_worker.py` separates module-level imports from those inside function bodies); the ProbOS venv does not contain librosa, numba, sounddevice or soundfile (numpy is ProbOS's own core dependency, `numpy>=2.0`, and the worker's venv keeps its own copy at the pinned version). The worker runs from its own venv, which does not contain `probos` (the install script checks that it cannot import it); `python -I` only keeps `PYTHON*` variables, the user site and the script and working directories out. The boundary is a simple request/response exchange of one listen request and numbers, not a plug-in built around any of these packages' internals. soxr is present because librosa requires it; S1 never calls it (no resampling).