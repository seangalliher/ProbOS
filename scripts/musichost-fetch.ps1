# scripts/musichost-fetch.ps1
# AD-1378 (#1935) S0, M6b: install the music host's runtime into tools/musichost/ (gitignored under /tools/).
#
#   1. A Python 3.12 venv at tools/musichost/venv made by uv, holding pedalboard==0.9.26 (GPL-3.0; it statically
#      links JUCE 6 and the VST3 SDK, both under GPLv3), sounddevice==0.5.6 (MIT, with a PortAudio build) and
#      numpy==2.5.5 (BSD-3): the versions of the spike's venv (2026-11-29), and what they pull in. This venv is
#      separate from ProbOS's and cannot import probos; no ProbOS module imports these packages (THIRD_PARTY_LICENSES.md).
#   2. host.example.json beside it, written only if it is absent: the measured settings for SWAM Violin 3 on the
#      RME Babyface Pro, in WASAPI shared mode. Copy it to host.json and edit it; this script never writes host.json.
#
# It downloads no plug-in (SWAM Violin 3 is yours, installed by you), opens no audio stream and plays no sound.
# The destination may be anywhere; if it is not tools/musichost, set music.python_path and music.host_config_path in
# config/system.yaml to the absolute paths there.
#
# Usage (from anywhere):
#   powershell -ExecutionPolicy Bypass -File scripts\musichost-fetch.ps1
#   powershell -ExecutionPolicy Bypass -File scripts\musichost-fetch.ps1 -Force   # rebuild the venv; host.json and host.example.json are never touched
param(
    [switch]$Force,
    [string]$DestDir = "tools/musichost"
)

$ErrorActionPreference = "Stop"
$ProgressPreference = "SilentlyContinue"

$Root = Split-Path -Parent $PSScriptRoot
if (-not [System.IO.Path]::IsPathRooted($DestDir)) { $DestDir = Join-Path $Root $DestDir }
# IsPathRooted is also true for a drive-relative "G:musichost" or a root-relative "\musichost", which name a folder
# under a current directory. Hand one absolute path to New-Item, uv and Python alike.
$DestDir = $ExecutionContext.SessionState.Path.GetUnresolvedProviderPathFromPSPath($DestDir)

$Pins = @("pedalboard==0.9.26", "sounddevice==0.5.6", "numpy==2.5.5")
$ExampleJson = @'
{
  "v": 1,
  "engine": "pedalboard",
  "instrument_path": "C:/Program Files/Common Files/VST3/SWAM/Strings/SWAM Violin 3.vst3/Contents/x86_64-win/SWAM Violin 3.vst3",
  "instrument_state_path": null,
  "parameters": {},
  "output": {"device": "Analog (3+4) (RME Babyface Pro)", "channels": [1, 2], "exclusive": false, "sample_rate": null},
  "pitch_range": [55, 100],
  "max_peak_dbfs": -6.0,
  "click": {"level_dbfs": -18.0},
  "control_rate_hz": 100,
  "legato_overlap_s": 0.0,
  "probe_hold": {"pitch": 69, "values": {"expression": 0.6}},
  "controls": {
    "expression": {"cc": 11},
    "vibrato_depth": {"cc": 1},
    "vibrato_rate": {"cc": 19},
    "bow_pressure": {"param": "bow_pressure"}
  }
}
'@

if (-not (Get-Command uv -ErrorAction SilentlyContinue)) {
    throw "uv is required (https://docs.astral.sh/uv/). Install it, then run this script again."
}
New-Item -ItemType Directory -Force -Path $DestDir | Out-Null

# 1. The venv and the pinned runtime. -Force removes only the venv.
$Venv = Join-Path $DestDir "venv"
$Python = Join-Path $Venv "Scripts\python.exe"
if ($Force -and (Test-Path $Venv)) { Remove-Item -Recurse -Force $Venv }
if (-not (Test-Path $Python)) {
    & uv venv --python 3.12 $Venv
    if ($LASTEXITCODE -ne 0) { throw "uv venv failed (exit $LASTEXITCODE)" }
}
& uv pip install --python $Python @Pins
if ($LASTEXITCODE -ne 0) { throw "uv pip install $($Pins -join ' ') failed (exit $LASTEXITCODE)" }

