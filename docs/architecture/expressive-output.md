# Expressive output: what the music host does and does not do (AD-1378)

## Plain summary

A crew member can play a short phrase on a software instrument the Captain chose, and he hears it through his own audio interface. She writes the notes in beats and says how to perform them; the machinery turns that into the instrument's controls, renders the phrase offline, and plays it with its peak capped. This is a crew member **playing a synthesizer voice from note events**. It is not a recording of a human performance, not a physical instrument, and not hearing: she does not hear the result, and the Captain's spoken reply is her feedback.

It is off by default (`music.enabled: false`) and offered to no one until the Captain names the roles in `music.crew_allowlist`.

## Architecture

Two layers, so the general capability and the instrument knowledge stay apart:

- **The faculty, `probos.audio.expressive`.** It is general and crew-wide: the note-event model (`phrase`), the worker protocol and its contract checks (`protocol`), and the client that supervises the host process (`host_client`). It knows nothing about any instrument or skill, and imports nothing from `probos.skills`.
- **The skill, `probos.skills.violin`.** It holds everything about the violin voice: the closed intent vocabulary (dynamics, shape, articulation, vibrato, bow) and per-note marks, and the performer rules that turn an intent into curves and joins. The rules are versioned (`violin/builtin/1`). The skill's id is `violin_by_ear`, "Violin, by ear".

