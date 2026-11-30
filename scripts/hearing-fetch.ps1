# scripts/hearing-fetch.ps1
# AD-1378 (#1935) S1: install the hearing worker's analysis venv into tools/hearing/ (gitignored).
#
#   1. A Python 3.12 venv at <DestDir>\venv made by uv, holding librosa==1.0.1 (ISC), sounddevice==0.5.6 (MIT) and
#      numpy==2.5.5 (BSD-3-Clause) and what they pull: numba and llvmlite (BSD-2-Clause), scipy, scikit-learn, joblib,
#      pooch and lazy_loader (BSD-3-Clause), decorator, msgpack, and soundfile (bundling libsndfile, LGPL-2.1-or-later)
#      and soxr (LGPL-2.1-or-later), both installed unmodified. This venv is separate from ProbOS's and cannot import
#      probos; ProbOS never imports these packages (THIRD_PARTY_LICENSES.md, "License policy").
#   2. <DestDir>\pins.txt: `uv pip freeze` of what resolved (the THIRD_PARTY_LICENSES.md entry lists them).
#   3. <DestDir>\hearing.example.json, written only if absent. This script NEVER writes hearing.json: that file is the
#      operator's own (copy the example), and -Force never touches it.
#   4. <DestDir>\clips\ , where scripts\hearing_smoke.py --capture-clip may put a recording.
#   5. The worker's --selftest, once: it imports librosa and analyses synthetic cases, which fills numba's cache and shows
#      that the install runs. It opens no audio device and writes no file. The verdict against the ground truth is
#      scripts\hearing_smoke.py --selftest, which needs the ProbOS venv (the faculty's segmentation lives there).
#
# The destination must be an ASCII-only path, as scripts\kokoro-fetch.ps1 requires of its own: the native libraries inside
# the venv (numba's cache, libsndfile, PortAudio) have not been tried under a path with a non-ASCII character. If this
# checkout's path is not ASCII, pass -DestDir to an ASCII folder and give hearing_smoke.py --python and --profile (and,
# later, hearing.python_path and hearing.profile_path in config/system.yaml) the absolute paths there.
#
# Usage (from anywhere):
#   powershell -ExecutionPolicy Bypass -File scripts\hearing-fetch.ps1
#   powershell -ExecutionPolicy Bypass -File scripts\hearing-fetch.ps1 -Force   # rebuild the venv; hearing.json is not touched
param(
    [switch]$Force,
    [string]$DestDir = "tools/hearing"
)

$ErrorActionPreference = "Stop"
$ProgressPreference = "SilentlyContinue"

$Root = Split-Path -Parent $PSScriptRoot
if (-not [System.IO.Path]::IsPathRooted($DestDir)) { $DestDir = Join-Path $Root $DestDir }
# IsPathRooted is also true for a drive-relative "G:hearing" or a root-relative "\hearing", which name a folder under a
# current directory. Check the full path, and hand that one absolute path to New-Item, uv and Python alike.
$DestDir = $ExecutionContext.SessionState.Path.GetUnresolvedProviderPathFromPSPath($DestDir)
if ($DestDir -match '[^\x00-\x7F]') {
    throw "The destination '$DestDir' contains a non-ASCII character. Run again with -DestDir set to an ASCII-only folder (for example C:\hearing), and give hearing_smoke.py --python and --profile the absolute paths there. Nothing was created."
}
$Pins = @("librosa==1.0.1", "sounddevice==0.5.6", "numpy==2.5.5")

if (-not (Get-Command uv -ErrorAction SilentlyContinue)) {
    throw "uv is required (https://docs.astral.sh/uv/). Install it, then run this script again."
}
New-Item -ItemType Directory -Force -Path $DestDir | Out-Null

# 1. The venv and the pinned runtime. -Force removes the venv and nothing else in $DestDir.
$Venv = Join-Path $DestDir "venv"
$Python = Join-Path $Venv "Scripts\python.exe"
if ($Force -and (Test-Path -LiteralPath $Venv)) { Remove-Item -LiteralPath $Venv -Recurse -Force }
if (-not (Test-Path -LiteralPath $Python)) {
    & uv venv --python 3.12 $Venv
    if ($LASTEXITCODE -ne 0) { throw "uv venv failed (exit $LASTEXITCODE)" }
}
$Clock = [System.Diagnostics.Stopwatch]::StartNew()
& uv pip install --python $Python @Pins
if ($LASTEXITCODE -ne 0) { throw "uv pip install failed (exit $LASTEXITCODE)" }
Write-Host ("[ ok ] installed {0} and what they need in {1:N1} s" -f ($Pins -join ", "), $Clock.Elapsed.TotalSeconds) -ForegroundColor Green

# 2. What resolved.
$Frozen = @(& uv pip freeze --python $Python)
if ($LASTEXITCODE -ne 0) { throw "uv pip freeze failed (exit $LASTEXITCODE)" }
$PinFile = Join-Path $DestDir "pins.txt"
[System.IO.File]::WriteAllText($PinFile, (($Frozen -join "`n") + "`n"))
Write-Host ("[ ok ] {0} packages pinned in {1}" -f $Frozen.Count, $PinFile) -ForegroundColor Green