# 2. The boundary. Windows PowerShell 5.1 turns a redirected native stderr line into an error record, which "Stop"
# would make terminating; the expected ImportError traceback must not end the script.
$Previous = $ErrorActionPreference
$ErrorActionPreference = "Continue"
& $Python -I -c "import probos" 2>$null
$Importable = ($LASTEXITCODE -eq 0)
$ErrorActionPreference = $Previous
if ($Importable) { throw "The music host venv can import probos; it must not (licence boundary)." }
Write-Host "[ ok ] the music host venv cannot import probos" -ForegroundColor Green

# 3. The three packages import and are the pinned versions. An import opens no audio stream and plays nothing.
$Check = "import importlib.metadata as m, numpy, pedalboard, sounddevice; print(m.version('pedalboard'), m.version('sounddevice'), m.version('numpy'))"
$Versions = & $Python -I -c $Check
if ($LASTEXITCODE -ne 0) { throw "The music host venv could not import pedalboard, sounddevice and numpy (exit $LASTEXITCODE); its messages are above." }
if ("$Versions".Trim() -ne "0.9.26 0.5.6 2.5.5") {
    throw "The music host venv holds pedalboard, sounddevice and numpy '$Versions'; expected '0.9.26 0.5.6 2.5.5'. Run again with -Force."
}
Write-Host "[ ok ] pedalboard 0.9.26, sounddevice 0.5.6 and numpy 2.5.5 import in the music host venv" -ForegroundColor Green

# 4. host.example.json, only if it is absent, and never overwritten, -Force or not. host.json is not written here.
$Example = Join-Path $DestDir "host.example.json"
if (-not (Test-Path $Example)) {
    [System.IO.File]::WriteAllText($Example, $ExampleJson + "`n", (New-Object System.Text.UTF8Encoding $false))
    Write-Host "[ ok ] wrote host.example.json (shared mode; the measured settings for SWAM Violin 3)" -ForegroundColor Green
}
else {
    Write-Host "[skip] host.example.json (present; not touched)" -ForegroundColor DarkGray
}

# 5. What to do next (the Captain's live check, contract section 15).
$ProbosPython = Join-Path $Root ".venv\Scripts\python.exe"
if (-not (Test-Path $ProbosPython)) { $ProbosPython = "python" }
$Smoke = "& `"$ProbosPython`" scripts\musichost_smoke.py"
Write-Host ""
Write-Host "The music host runtime is installed at: $DestDir" -ForegroundColor White
Write-Host "No plug-in was downloaded: SWAM Violin 3 is yours and stays where you installed it." -ForegroundColor White
if ($PSBoundParameters.ContainsKey("DestDir")) {
    Write-Host "Set music.python_path: $Python and music.host_config_path: $(Join-Path $DestDir 'host.json') in config/system.yaml (the defaults name tools/musichost)." -ForegroundColor White
}
Write-Host ""
Write-Host "Next, in order:" -ForegroundColor White
Write-Host "  1. Copy the example to host.json (the instrument path, output device, controls and probe hold are the measured values):"
Write-Host "       Copy-Item `"$Example`" `"$(Join-Path $DestDir 'host.json')`""
Write-Host "     Then, from $Root, list the plug-in's parameters and copy the SWAM settings you want into host.json's parameters:"
Write-Host "       $Smoke --parameters"
Write-Host "  2. Add to config/system.yaml (dm_agentic.enabled and creative_expression.enabled must be true too):"
Write-Host "       music: {enabled: true, crew_allowlist: [counselor]}"
Write-Host "  3. Restart the vessel."
Write-Host "  4. Put your headphones on with the volume LOW, and set the browser's output device to Analog (3+4). Then, from ${Root}:"
Write-Host "       # the protocol checks every worker must pass"
Write-Host "       $Smoke --contract"
Write-Host "       # start the host and print its hello (the first hello takes about 21 s)"
Write-Host "       $Smoke --hello"
Write-Host "       # one click and one A4 in the headphones"
Write-Host "       $Smoke --note"
Write-Host "       # each of the four controls should show an effect"
Write-Host "       $Smoke --controls"
Write-Host "       # the first Twinkle phrase with an intent (the backslashes keep the quotes in Windows PowerShell 5.1 and in PowerShell 7)"
Write-Host "       $Smoke --twinkle D 80 --intent '{\`"articulation\`": \`"legato\`", \`"shape\`": \`"crescendo\`", \`"shape_amount\`": \`"slight\`"}'"
Write-Host "       # stops the host this run started in mid-phrase, then plays once more"
Write-Host "       $Smoke --crash-test"
Write-Host "     host.json keeps `"exclusive`": false (shared mode), so SWAM and Ezri's voice share Analog (3+4)."
