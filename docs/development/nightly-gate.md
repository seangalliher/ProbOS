# The nightly full gate (AD-1391)

Once a night the canonical gate runs unselected on main, with its serial `process_timing` pass, and records a verdict that every merge can check. This page is the Captain's: how to register the task, what each night does, where everything is, and what to do when a night is red. Design: #1968; contracts `prompts/ad-1391-s4-nightly-gate.md`, `prompts/ad-1391-s4b-nightly-run-stage.md`, `prompts/ad-1391-s4c-nightly-launcher.md`, `prompts/ad-1391-p2a-nightly-bisect.md` (the bisect).

## What runs each night

1. At 01:00 the scheduled task starts `D:\ProbOS-worktrees\nightly\scripts\nightly_gate.py` under `pythonw.exe` (no window). That is the **launcher**: it fetches `origin main` in `D:\ProbOS`, checks that commit out detached in `D:\ProbOS-worktrees\nightly`, and re-runs main's own copy of the script with `--stage run`.
2. The **run stage** re-vouches the last green night if main has not moved since it and no red night came after it. Otherwise it waits for the gate lock (shared with every lane that is a worktree of `D:\ProbOS`), checking every 60 seconds until 05:00, or for at most 4 hours when the night started late, then runs `scripts/run_test_gate.py --serial-process-timing --workers 8` (the count the task passes; without `--workers` the wrapper's default of 12 applies). A full gate with the serial pass takes about 42 minutes at 8 workers.
3. It records `green`, `red`, `error` or `skipped` (the lock was never free) in `nightly-ledger.jsonl` first, then writes the same record to `status.json`; if that second write fails, the run stage exits 6 and the night is in the ledger only, where `--check-merge` reads it (BF-1038). A green night keeps a copy of its receipt, manifest, JUnit report and collection artefact.
4. After a **red** night is recorded, the **bisect** looks for the merge that made its failing tests fail (*The automated bisect*, below). The night's record and the merge check never wait for it.

It never pushes, never writes to GitHub and never touches the vessel's data. Busy attempts (the lock taken between the check and the start, or another pytest running) are retried and leave a small refused manifest each in `D:\ProbOS-worktrees\nightly\logs\gates`.

Read the latest night at any time:

```powershell
D:\ProbOS\.venv\Scripts\python.exe D:\ProbOS-worktrees\nightly\scripts\nightly_status.py
```

`--check-merge` exits 3 when `status.json` holds a red night, and also when the newest valid line of `nightly-ledger.jsonl` is a red night that started after the night in `status.json` or there is no `status.json` (BF-1038). Otherwise green, skipped, error and no record exit 0. An unreadable `status.json` exits 2 and the ledger is not read; an unreadable ledger is reported and `status.json` decides alone; the ledger never lifts a red `status.json`. It also prints a `REPORT` line after two skipped or two error nights in a row, a `STALE` line when the last night finished more than 30 hours ago, and, with or without `--check-merge`, a `LEDGER AHEAD` line when the ledger's newest night started after the one in `status.json` or there is no `status.json`. None of those lines blocks by itself.

## Where everything is

| What | Where |
|---|---|
| The record | `%LOCALAPPDATA%\ProbOS-gate\nightly\status.json` and `nightly-ledger.jsonl` |
| Each night's archive | `%LOCALAPPDATA%\ProbOS-gate\nightly\<YYYY-MM-DD>\` (receipt, manifest, JUnit report, collection artefact, the gate's console as `nightly-<run_id>.wrapper.log`) |
| The nightly's log | `%LOCALAPPDATA%\ProbOS-gate\nightly\nightly-gate.log` (both stages) |
| A crash of the run stage | `%LOCALAPPDATA%\ProbOS-gate\nightly\nightly-launch.log` (its console) |
| The two nightly locks | `launch.lock` (the launcher) and `nightly.lock` (the run stage), beside the record |
| The bisect's record | `%LOCALAPPDATA%\ProbOS-gate\nightly\bisect-ledger.jsonl`, one line per bisect; each bisect's JUnit reports and console in `<YYYY-MM-DD>\bisect-<id>\` beside the night's archive |
| The bisect's worktree and lock | `D:\ProbOS-worktrees\nightly-bisect` (created for each bisect, removed after it) and `bisect.lock` beside the record |
| The gate lock | `D:\ProbOS\.git\probos-test-gate.lock`, shared by every worktree of `D:\ProbOS` |
| The test map | `%LOCALAPPDATA%\ProbOS-gate\maps\` (the newest maps and `current.json`, the vouch that binds the newest one to its commit and green receipt; usable for 28 hours after its last vouch) |
| The map capture's figures | `testmap-census.json` in each green night's archive |
| The map capture's pass logs | `testmap-census-pass-1.log` and `testmap-census-pass-2.log` beside the census (whole up to 256 KiB, else the first 16 KiB and the last 240 KiB: pytest's summary names each failed node) |

A lane that moves to a separate clone has its own gate lock and no longer waits for the nightly, nor the nightly for it.

## Registering the task (the Captain, once, after AD-1391's S4c merges)

Run these in PowerShell as yourself, not elevated. The Builder and the orchestrator never run them.

**1. Create the worktree and check the interpreter.** The task runs the script inside the worktree, so its first copy must exist. Later nights keep it current themselves.

```powershell
git -C D:\ProbOS fetch origin main
git -C D:\ProbOS worktree add --detach D:\ProbOS-worktrees\nightly origin/main
Test-Path D:\ProbOS-worktrees\nightly\scripts\nightly_gate.py
Test-Path D:\ProbOS\.venv\Scripts\pythonw.exe
Test-Path D:\ProbOS\.venv\Scripts\python.exe
```

All three `Test-Path` lines must print `True`. The task runs `pythonw.exe`; the gate itself, and pytest in each pass of the test map capture, run under `python.exe` beside it, started without a console window (BF-1045).

**2. Let the machine wake for it.** In Power Options, *Change advanced power settings*, *Sleep*, set *Allow wake timers* to *Enable* for the power source the machine is on at night. Without it the task waits for the next wake (see below).

**3. Register the task.**

```powershell
$py = 'D:\ProbOS\.venv\Scripts\pythonw.exe'
$a = New-ScheduledTaskAction -Execute $py -Argument '"D:\ProbOS-worktrees\nightly\scripts\nightly_gate.py" --deadline 05:00 --workers 8' -WorkingDirectory 'D:\ProbOS-worktrees\nightly'
$t = New-ScheduledTaskTrigger -Daily -At 01:00
$t.StartBoundary = (Get-Date -Hour 1 -Minute 0 -Second 0).ToString("yyyy-MM-dd'T'HH:mm:ss")
$s = New-ScheduledTaskSettingsSet -StartWhenAvailable -WakeToRun -MultipleInstances IgnoreNew -ExecutionTimeLimit (New-TimeSpan -Hours 8) -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries
$p = New-ScheduledTaskPrincipal -UserId "$env:USERDOMAIN\$env:USERNAME" -LogonType Interactive -RunLevel Limited
Register-ScheduledTask -TaskName 'ProbOS nightly gate' -Action $a -Trigger $t -Settings $s -Principal $p -Description 'AD-1391 nightly full gate (#1968)'
```

Why these settings:
- **Interactive logon, your own account.** The task runs only while you are signed in (a locked screen is fine), because `git fetch` needs your signed-in session's credentials. Stay signed in overnight; signing out stops the nightly.
- **`-StartWhenAvailable`.** If the machine was asleep or off at 01:00, the task starts as soon as it can. Such a late night still waits at most 4 hours for the gate lock.
- **The start time is local all year.** `New-ScheduledTaskTrigger -At 01:00` writes the start in UTC, which would start the task at 02:00 by the clock in summer; the `StartBoundary` line replaces it with the same local time without an offset, so the task starts at 01:00 by the wall clock all year. On the night the clocks go forward, the run stage reads its 05:00 deadline at the start's offset, so it stops waiting at 06:00 by the new clock, still 4 hours after the start; on the night they go back, the 4-hour cap ends the wait at 04:00 by the new clock.
- **`-ExecutionTimeLimit` of 8 hours.** The longest night is 4 hours of waiting, one gate (1 h 45 min allowed, at 3 workers) and, after a green gate, the test map's capture (up to 75 minutes): 7 hours. A task you start by hand is not held to this limit.
- **`-MultipleInstances IgnoreNew`.** A start while a night is still running is dropped; the launcher's own lock refuses one too.
- **`--workers 8`.** The gate's worker count, passed on to `run_test_gate.py`. The Gate workers standing order runs gates at the wrapper's default of 12 and allows a lower count (8, then 3) only with a measured reason recorded. For the nightly, the Architect's ruling on #1968 (comments 7289929587 and 7305668742) sets the count by the commit charge before the gate: at or below 51% of the commit limit, 12; above 51%, 8; above 60%, 3. The measurements behind `--workers 8`: B1's two 8-worker gates on this machine started at 58.0% and 64.7% and peaked at 86.3% and 99.0% (#1968). Near the limit, tests fail with memory errors, and a red night stops merges. Nobody watches at 01:00, so the count is set here. Read *Committed* in Task Manager (*Performance*, *Memory*) at night with your usual programs open: at or below 51%, remove `--workers 8`; above 60%, use `--workers 3` (a gate of roughly 1 h 40 min, estimated, still inside the 8-hour limit). To change it, run step 3 again with `-Force` added to `Register-ScheduledTask`.

**4. Run it once now and check it.**

```powershell
Start-ScheduledTask -TaskName 'ProbOS nightly gate'
```

The night starts at once if the gate lock is free and takes about 40 minutes. While it runs, `Get-ScheduledTaskInfo -TaskName 'ProbOS nightly gate'` shows `LastTaskResult` 267009 (running). When it finishes, `LastTaskResult` is 0 and the status command above prints `nightly: green ... trigger=scheduled ... map=captured` (after a green gate the night holds the gate lock while it captures the test map, which takes up to 75 minutes more; `map=refused` or `map=error` with its reason leaves the night green). A first night that is red follows the red procedure below; an error night prints its reason, and `nightly-gate.log` has the detail.

**The task's last result** is the script's exit code, never the verdict: **0** a night was recorded (read the verdict with the status command), **2** no `LOCALAPPDATA` and no `--state-root`, or a bad argument, **4** another launcher or nightly was running, **6** the record could not be written (see `nightly-gate.log`), **1** an unexpected fault: its traceback is in `nightly-gate.log` once the script has opened it (for the run stage, its console is in `nightly-launch.log` too).

**When the launcher refuses.** A worktree with changes, a path that is not a worktree of `D:\ProbOS` (or is `D:\ProbOS` itself, or a separate clone), or a failed fetch is recorded as an error night whose reason starts with `launch:`. Fix the cause (for changes: `git -C D:\ProbOS-worktrees\nightly status`, then remove them; nothing in that worktree is ever yours to keep) and the next night runs.

## A night on demand (`--now`)

```powershell
D:\ProbOS\.venv\Scripts\python.exe D:\ProbOS-worktrees\nightly\scripts\nightly_gate.py --now --workers 8
```

This is the same launcher with `trigger = now`; pass the same `--workers` as the task: it fetches main, waits at most 4 hours for the gate lock and records the night. Run it in the background; it holds the gate lock for the length of a full gate. The orchestrator uses it in the red procedure below.

## The red procedure

The standing order is **Nightly merge freeze** in `.github/agents/orchestrator.agent.md` (**Gate, Batch and Push**, AD-1391 S5): every merge into main runs `--check-merge` first, the main lane follows the steps below, and a culprit is reverted by default with a BF filed. This page holds the steps.

A red night means pytest reported failures on main. While the last night is red, only a revert of the culprit, or a fix gated full, may merge.

1. If every failed node is flake-listed (the status command marks them), run one `--now` night. The record counts it.
2. Otherwise read the bisect lines the status command prints under the red night (*The automated bisect*, below). Until the bisect has recorded they read `none recorded for this night yet`; its last run is stopped at the latest 2 hours after the night is recorded (removing its worktree and writing its record follow), and the launcher refuses a `--now` night (exit 4) while it runs.
   - `culprit`: revert that merge by pull request through the normal workflow, then run `--now` until a night is green.
   - `not-reproduced`, `good-fails` or `unstable`: run one `--now` night, the canonical full gate. If that night is green on the red night's tree (main has not moved: the same `tree` in both records), the pair is flake evidence: `D:\ProbOS\.venv\Scripts\python.exe D:\ProbOS-worktrees\nightly\scripts\gate_flake_record.py --check` lists it, reading the nightly worktree's `logs\gates`. Write the record from a branch lane, never in the nightly worktree (a change there stops the next night): `scripts/gate_flake_record.py --write --gates-dir D:\ProbOS-worktrees\nightly\logs\gates`; the Architect classifies the entry and it lands by pull request (the Flake record standing order). If the `--now` night is red again, its own bisect runs: read it as this step says.
   - Any other outcome: the manual bisect (below), over the suspects the status command lists when it lists any.
3. If two bisects find no culprit, or the revert conflicts, the freeze holds: work goes on on branches without merges, and the Captain is told.
4. Two skipped nights in a row, two error nights in a row, or a `STALE` line: tell the Captain. None of them blocks a merge.

## The automated bisect

After the run stage records a red night, it bisects (AD-1391 P2a). The red night is recorded first, so `--check-merge` blocks before the bisect starts, and nothing the bisect does changes the night's record or the task's exit code. If `status.json` cannot be written (exit 6), the run stage starts no bisect; `--check-merge` still blocks on the ledger's line (BF-1038), and `--stage bisect` (below) bisects that night, the ledger's newest red one.

1. **Inputs, from the ledger.** The red night's commit is *bad*; the commit of the newest green night before it is *good*; the targets are the red night's failed nodes that are not flake-listed, and the files that hold them.
2. **Where.** Its own worktree, `D:\ProbOS-worktrees\nightly-bisect`, created detached at the red commit, checked out at each commit it asks and removed at the end (a leftover one is removed first). It never runs in `D:\ProbOS` or in the nightly worktree, and never pushes.
3. **One answer.** At a commit it runs the target files that exist there, serially, with `python -m pytest`, the gate's collection settings and `PYTHONPATH` set to the bisect worktree's `src`. It starts a run only while it holds the gate lock and no other pytest process is running (otherwise it waits 60 seconds and looks again); another pytest may still start during the run. A target that fails, or whose file does not collect, answers *bad*; a run that passes, collects nothing or fails only other tests answers *good*, and so does a commit where no target file exists yet; anything else is no answer (a timeout, a crash, a missing report, an interruption in which no target failed, any other pytest exit). A commit that gave no answer is asked once more, and so is one that answered *bad* while another pytest was running as its run ended; a second such *bad* is no answer. The binary search skips a commit still without an answer; at the red commit, the green commit or a confirmation, no answer ends the bisect as `inconclusive`. These runs are diagnostic, never gate evidence.
4. **The search.** The red commit first (does the failure reproduce serially?), the green commit next (does it pass there?), then a binary search over main's first-parent merges between them, then the culprit and the merge before it once more each.
5. **Time.** It starts no run with less than a minute left before its deadline: 2 hours after it began or 5 h 30 min after the night began, whichever comes first, which keeps a scheduled night inside the task's limit (step 3 of *Registering the task*). One run is stopped after 20 minutes, or at the deadline when that comes first.
6. **The record.** One line per bisect in `bisect-ledger.jsonl`; the status command prints the newest one under the red night, with what to do next.

| Outcome | Means | Next (the red procedure) |
|---|---|---|
| `culprit` | that merge answered *bad* twice and the merge before it *good* twice | revert it |
| `not-reproduced` | the targets passed serially at the red commit | one `--now` night |
| `good-fails` | they fail at the green commit too | one `--now` night |
| `unstable` | an answer did not repeat | one `--now` night |
| `flake-listed` | every failed node is flake-listed | one `--now` night (step 1) |
| `inconclusive`, `out-of-budget` | commits gave no answer, or the time ran out; the suspects are listed | the manual bisect |
| `no-range`, `no-targets`, `error` | nothing to search, or the bisect failed (`nightly-gate.log`) | the manual bisect |

To run it again by hand, on the newest red night (`--good`, `--bad` and one or more `--nodeid` name other inputs; a second bisect is refused while one runs):

~~~powershell
D:\ProbOS\.venv\Scripts\python.exe D:\ProbOS-worktrees\nightly\scripts\nightly_gate.py --stage bisect
~~~

## The manual bisect

Use it when the automated bisect's outcome calls for it (the table above). Bisect in a worktree of its own, never in the nightly's. Run the blocks below in one PowerShell window, in order. Every pytest command runs with `PYTHONPATH` set to the bisect worktree's `src`, because the venv's editable install puts `D:\ProbOS\src` on the path (`D:\ProbOS\.venv\Lib\site-packages\__editable__.probos-0.1.0.pth`, line 1) and the main checkout's `probos` is not the commit under test. Block 5 restores `PYTHONPATH`.

**1. The inputs, from the ledger:** the last red night, the last green night and the red night's failing files.

~~~powershell
$rows = Get-Content "$env:LOCALAPPDATA\ProbOS-gate\nightly\nightly-ledger.jsonl" | Where-Object { $_ } | ForEach-Object { $_ | ConvertFrom-Json }
$redNight = $rows | Where-Object verdict -eq 'red' | Select-Object -Last 1
$greenNight = $rows | Where-Object verdict -eq 'green' | Select-Object -Last 1
$red = $redNight.commit
$green = $greenNight.commit
$failing = @(@($redNight.failed_nodeids) | Where-Object { $_ } | ForEach-Object { ($_ -split '::')[0] } | Select-Object -Unique)
"red $($redNight.run_id) $red; green $($greenNight.run_id) $green"
$failing
~~~

Stop if `$failing` is empty or the green night is newer than the red one: there is nothing to bisect.

**2. A worktree at the red commit, and the serial check** (the automated bisect's first question, asked by hand):

~~~powershell
git -C D:\ProbOS worktree add --detach D:\ProbOS-worktrees\bisect $red
Set-Location D:\ProbOS-worktrees\bisect
$savedPythonPath = $env:PYTHONPATH
$env:PYTHONPATH = 'D:\ProbOS-worktrees\bisect\src'
if ($failing.Count) { D:\ProbOS\.venv\Scripts\pytest.exe @failing -q -n 0 -p no:randomly } else { 'no failing files: run block 1' }
~~~

If they pass, go to block 5, then back to the red procedure. If they fail (pytest exits 1), bisect:

**3. Start the bisect** over main's merges between the two nights:

~~~powershell
git log --first-parent --oneline "$green..$red"
git bisect start --first-parent $red $green
~~~

**4. One step.** Paste this block, read git's answer, and paste it again until git names the first bad commit ([git-bisect, git 2.53.0](https://github.com/git/git/blob/v2.53.0/Documentation/git-bisect.adoc)):

~~~powershell
if ($failing.Count) { D:\ProbOS\.venv\Scripts\pytest.exe @failing -q -n 0 -p no:randomly; $code = $LASTEXITCODE } else { 'no failing files: run block 1'; $code = $null }
if ($code -eq 0) { git bisect good } elseif ($code -eq 1) { git bisect bad } else { "no answer given to git (pytest exit $code)" }
~~~

Exit 0 answers `good` and exit 1 `bad`. Any other code gives no answer: read pytest's output, then answer by hand or with `git bisect skip`. About 4 steps cover 12 merges.

**5. Clean up**, when git has named the first bad merge or you stop:

~~~powershell
git bisect reset
$env:PYTHONPATH = $savedPythonPath
Set-Location D:\ProbOS
git -C D:\ProbOS worktree remove D:\ProbOS-worktrees\bisect
~~~

If the files do not fail serially at the red commit, run blocks 2 and 4 with the red night's worker count (its manifest's `collection_totals.workers`; `-n 8` as registered) in place of `-n 0`. If neither reproduces, the failure is not reproducible and step 3 of the red procedure applies. Block 3's `--first-parent` needs git 2.29 or later ([release notes](https://github.com/git/git/blob/v2.29.0/Documentation/RelNotes/2.29.0.txt)).

## Removing it

```powershell
Unregister-ScheduledTask -TaskName 'ProbOS nightly gate' -Confirm:$false
git -C D:\ProbOS worktree remove D:\ProbOS-worktrees\nightly
```

The record under `%LOCALAPPDATA%\ProbOS-gate` stays until you delete it.