# Windows PowerShell 5.1 turns a redirected native stderr line into an error record, which "Stop" would make terminating;
# the expected ImportError traceback must not end the script.
$Previous = $ErrorActionPreference
$ErrorActionPreference = "Continue"
& $Python -I -c "import probos" 2>$null
$Importable = ($LASTEXITCODE -eq 0)
$ErrorActionPreference = $Previous
if ($Importable) { throw "The hearing venv can import probos; it must not (licence boundary)." }
Write-Host "[ ok ] the hearing venv cannot import probos" -ForegroundColor Green

# 3. The example profile, only if absent, and the clips folder. hearing.json is never written here.
$Example = Join-Path $DestDir "hearing.example.json"
if (Test-Path -LiteralPath $Example) {
    Write-Host "[skip] hearing.example.json (present)" -ForegroundColor DarkGray
} else {
    $Text = @'
{
  "v": 1,
  "input": {
    "device": "Analog (3+4) (RME Babyface Pro)",
    "host_api": "wasapi",
    "channel": 1,
    "exclusive": false,
    "sample_rate": null
  },
  "label": "the Captain's electric violin",
  "pitch": {"fmin_hz": 175.0, "fmax_hz": 1760.0},
  "gate": {"sound_dbfs": -45.0, "min_sound_s": 0.2, "phrase_gap_s": 1.5}
}
'@
    [System.IO.File]::WriteAllText($Example, $Text.Replace("`r`n", "`n"))
    Write-Host "[ ok ] wrote $Example" -ForegroundColor Green
}
$ProfilePath = Join-Path $DestDir "hearing.json"
if (Test-Path -LiteralPath $ProfilePath) { Write-Host "[skip] hearing.json (yours; not touched)" -ForegroundColor DarkGray }
New-Item -ItemType Directory -Force -Path (Join-Path $DestDir "clips") | Out-Null

# 4. The self-test, once: the first run compiles numba's cache. Its lines are checked, not shown.
$Worker = Join-Path $Root "scripts\hearing_worker.py"
$Clock.Restart()
$Lines = @(& $Python -I $Worker --selftest)
$Exit = $LASTEXITCODE
$Seconds = $Clock.Elapsed.TotalSeconds
if ($Exit -ne 0) { throw "The worker's --selftest exited $Exit; its messages are above." }
if ($Lines.Count -eq 0) { throw "The worker's --selftest printed no case." }
$Refused = @($Lines | ForEach-Object { $_ | ConvertFrom-Json } | Where-Object { -not $_.reply.ok })
if ($Refused.Count -gt 0) {
    throw ("The worker's --selftest could not analyse case " + $Refused[0].case + ": " + $Refused[0].reply.error + ": " + $Refused[0].reply.detail)
}
Write-Host ("[ ok ] the worker's self-test analysed {0} synthetic cases in {1:N1} s (the first run compiles numba's cache)" -f $Lines.Count, $Seconds) -ForegroundColor Green

$Given = $PSBoundParameters.ContainsKey("DestDir")
# A path inside a printed command is a single-quoted literal: PowerShell expands $ inside double quotes, and reads U+2018 to
# U+201B as quotes like U+0027, each of which is doubled to stand for itself. The classes are escapes so this file stays ASCII.
function Format-Literal([string]$Path) { "'" + ($Path -replace '([\u0027\u2018-\u201B])', '$1$1') + "'" }
$PythonFlag = if ($Given) { " --python " + (Format-Literal $Python) } else { "" }
$ProfileFlag = if ($Given) { " --profile " + (Format-Literal $ProfilePath) } else { "" }
$Smoke = "d:\ProbOS\.venv\Scripts\python.exe " + (Format-Literal (Join-Path $Root "scripts\hearing_smoke.py"))
Write-Host ""
Write-Host "Hearing is installed at: $DestDir" -ForegroundColor White
Write-Host "This script opened no audio device and wrote no hearing.json. Next:" -ForegroundColor White
Write-Host "  1. Check the verdict against the ground truth (expect G-H1 and G-H2 PASS):" -ForegroundColor White
Write-Host "       $Smoke --selftest$PythonFlag" -ForegroundColor White
if (Test-Path -LiteralPath $ProfilePath) {
    Write-Host "  2. hearing.json is present (yours); the installer leaves it as it is." -ForegroundColor White
} else {
    Write-Host "  2. Copy hearing.example.json to hearing.json and read it:" -ForegroundColor White
    Write-Host "       Copy-Item -LiteralPath $(Format-Literal $Example) -Destination $(Format-Literal $ProfilePath)" -ForegroundColor White
}
Write-Host "  3. See which endpoint the profile selects (opens nothing; expect the WASAPI input Analog (3+4) (RME Babyface Pro), 2 channels, 44100 Hz):" -ForegroundColor White
Write-Host "       $Smoke --devices$PythonFlag$ProfileFlag" -ForegroundColor White
Write-Host "  4. A5, the Captain's own step (he plays; nothing is recorded): read input 3 for 10 s while he plays, then stops. Channel 1 moves, channel 2 stays still; put the suggested gate.sound_dbfs in hearing.json:" -ForegroundColor White
Write-Host "       $Smoke --level --seconds 10$PythonFlag$ProfileFlag" -ForegroundColor White