The host is a separate process, `scripts/musichost_worker.py`, run from the operator's own venv (`tools/musichost/venv`, made by `scripts/musichost-fetch.ps1`). ProbOS and the host exchange only note events, control names and status, one JSON line each way; in a lesson the play request may also name a file for the host to write (`record_to`), and the reply may report it. No ProbOS module imports the host's packages (pedalboard, sounddevice and numpy). pedalboard and sounddevice are neither in `pyproject.toml` nor in the ProbOS venv (numpy is already a core ProbOS dependency, and the host keeps its own copy); `THIRD_PARTY_LICENSES.md` records why. The instrument profile (the plug-in's path, the output device, which controls map to which MIDI controller or plug-in parameter, the pitch range) is the operator's `tools/musichost/host.json`, which only the host reads.

## What it expresses

- **Notes**: MIDI pitch within the profile's range, onset, duration, velocity and a legato join, in musical time (beats at a tempo, with an optional count-in and click).
- **Curves**: up to 8 named curves, with values from 0.0 to 1.0, linear or step, which the profile maps to a MIDI controller, a 14-bit controller or a plug-in parameter.
- **A click**, rendered into the same buffer as the instrument.
- **An offline render, played back with its peak capped** (`max_peak_dbfs`, -6 dBFS by default), a digital limit on each render's loudest sample. It is not a headphone level: start with the volume low.

One phrase plays at a time, there is no queue, and a take is at most `music.max_phrase_seconds` long (45 s by default; the count-in and a one-second tail count). The first take after a vessel start waits about 21 s while the plug-in loads and warms up.

## What it does not express

- **Real-time or responsive playing.** A phrase is written whole, rendered, and then played; it does not follow anyone in the moment (that is a later stage, S4).
- **Pitch bend or microtonal intonation.** Pitches are exact MIDI notes.
- **Any control the profile does not map.** A curve for an unmapped control is dropped and reported.
- **Timbre beyond the mapped controls and the fixed parameter overrides** in `host.json`.

## What it does not perceive

- **It hears nothing.** Every result says `heard: false`.
- Its only measurement is the render's peak, used to detect silence: a render below -70 dBFS is reported as silent, never as played.
- Outside a lesson it keeps no audio, and S0 captures no input. Inside a lesson the Captain started, the host writes the phrase it rendered to a file (see Recording below). Hearing, `probos.audio.hearing`, has its own page ([hearing](hearing.md)).

### Recording

Inside a lesson the Captain started (see [lessons](lessons.md)), the lesson service gives the host a path for each phrase she plays, and the host writes the audio it rendered there as a 24-bit stereo WAV at its own sample rate (to `<path>.part`, then a rename). A cancellation that comes late can leave a finished file, which the lesson service discards. The reply's `recording`, when it has one, is the path and four integers on a successful write, never samples, and `{"error": "write_failed", "detail": ...}` on a failed one; a phrase cancelled after its file was written is answered `cancelled` with no `recording`. Outside a lesson the host is given no path and writes no audio file.

- **What is kept.** The service may keep the file, with a JSON sidecar, when the play counted as a beat and hearing was still unmuted when the play completed. Otherwise the file is discarded; boot recovery after a crash can also adopt a finished file whose beat did not complete.
- **Where.** `<data dir>/lesson-recordings/<lesson id>/<recording id>.wav` by default (`lessons.recordings_dir`).
- **Who deletes.** Only the Captain, in the HXI, after a confirmation. No tool of any agent can. The lesson record then says "removed by the Captain on" and the date.
- **What it is.** Her synthesizer's rendering of the notes she wrote, labelled "<callsign>, playing a synthesizer voice" when a beat commits it; one adopted after a crash has no label of its own and is listed as "A lesson recording (its beat did not complete)". It is not a recording of anyone playing an instrument.

## Credit and labelling

The notes and the intent are the crew member's. The curves come from the skill's rules, whose id is kept in the take's record, so a change in the sound can be traced to her choice, the rules or the instrument's setup. Describe it as "playing a synthesizer voice", never as "playing the violin".

## Turning it on

The tool needs the host installed and `music` enabled, and the conversational agentic path and the creative-expression records it uses:

```yaml
music:
  enabled: true
  crew_allowlist: [counselor]
dm_agentic:
  enabled: true
creative_expression:
  enabled: true   # already the default
```

The other `music` settings keep their defaults: `python_path: tools/musichost/venv/Scripts/python`, `host_config_path: tools/musichost/host.json`, `max_phrase_seconds: 45`. Relative paths anchor to the ProbOS install root, not the working directory.

On Windows, make that venv with `uv venv`, as `scripts/musichost-fetch.ps1` does. The `python.exe` of a venv made by `python -m venv` or `uv sync` is CPython's venv launcher, which holds its own copy of the worker's output pipe: a worker that stops its output but keeps running is then stopped by the deadline of the call waiting for its reply (90 s for the hello) instead of within seconds. Those deadlines limit the wait for a reply. Only `exchange` also times the write of its request; for a probe, a play, the `stop` that follows a play and a health check the write has no limit of its own, so a worker that also stops reading its input can hold those calls for longer (BF-1106, #2231).

## Operator steps, in short

1. Run `powershell -ExecutionPolicy Bypass -File scripts\musichost-fetch.ps1`. It makes the venv and writes `tools\musichost\host.example.json` if it is absent. It writes no `host.json`, downloads no plug-in and plays nothing.
2. Copy `host.example.json` to `host.json` and edit it. Run `musichost_smoke.py --parameters` to list the plug-in's parameter names and values, and copy the settings you want into `parameters`.
3. Add the YAML above to `config/system.yaml`, then restart the vessel.
4. With headphones on and the volume low, run the checks from the checkout with the ProbOS Python: `scripts\musichost_smoke.py --contract`, `--hello`, `--note`, `--controls`, `--twinkle KEY BPM [--intent JSON]` (type the JSON with each quote escaped, `--intent '{\"articulation\": \"legato\"}'`, which works in Windows PowerShell 5.1 and in PowerShell 7) and `--crash-test`. The smoke script reads `music` from `config/system.yaml` (`--system-yaml PATH` names another file), writes nothing and never runs the vessel. A refusal says what to change: a missing `host.json`, the `host.json: <key>: <problem>` line of a worker that would not start, or an output device that is busy or unavailable.

`host.example.json` has `"exclusive": false` (WASAPI shared mode), so the instrument and the browser's spoken voice can share the output. Exclusive mode is an explicit opt-in: Windows must allow exclusive control of the device, and the browser's voice cannot play on it while a phrase plays. The host never falls back silently from one mode to the other; a failed open says which mode was in force.

## What this does not change

The host does not touch the speech path or the text-to-speech service, and it captures no input. Nothing is installed into the ProbOS venv. No audio crosses the pipe to the host's worker or back: it plays to the output device and, inside a lesson, writes one file at a path the vessel names (see Recording above). Lessons add three things on the HXI side: a signal that tells the vessel when a spoken reply starts and ends, a deferral of new speech while a hearing capture is listening, and a Lessons tab (see [lessons](lessons.md)).
