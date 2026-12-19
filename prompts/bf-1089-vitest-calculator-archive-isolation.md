# BF-1089 -- the HXI calculator fixture's Python child gets its own home and refuses any Ship's Archive outside its folder (#2192)

**Drafted by:** `claude-architect` (Claude Code, Opus 5.5), 2026-12-19
**Revised by:** `claude-architect` (Claude Code, Opus 5.5), 2026-12-19 -- round 1 repair of review findings F1-F8: F1, F6 (titles) and F7 change the test file (section 3a); F2, F3, F4, F5, F6 (claims) and F8 are contract text.
**Status:** M1 built at `12e58217b` on `origin/main` `f686550d2`; section 3a is the round 1 repair (M1b).
**Dependencies:** none.
**Branch:** `fix/bf-1089-vitest-fixture-archive-isolation-20261219`.
**Form:** follows `prompts/bf-1025-s2a-press-stops-speech.md`. The `bf-1023` prompt named in the request is not in this tree.

## 0. Scope

- **Changed:** one test file, `ui/src/__tests__/IntentSurface.bf812.test.tsx`.
- **Unchanged:** every file under `src/`, `tests/`, `config/`, `scripts/` and `desktop/`, and `ui/dist`.
- **Closes #2192.** The issue asks for three things, and §2, §4 and §5 deliver them in turn:
  - the child must not open the operator's archive;
  - the other sites are enumerated;
  - the vitest side has its own check.
- **Cap culprit.** This file boots a real Python runtime, so it never runs under the guarded wrapper or during a gate.
  - The Builder runs nothing that starts Python.
  - The orchestrator runs the file under §7, in a window with no gate running.

## 1. Problem (anchors in tree `f686550d2`)

- `loadCalculatorPairs` (`IntentSurface.bf812.test.tsx:122`) runs a child, `python -c <script>` (`:134-146`). The script runs `runpy.run_path('tests/test_hxi_chat_integration.py', …)` (`:139`), then `_calculator_bridge()`.
- The bridge boots a runtime: `SystemConfig()` (`test_hxi_chat_integration.py:237`), `ProbOSRuntime(...)`, `await runtime.start()` (`:269`).
- Startup opens `resolve_archive_db_path(config.archive)` (`startup/cognitive_services.py:768-786`). With `db_path=""` (`config_models/knowledge.py:390`), that is a path under the home directory (`config.py:2655-2666`).
- The child's environment (`bf812.test.tsx:153-160`) never sets the home. So every run opens the operator's archive.
- #1632's guard lives in `tests/conftest.py:161-196`, which a `runpy` child never loads.

## 2. The decision (stated here only; every other mention refers to this section)

1. **The child's own home.** `calculatorChildEnvironment(root, temporary, base)` returns the child's environment.
   - It contains everything in `base` except keys whose upper-case form is one of the names it sets.
   - It then adds `PYTHONPATH`, `PROBOS_DATA_DIR=temporary`, `PROBOS_EMBEDDINGS=local`, `PROBOS_NATS_ENABLED=false`, `HF_HUB_OFFLINE=1`, `HOME=<temporary>/home`, `USERPROFILE=<temporary>/home` and `XDG_DATA_HOME=<temporary>/home/.local/share`.
   - These are the names `resolve_archive_db_path` reaches on each platform (`config.py:2655-2664`; Python 3.12 `ntpath.py:366`, `posixpath.py:271`).
   - TEMP, TMP and TMPDIR stay inherited. The bridge's folder check (`test_hxi_chat_integration.py:337-343`) requires the fixture's parent to equal the directory the child's `tempfile.gettempdir()` selects: the first usable candidate of Python's list, which begins with the inherited variables (Python 3.12 `tempfile.py:156-225`). On Windows the later candidates include `~\AppData\Local\Temp`, which moves with `USERPROFILE`, so Python can select a home-derived directory when no inherited variable is usable; a mismatch makes the check raise and the setup fail visibly.
   - Scope: the redirect moves the archive, and the other home-derived boot writes (§16), into the fixture folder. It is not a sandbox: the child imports checkout modules, so a bytecode-cache miss can write the checkout's own `__pycache__`, and APPDATA and LOCALAPPDATA keep their inherited values.
2. **The guard.** The child's first lines (`archiveGuardScript`) run before anything from `tests/` loads.
   - They resolve the archive with the production resolver and the bridge's config (`SystemConfig().archive`).
   - If the path is not inside `PROBOS_DATA_DIR`, the child exits 1 with `BF-1089: the calculator fixture refuses an archive outside its own folder: <path>`.
   - Otherwise it prints `bf1089-archive=<the path relative to PROBOS_DATA_DIR, in POSIX form>` to stderr (`archive.relative_to(owned).as_posix()`). The refusal message keeps the absolute path. Containment is proved here, in the child, by `is_relative_to` on resolved paths; `relative_to` with its default `walk_up=False` yields no `..` step.
3. **The vitest side.** `reportedArchive(stderr)` requires that marker, split on `/` or `\`, to start with the segment `home`, end with `archive.db` and hold no `..` segment. It checks the shape of the child's report: the archive lies under the fixture's `home`, not merely under the folder. It compares no absolute path, so path aliases (8.3 names, junctions, case) and a repeated folder name cannot affect it.
   - A missing or misplaced marker throws, and the throw fails the setup.
   - A failed setup fails every Issue 1378 case in `beforeEach` (`:331-333`).
4. **Folder.** The home lives inside the fixture folder, so the existing cleanup and its check (`:199-201`) cover it.

## 3. The change: `ui/src/__tests__/IntentSurface.bf812.test.tsx`

**Block 1**
SEARCH:
```ts
import { existsSync, statSync } from 'node:fs';
import { mkdir, mkdtemp, realpath, rm, symlink, writeFile } from 'node:fs/promises';
import { tmpdir } from 'node:os';
import { dirname, join, resolve } from 'node:path';
```
REPLACE:
```ts
import { existsSync, statSync } from 'node:fs';
import { mkdir, mkdtemp, readdir, realpath, rm, symlink, writeFile } from 'node:fs/promises';
import { tmpdir } from 'node:os';
import { basename, dirname, join, resolve } from 'node:path';
```

**Block 2**
SEARCH:
```ts
async function loadCalculatorPairs(): Promise<CalculatorPair[]> {
  const started = Date.now();
  const root = resolve(dirname(fileURLToPath(import.meta.url)), '../../..');
  const python = await resolveCalculatorPython(root);
```
REPLACE:
```ts
const calculatorRoot = resolve(dirname(fileURLToPath(import.meta.url)), '../../..');

// BF-1089: the child runs this before anything from tests/ loads. It resolves the archive path the way startup
// does and exits non-zero unless that path lies inside the fixture's own folder (PROBOS_DATA_DIR).
const archiveGuardScript = [
  'import os, sys',
  'from pathlib import Path',
  'from probos.config import SystemConfig, resolve_archive_db_path',
  "owned = Path(os.environ['PROBOS_DATA_DIR']).resolve()",
  'archive = resolve_archive_db_path(SystemConfig().archive).resolve()',
  'if not archive.is_relative_to(owned):',
  "    sys.exit(f'BF-1089: the calculator fixture refuses an archive outside its own folder: {archive}')",
  "print(f'bf1089-archive={archive}', file=sys.stderr, flush=True)",
];

// BF-1089: the child's own home inside the fixture folder; every inherited spelling of an owned name is dropped.
function calculatorChildEnvironment(
  root: string, temporary: string, base: NodeJS.ProcessEnv = process.env,
): NodeJS.ProcessEnv {
  const home = join(temporary, 'home');
  const owned: Record<string, string> = {
    PYTHONPATH: join(root, 'src'),
    PROBOS_DATA_DIR: temporary,
    PROBOS_EMBEDDINGS: 'local',
    PROBOS_NATS_ENABLED: 'false',
    HF_HUB_OFFLINE: '1',
    HOME: home,
    USERPROFILE: home,
    XDG_DATA_HOME: join(home, '.local', 'share'),
  };
  const names = new Set(Object.keys(owned).map((name) => name.toUpperCase()));
  const inherited = Object.entries(base).filter(([name]) => !names.has(name.toUpperCase()));
  return { ...Object.fromEntries(inherited), ...owned };
}

function reportedArchive(stderr: string, temporary: string): string {
  const reported = /^bf1089-archive=(.+)$/m.exec(stderr)?.[1]?.trim() ?? '';
  const segments = reported.split(/[\\/]/);
  const owner = segments.indexOf(basename(temporary));
  if (owner < 0 || segments[owner + 1] !== 'home' || segments[segments.length - 1] !== 'archive.db') {
    throw new Error(`BF-1089: the child reported no archive inside its own home: ${reported || '(none)'}`);
  }
  return reported;
}

async function runArchiveGuard(env: NodeJS.ProcessEnv): Promise<{ code: number; stderr: string }> {
  const python = await resolveCalculatorPython(calculatorRoot);
  return new Promise((accept) => {
    execFile(python, ['-c', archiveGuardScript.join('\n')], {
      cwd: calculatorRoot, shell: false, timeout: 20_000, killSignal: 'SIGKILL',
      maxBuffer: 65_536, encoding: 'utf8', env,
    }, (error, _stdout, stderr) => accept({
      code: error === null ? 0 : typeof error.code === 'number' ? error.code : -1, stderr,
    }));
  });
}

async function loadCalculatorPairs(): Promise<CalculatorPair[]> {
  const started = Date.now();
  const root = calculatorRoot;
  const python = await resolveCalculatorPython(root);
```

**Block 3**
SEARCH:
```ts
    if (remaining <= 0) throw new Error('Calculator setup exhausted its child-work budget');
    const script = [
      'import json, os, runpy, sys',
      "with os.fdopen(os.dup(1), 'w', encoding='utf-8') as protocol:",
```
REPLACE:
```ts
    if (remaining <= 0) throw new Error('Calculator setup exhausted its child-work budget');
    await mkdir(join(temporary, 'home'));
    const script = [
      ...archiveGuardScript,
      'import json, runpy',
      "with os.fdopen(os.dup(1), 'w', encoding='utf-8') as protocol:",
```

**Block 4**
SEARCH:
```ts
        env: {
          ...process.env,
          PYTHONPATH: join(root, 'src'),
          PROBOS_DATA_DIR: temporary,
          PROBOS_EMBEDDINGS: 'local',
          PROBOS_NATS_ENABLED: 'false',
          HF_HUB_OFFLINE: '1',
        },
      }, (error, output, stderr) => {
```
REPLACE:
```ts
        env: calculatorChildEnvironment(root, temporary),
      }, (error, output, stderr) => {
```

**Block 5**
SEARCH:
```ts
    expect(output.stderr).toContain('issue1378-native-stdout-check');
    expect(output.stdout).not.toContain('issue1378-native-stdout-check');
    const batch = parseCalculatorBatch(output.stdout, output.context);
```
REPLACE:
```ts
    expect(output.stderr).toContain('issue1378-native-stdout-check');
    expect(output.stdout).not.toContain('issue1378-native-stdout-check');
    reportedArchive(output.stderr, temporary);
    const batch = parseCalculatorBatch(output.stdout, output.context);
```

**Block 6**
SEARCH:
```ts
      .toThrow('python-fixture exit=0 signal=none stderr-marker');
    expect(() => parseCalculatorBatch('{} trailing', 'bounded-context')).toThrow('bounded-context');
  });
});
```
REPLACE:
```ts
      .toThrow('python-fixture exit=0 signal=none stderr-marker');
    expect(() => parseCalculatorBatch('{} trailing', 'bounded-context')).toThrow('bounded-context');
  });
});

describe('BF-1089 the calculator child never opens the operator archive', () => {
  it('A1 gives the child its own home and drops every inherited spelling of it', () => {
    // A1: the inherited environment names an operator home, one name in mixed case.
    const base = { HOME: 'operator-home', UserProfile: 'operator-profile', XDG_DATA_HOME: 'operator-data', KEPT: 'kept' };
    expect(Object.keys(base)).toEqual(['HOME', 'UserProfile', 'XDG_DATA_HOME', 'KEPT']);
    const temporary = join('owned-root', 'probos-calculator-test-a1');
    const home = join(temporary, 'home');
    const env = calculatorChildEnvironment('repository-root', temporary, base);
    expect(env.HOME).toBe(home);
    expect(env.USERPROFILE).toBe(home);
    expect(env.XDG_DATA_HOME).toBe(join(home, '.local', 'share'));
    expect(env.PROBOS_DATA_DIR).toBe(temporary);
    expect(env.KEPT).toBe('kept');
    expect(Object.keys(env).filter((name) => ['HOME', 'USERPROFILE', 'XDG_DATA_HOME'].includes(name.toUpperCase())))
      .toEqual(['HOME', 'USERPROFILE', 'XDG_DATA_HOME']);
  });

  it('A2 accepts an archive inside the fixture home and creates nothing', async () => {
    const temporary = await mkdtemp(join(tmpdir(), 'probos-calculator-test-'));
    try {
      await mkdir(join(temporary, 'home'));
      const env = calculatorChildEnvironment(calculatorRoot, temporary);
      // A2: the child's home variables point inside the fixture folder.
      expect(env.USERPROFILE).toBe(join(temporary, 'home'));
      const guard = await runArchiveGuard(env);
      expect(guard.code, guard.stderr).toBe(0);
      expect(reportedArchive(guard.stderr, temporary)).toMatch(/archive\.db$/);
      expect(await readdir(join(temporary, 'home'))).toEqual([]);
    } finally {
      await rm(temporary, { recursive: true, force: true, maxRetries: 10, retryDelay: 100 });
    }
  }, 30_000);

  it('A3 refuses a home outside the fixture folder before anything is created', async () => {
    const temporary = await mkdtemp(join(tmpdir(), 'probos-calculator-test-'));
    const decoy = await mkdtemp(join(tmpdir(), 'probos-calculator-decoy-'));
    try {
      const env = {
        ...calculatorChildEnvironment(calculatorRoot, temporary),
        HOME: decoy, USERPROFILE: decoy, XDG_DATA_HOME: join(decoy, '.local', 'share'),
      };
      // A3: the home the child inherits lies outside the fixture folder, and the child resolves its archive there.
      expect(decoy.startsWith(temporary)).toBe(false);
      const guard = await runArchiveGuard(env);
      expect(guard.stderr).toContain(basename(decoy));
      expect(guard.code, guard.stderr).toBe(1);
      expect(guard.stderr).toContain('BF-1089: the calculator fixture refuses an archive outside its own folder');
      expect(guard.stderr).not.toContain('bf1089-archive=');
      expect(await readdir(decoy)).toEqual([]);
    } finally {
      await rm(temporary, { recursive: true, force: true, maxRetries: 10, retryDelay: 100 });
      await rm(decoy, { recursive: true, force: true, maxRetries: 10, retryDelay: 100 });
    }
  }, 30_000);
});
```

- **Reading for the Builder:** if `npx tsc -b` rejects the type of `error.code` in `runArchiveGuard`, keep the logic and cast to `ExecFileException` from `node:child_process`. Record it as a departure.

## 3a. Round 1 repair (M1b), applied to the file at `12e58217b`

Blocks 1-6 stay as the record of M1. Blocks 7-10 apply on top of them.

**Block 7**
SEARCH:
```ts
// BF-1089: the child runs this before anything from tests/ loads. It resolves the archive path the way startup
// does and exits non-zero unless that path lies inside the fixture's own folder (PROBOS_DATA_DIR).
const archiveGuardScript = [
  'import os, sys',
  'from pathlib import Path',
  'from probos.config import SystemConfig, resolve_archive_db_path',
  "owned = Path(os.environ['PROBOS_DATA_DIR']).resolve()",
  'archive = resolve_archive_db_path(SystemConfig().archive).resolve()',
  'if not archive.is_relative_to(owned):',
  "    sys.exit(f'BF-1089: the calculator fixture refuses an archive outside its own folder: {archive}')",
  "print(f'bf1089-archive={archive}', file=sys.stderr, flush=True)",
];
```
REPLACE:
```ts
// BF-1089: the child runs this before anything from tests/ loads. It resolves the archive path the way startup
// does and exits non-zero unless that path lies inside the fixture's own folder (PROBOS_DATA_DIR). When it does,
// the child reports the path relative to that folder, in POSIX form.
const archiveGuardScript = [
  'import os, sys',
  'from pathlib import Path',
  'from probos.config import SystemConfig, resolve_archive_db_path',
  "owned = Path(os.environ['PROBOS_DATA_DIR']).resolve()",
  'archive = resolve_archive_db_path(SystemConfig().archive).resolve()',
  'if not archive.is_relative_to(owned):',
  "    sys.exit(f'BF-1089: the calculator fixture refuses an archive outside its own folder: {archive}')",
  "print(f'bf1089-archive={archive.relative_to(owned).as_posix()}', file=sys.stderr, flush=True)",
];
```

**Block 8**
SEARCH:
```ts
function reportedArchive(stderr: string, temporary: string): string {
  const reported = /^bf1089-archive=(.+)$/m.exec(stderr)?.[1]?.trim() ?? '';
  const segments = reported.split(/[\\/]/);
  const owner = segments.indexOf(basename(temporary));
  if (owner < 0 || segments[owner + 1] !== 'home' || segments[segments.length - 1] !== 'archive.db') {
    throw new Error(`BF-1089: the child reported no archive inside its own home: ${reported || '(none)'}`);
  }
  return reported;
}
```
REPLACE:
```ts
// BF-1089: the marker carries the archive path relative to the fixture folder; it must lie under that folder's home.
function reportedArchive(stderr: string): string {
  const reported = /^bf1089-archive=(.+)$/m.exec(stderr)?.[1]?.trim() ?? '';
  const segments = reported.split(/[\\/]/);
  const inHome = segments[0] === 'home'
    && segments[segments.length - 1] === 'archive.db'
    && !segments.includes('..');
  if (!inHome) {
    throw new Error(`BF-1089: the child reported no archive inside its own home: ${reported || '(none)'}`);
  }
  return reported;
}
```

**Block 9**
SEARCH:
```ts
    expect(output.stdout).not.toContain('issue1378-native-stdout-check');
    reportedArchive(output.stderr, temporary);
```
REPLACE:
```ts
    expect(output.stdout).not.toContain('issue1378-native-stdout-check');
    reportedArchive(output.stderr);
```

**Block 10**
SEARCH:
```ts
  it('A2 accepts an archive inside the fixture home and creates nothing', async () => {
    const temporary = await mkdtemp(join(tmpdir(), 'probos-calculator-test-'));
    try {
      await mkdir(join(temporary, 'home'));
      const env = calculatorChildEnvironment(calculatorRoot, temporary);
      // A2: the child's home variables point inside the fixture folder.
      expect(env.USERPROFILE).toBe(join(temporary, 'home'));
      const guard = await runArchiveGuard(env);
      expect(guard.code, guard.stderr).toBe(0);
      expect(reportedArchive(guard.stderr, temporary)).toMatch(/archive\.db$/);
      expect(await readdir(join(temporary, 'home'))).toEqual([]);
    } finally {
      await rm(temporary, { recursive: true, force: true, maxRetries: 10, retryDelay: 100 });
    }
  }, 30_000);

  it('A3 refuses a home outside the fixture folder before anything is created', async () => {
    const temporary = await mkdtemp(join(tmpdir(), 'probos-calculator-test-'));
    const decoy = await mkdtemp(join(tmpdir(), 'probos-calculator-decoy-'));
    try {
      const env = {
        ...calculatorChildEnvironment(calculatorRoot, temporary),
        HOME: decoy, USERPROFILE: decoy, XDG_DATA_HOME: join(decoy, '.local', 'share'),
      };
      // A3: the home the child inherits lies outside the fixture folder, and the child resolves its archive there.
      expect(decoy.startsWith(temporary)).toBe(false);
      const guard = await runArchiveGuard(env);
      expect(guard.stderr).toContain(basename(decoy));
      expect(guard.code, guard.stderr).toBe(1);
      expect(guard.stderr).toContain('BF-1089: the calculator fixture refuses an archive outside its own folder');
      expect(guard.stderr).not.toContain('bf1089-archive=');
      expect(await readdir(decoy)).toEqual([]);
    } finally {
      await rm(temporary, { recursive: true, force: true, maxRetries: 10, retryDelay: 100 });
      await rm(decoy, { recursive: true, force: true, maxRetries: 10, retryDelay: 100 });
    }
  }, 30_000);
});
```
REPLACE:
```ts
  it('A2 accepts an archive inside the fixture home and leaves that home empty', async () => {
    const temporary = await mkdtemp(join(tmpdir(), 'probos-calculator-test-'));
    try {
      await mkdir(join(temporary, 'home'));
      const env = calculatorChildEnvironment(calculatorRoot, temporary);
      // A2: the child's home variables point inside the fixture folder.
      expect(env.USERPROFILE).toBe(join(temporary, 'home'));
      const guard = await runArchiveGuard(env);
      expect(guard.code, guard.stderr).toBe(0);
      expect(reportedArchive(guard.stderr)).toMatch(/^home\/.+\/archive\.db$/);
      expect(await readdir(join(temporary, 'home'))).toEqual([]);
    } finally {
      await rm(temporary, { recursive: true, force: true, maxRetries: 10, retryDelay: 100 });
    }
  }, 30_000);

  it('A3 refuses a home outside the fixture folder and leaves that home empty', async () => {
    const temporary = await mkdtemp(join(tmpdir(), 'probos-calculator-test-'));
    try {
      const decoy = await mkdtemp(join(tmpdir(), 'probos-calculator-decoy-'));
      try {
        const env = {
          ...calculatorChildEnvironment(calculatorRoot, temporary),
          HOME: decoy, USERPROFILE: decoy, XDG_DATA_HOME: join(decoy, '.local', 'share'),
        };
        // A3: the home the child inherits lies outside the fixture folder, and the child resolves its archive there.
        expect(decoy.startsWith(temporary)).toBe(false);
        const guard = await runArchiveGuard(env);
        expect(guard.stderr).toContain(basename(decoy));
        expect(guard.code, guard.stderr).toBe(1);
        expect(guard.stderr).toContain('BF-1089: the calculator fixture refuses an archive outside its own folder');
        expect(guard.stderr).not.toContain('bf1089-archive=');
        expect(await readdir(decoy)).toEqual([]);
      } finally {
        await rm(decoy, { recursive: true, force: true, maxRetries: 10, retryDelay: 100 });
      }
    } finally {
      await rm(temporary, { recursive: true, force: true, maxRetries: 10, retryDelay: 100 });
    }
  }, 30_000);

  it.each([
    ['Windows', 'bf1089-archive=home/AppData/Local/ProbOS/archive/archive.db\r\n',
      'home/AppData/Local/ProbOS/archive/archive.db'],
    ['Linux', 'issue1378-native-stdout-check\nbf1089-archive=home/.local/share/ProbOS/archive/archive.db\n',
      'home/.local/share/ProbOS/archive/archive.db'],
    ['macOS', 'bf1089-archive=home/Library/Application Support/ProbOS/archive/archive.db\n',
      'home/Library/Application Support/ProbOS/archive/archive.db'],
  ])('A4 reads the %s marker as a path inside the fixture home', (_platform, stderr, expected) => {
    // A4: the stderr text carries the marker line, relative to the fixture folder.
    expect(stderr).toContain(`bf1089-archive=${expected}`);
    expect(reportedArchive(stderr)).toBe(expected);
  });

  it.each([
    ['no marker', 'issue1378-native-stdout-check\n'],
    ['an empty marker', 'bf1089-archive=   \n'],
    ['an absolute POSIX path', 'bf1089-archive=/tmp/probos-calculator-test-a5/home/.local/share/ProbOS/archive/archive.db\n'],
    ['an absolute Windows path', 'bf1089-archive=C:\\Users\\operator\\AppData\\Local\\ProbOS\\archive\\archive.db\r\n'],
    ['a path outside the home', 'bf1089-archive=data/ProbOS/archive/archive.db\n'],
    ['a parent step', 'bf1089-archive=home/../../operator/AppData/Local/ProbOS/archive/archive.db\n'],
    ['a parent step in Windows form', 'bf1089-archive=home\\..\\..\\operator\\archive.db\n'],
    ['another file name', 'bf1089-archive=home/AppData/Local/ProbOS/archive/archive.db-journal\n'],
  ])('A5 refuses %s', (_case, stderr) => {
    // A5: a well-formed marker is accepted, so the refusal below comes from this text.
    expect(reportedArchive('bf1089-archive=home/AppData/Local/ProbOS/archive/archive.db\n'))
      .toBe('home/AppData/Local/ProbOS/archive/archive.db');
    expect(() => reportedArchive(stderr)).toThrow('BF-1089: the child reported no archive inside its own home');
  });
});
```

Notes for the Builder:
- `basename` stays used (A3).
- The `it.each` tuples infer per position: vitest's `each<T extends any[] | [any]>` is at `@vitest/runner` `tasks.d-*.d.ts:696`.
- If `tsc` rejects them, add `as const` to each table and record it as a departure.

## 4. Tests (counts stated here and in §6 only)

On the base, the file holds 14 cases; on the candidate it holds 28: the base's 14, A1, A2, A3, A4's 3 rows and A5's 8 rows. The count is read from the run's `Tests … (N)` line. Expected: B0 8 failed and 20 passed; R1 28 passed; each §6 row red by its named case.

| Case | Premise proved first | Assertion | Red in B0 (§7), and why |
|---|---|---|---|
| A1 | The inherited environment holds a mixed-case `UserProfile` | Each home name points into `<temporary>/home`; one spelling of each survives; `PROBOS_DATA_DIR` and an unrelated key are kept | red: the redirect lines are gone, so `HOME` stays `operator-home` |
| A2 | `USERPROFILE` points at `<temporary>/home` | The guard exits 0 with a marker `home/<...>/archive.db` in POSIX form, and the home stays empty | red at its premise: `USERPROFILE` is no longer set, so the case fails before the child starts |
| A3 | The decoy is outside the folder, and the child's stderr names the decoy (so the resolver read these variables) | Exit 1, the BF-1089 message, no marker, the decoy empty | red at its premise: with M1 and M2 applied the child prints nothing, so its stderr does not name the decoy |
| L1, the setup assertion in `loadCalculatorPairs` | — | `reportedArchive(output.stderr)` | red: the child opens OUTER's archive and prints no marker, so the setup throws and the 5 Issue 1378 cases fail in `beforeEach` |
| A4 (rows: Windows with CRLF, Linux after another line, macOS with a space) | The text carries the marker line | `reportedArchive` returns the relative path | green in B0 and R1 |
| A5 (rows: no marker, an empty marker, absolute POSIX, absolute Windows, outside the home, a parent step, a parent step in Windows form, another file name) | A well-formed marker is accepted in the same case | The row's text throws the BF-1089 message | green in B0 and R1 |
| Green guards | — | the 2 BF-812 cases and the 7 diagnostics cases, unchanged | green in B0 and in R1 |

The base itself never runs with these cases. B0 is the base's child behaviour, so it serves as the red-first run (§7).

## 5. Enumeration (for the reviewer)

**Sites under `ui/` that start a child process.** Run: `rg -n "from 'node:child_process'|runpy|run_path" ui --glob '!node_modules/**'`, then for each Python module run `rg -n "ProbOSRuntime|ArchiveStore|super\(\)\.start" <module>`.

| Site | Python module | Runtime boot |
|---|---|---|
| `src/__tests__/IntentSurface.bf812.test.tsx:10` | `tests/test_hxi_chat_integration.py` | `ProbOSRuntime(...)` at `:240`, `.start()` at `:269`; **this change** |
| `src/components/capability/__tests__/ApprovalWave.test.tsx:4`; `playwright.approval-ui.config.ts:55` | `tests/fixtures/approval_ui_bridge.py` | subclass at `:266`; its own `start` at `:297`; no `super().start` |
| `src/components/bridge/__tests__/BridgeFaults.test.tsx:4` | `tests/test_ad1207_fault_visibility.py` (`_serve_bridge`, `:805`) | no `ProbOSRuntime` |
| `src/components/workspace/__tests__/ownedStepsApi.test.ts:1` | `tests/test_ad1192_owned_steps_dm.py` | no `ProbOSRuntime` |
| `src/__tests__/helpers/consultedEvidenceBridge.ts:38` | `tests/fixtures/consulted_evidence_bridge.py` | subclass at `:199`; no `super().start` |
| `e2e/live-tool-progress.spec.ts:2` | `tests/fixtures/ad1174_progress_bridge.py` | subclass at `:97`; its own `start` at `:170`; no `super().start` |
| `playwright.ad1192.config.ts:98` | `ui/e2e/fixtures/ad1192_backend.py` | no `ProbOSRuntime` |
| `playwright.ad1174/ad1192/consulted-evidence.config.ts` (`execFileSync`) | `process.execPath -e` (a Node port picker) | not Python |

`rg -l "ArchiveStore" tests/fixtures` prints `tests/fixtures/archive_isolation.py` alone.

## 6. Mutation table

**Rules:**
- Each `old` is one line, and `grep -c -F` prints 1 for it in the file.
- The baseline (R1) passes first.
- Restore the file after every row.
- A kill counts only when it comes from the named case.
- Record the base tree and the file's sha256; this is the campaign of record.
- Every row runs under §7's outer redirect.

**Run:** §7's command.

| Row | `old` (once in the repaired file) | `new` | Killed by (where) |
|---|---|---|---|
| M1 | `  'if not archive.is_relative_to(owned):',` | `  'if False:',` | A3, at the BF-1089 message assertion. `relative_to` raises, so the child exits 1 with a traceback that names the decoy but has no message. |
| M2 | `  "print(f'bf1089-archive={archive.relative_to(owned).as_posix()}', file=sys.stderr, flush=True)",` | (line deleted) | A2, at `reportedArchive` (no marker) |
| M3 | `  "owned = Path(os.environ['PROBOS_DATA_DIR']).resolve()",` | `  'owned = Path.home().resolve()',` | A3, at its premise: the child accepts the decoy home and prints a marker relative to it, so stderr does not name the decoy. A2 is red too. |
| M4 | `  const inHome = segments[0] === 'home'` | `  const inHome = true` | A5, rows "an absolute POSIX path", "an absolute Windows path" and "a path outside the home" |
| M5 | `    && segments[segments.length - 1] === 'archive.db'` | `    && true` | A5, row "another file name" |
| M6 | `    && !segments.includes('..');` | `    && true;` | A5, rows "a parent step" and "a parent step in Windows form" |

Totals: 6 rows. B0 (§7) is the red-first run, not a row.

## 7. Runs and the live archive (the orchestrator; a window with no gate running)

**Command** (capped runner, `--maxWorkers=1`, `-MaxTreeMB 2560`, wall limit 900 s), from `ui/`:
```
npx vitest run src/__tests__/IntentSurface.bf812.test.tsx --maxWorkers=1
```

**Outer redirect, for every run.** Use a fresh empty folder, `%TEMP%\probos-bf1089-outer-<n>` (OUTER). Set these in that run's environment only, never in the orchestrator's own shell:
- `HOME=OUTER`
- `USERPROFILE=OUTER`
- `XDG_DATA_HOME=OUTER\.local\share`
- `PROBOS_TEST_PYTHON=d:/ProbOS/.venv/Scripts/python.exe`, so the calculator setup and A2/A3's `resolveCalculatorPython(calculatorRoot)` take the override and run no `git`. The diagnostics cases call the resolver with an empty override map (`:471` and `:520` at `12e58217b` reach its Git fallback) and run `git` directly (`:499-512`) by design; those calls run under OUTER.

**Pre-check, once per OUTER, in the same environment, with `PYTHONPATH=<tree>\src`.** It must print a path under OUTER; otherwise stop.
```
d:/ProbOS/.venv/Scripts/python.exe -c "from probos.config import SystemConfig, resolve_archive_db_path; print(resolve_archive_db_path(SystemConfig().archive))"
```

**The live archive (LIVE), once, before any redirect.** In the orchestrator's original environment, with `PYTHONPATH=<tree>\src`, run the pre-check command; the path it prints is LIVE. Record whether LIVE equals `$env:LOCALAPPDATA\ProbOS\archive\archive.db`. LIVE is the file audited.

**Before and after each run, in the orchestrator's own shell:**
- `(Get-Item LIVE) | Select LastWriteTimeUtc, Length`
- `Test-Path OUTER\AppData\Local\ProbOS\archive\archive.db`

| Run | Tree | Expected vitest result | Expected OUTER archive |
|---|---|---|---|
| B0 | Candidate with these scratch edits: delete `    HOME: home,`, `    USERPROFILE: home,` and `    XDG_DATA_HOME: join(home, '.local', 'share'),` (each prints 1 with `grep -c -F`), and apply §6's M1 and M2 (with M1 alone, the marker's `relative_to` raises before the runtime starts, so OUTER's archive would never be opened) | §4's B0 result, each case for its §4 reason | **exists**: the defect, shown on a decoy |
| R1 | Candidate | §4's R1 result | absent |
| M1-M6 | §6 | red by the named case | absent |

- **Live file.** It stays unchanged across every run. Other trees' unfixed copies can still change it, so report any change together with the runs active at that time.
- **Scratch edits.** B0 and the rows are scratch edits; restore the file by its sha256 afterwards.
- **Whole UI suite.** Run it once on the frozen candidate, also under an outer redirect.

## 8. Milestones (each Builder delegation about 150 tool calls or fewer; §0's Python rule applies)

| M | Who | Files | Commands | Commit body records |
|---|---|---|---|---|
| M1 | Builder | the test file | §3 blocks 1-6; `npx tsc -b` from `ui/`; `grep -c -F` prints 1 for each §6 `old` and each of B0's three lines | the file's sha256; `Refs #2192` |
| M1b | Builder | the test file | §3a blocks 7-10; `npx tsc -b` from `ui/`; `grep -c -F` prints 1 for each §6 `old` and each of B0's three lines | the file's sha256; `Refs #2192` |
| M2 | Orchestrator | none | §7: B0, R1, M1-M6 | the campaign of record |
| M3 | Orchestrator | Build notes, `PROGRESS.md`, `DECISIONS.md`, ledger pair | §12 (its script pastes the texts; it runs the ledger commands) | the tracking |

- The Builder never runs this file's vitest cases, because they start Python.
- No `git stash`. Stage by path, never `git add -A`.
- List every judgement made where this prompt is silent.

## 9. What does not change

- `tests/test_hxi_chat_integration.py`, `tests/conftest.py` and `tests/fixtures/archive_isolation.py` (#1632's pytest guard).
- `src/probos/config.py` and `startup/cognitive_services.py`.
- The fixture's budgets (`:132-133`, `:202-203`), its JSON protocol and its stdout/stderr split.
- TEMP, TMP, TMPDIR, APPDATA and LOCALAPPDATA in the child.
- The §5 sites.

## 10. Follow-ups

**Considered, deferred:**
- A shared helper for vitest children that boot the runtime: extract it when a second such site appears.
- The credential store's `gh auth token` read in the child (`credential_store.py:121`): a read with no keyring write, unchanged by this slice.

**Considered, rejected:**
- `PYTHONDONTWRITEBYTECODE=1` in the child: it widens this slice toward a process sandboxing it does not need; the write it prevents lands in the checkout's own `__pycache__` (`.gitignore:8`), not in operator data.
- Comparing the absolute marker with `realpathSync.native(temporary)` on the vitest side: alias and case handling differ by platform; the relative marker (§2, item 2) removes the question.

## 11. Review brief (paste to the Diff Reviewer)

> **Change.** BF-1089 (#2192), UI test only. The HXI calculator fixture's Python child gets a home inside its own temporary folder. Its first lines check, with the production resolver, that the Ship's Archive lies inside that folder, and exit non-zero otherwise. Contract: `prompts/bf-1089-vitest-calculator-archive-isolation.md`, section 2.
>
> **Verify these properties:**
> 1. The child cannot inherit the operator's home under any spelling of `HOME`, `USERPROFILE` or `XDG_DATA_HOME` (A1).
> 2. The guard runs before `run_path`, so before anything from `tests/` and before `runtime.start()`. It resolves with `SystemConfig().archive`, the config `_calculator_bridge` builds (`test_hxi_chat_integration.py:237-239`), and compares against `PROBOS_DATA_DIR`, never against a value derived from the redirected names (A3).
> 3. A refusal or a missing marker reaches the Issue 1378 cases as a failure naming BF-1089, never as a skip or a pass (`:331-333`).
> 4. The home and the archive path the fixture's child uses lie inside the fixture folder, and the existing removal check (`existsSync(temporary)` after `cleanupCalculatorDirectory`) still covers them. The redirect is not a sandbox (section 2, item 1, Scope).
> 5. TEMP, TMP and TMPDIR are inherited, with the premise and the Windows fallback stated in section 2, item 1.
> 6. The A2 and A3 children are killed before their case's timeout. A3 allocates its decoy inside the `try` that removes the fixture folder and removes the decoy in its own `finally`, so each allocated folder's removal is attempted even when the other's fails.
> 7. The marker is the archive path relative to the fixture folder (section 2, item 2); `reportedArchive` accepts each A4 row and refuses each A5 row, and each §6 row M4-M6 is killed by its named A5 rows.
>
> **Consumers.** The `ui-tests` CI job on Linux (`ci.yml:230-274`); `_calculator_bridge`; the orchestrator's capped runner.
>
> **Live probes.** None.

## 12. Tracking (M3, the orchestrator, in this order)

**Verify-first:** `grep -c -F "### BF-1089 -- " DECISIONS.md` prints 0. Note the top entry of `PROGRESS.md` and the first `### ` heading under `## Era V` on the build day.

1. **This prompt:** append `## Build notes` with the campaign of record (B0, R1 and the rows, with the file's sha256 and base) and any departures.
2. **`PROGRESS.md`:** a new top entry, `**BF-1089 (<date>), #2192 -- the HXI calculator fixture no longer opens the operator's Ship's Archive.**` Bullets:
   - Cause (§1);
   - Change (§2; no `ui/dist` rebuild, no restart);
   - Tests: "§4's counts; the campaign of record";
   - Census (§5);
   - Contract path.
3. **`DECISIONS.md`:** directly under `## Era V`, above the current first entry. ASCII:

   ### BF-1089 -- the HXI calculator fixture's Python child gets its own home and refuses any archive outside its folder (<date>, #2192)
   - **The rule.** A vitest fixture that boots a ProbOS runtime in a Python child gives the child a home inside its own temporary folder (HOME, USERPROFILE and XDG_DATA_HOME, with inherited spellings dropped). Before anything from tests/ loads, the child checks that the production resolver puts the Ship's Archive inside that folder; otherwise it exits non-zero and the fixture fails with the BF-1089 message. When it is inside, the child reports the path relative to the folder, and the fixture requires that path to lie under home.
   - **Why.** BF-919's guard (#1632) lives in tests/conftest.py, which a runpy child never loads, so the fixture opened the operator's archive on every run.
   - **Not covered.** The redirect is not a sandbox: APPDATA, LOCALAPPDATA and the temporary-folder variables are not redirected, a bytecode-cache miss can write the checkout's own __pycache__, and the credential store's read of the GitHub token is unchanged; the other vitest and Playwright Python children do not call production `ProbOSRuntime.start()` at this base (census in the contract, section 5).
   - **Rejected.** Patching resolve_archive_db_path or ArchiveStore inside the child (it covers the archive alone, not other home readers); setting archive.db_path (the bridge builds its config inside tests/, and ArchiveConfig takes db_path from a plain default, not from the environment); comparing an absolute marker path with the fixture folder on the vitest side (path aliases differ by platform; the child reports the path relative to its folder instead).
4. **`docs/development/roadmap.md`:** no row.
5. **The ledger pair:** `d:/ProbOS/.venv/Scripts/python.exe scripts/gen_ad_ledger.py`, without `--online`.
6. **One documents commit:** stage by path.
7. **Verify:** `gen_ad_ledger.py --check` exits 0.

## 13. PR text rules and the live check

**Subject:** no `AD-` or `BF-`, and none of close, fix or resolve. Example: `HXI tests: the calculator fixture's Python child gets its own home and refuses the operator's archive`.

**Body:**
- UI test only; no `ui/dist` rebuild, no vessel restart.
- Decided by the Architect: the redirect goes in the child's environment; a guard before start; the census.
- Review rounds and `Size findings: <n>`.
- The gate label `bf-1089` (or the batch label it joins), its kind and its worker count.
- The body ends with exactly `Closes #2192.`

**Commit messages** end their prose with `Refs #2192`, before the trailers.

**Pre-push scan:** BF-1088 §13's `grep` over the commits and the title, and over the body with its final `Closes #2192.` line removed, prints nothing.

**The live check:** none. Nothing in the product changes; this is a test file that is not part of the bundle.

Before the merge: `scripts/nightly_status.py --check-merge`.

## 14. Acceptance criteria

1. Each §6 `old` and each of B0's three lines prints 1 with `grep -c -F`.
2. `git diff --name-only origin/main...HEAD` lists exactly: the test file, this prompt, `PROGRESS.md`, `DECISIONS.md` and the ledger pair.
3. `npx tsc -b` exits 0. R1 passes with §4's count. B0 shows §7's results, including the OUTER archive.
4. The campaign of record shows each §6 row killed by its named case, with the live archive unchanged.
5. `gen_ad_ledger.py --check` exits 0, and `grep -c -F "### BF-1089 -- " DECISIONS.md` prints 1.
6. The broad gate is green with a receipt: `scripts/run_test_gate.py --label bf-1089 --receipt logs/gates/bf-1089.receipt.json`, or the batch label it joins.
7. The §13 scan prints nothing.
8. Verify all changes comply with the Engineering Principles in `.github/copilot-instructions.md`.

## 15. Prior Art and Blind Spots

**Internal prior art:**
- `tests/fixtures/federation_cluster.py:146-166`, `child_env`: home redirect for ProbOS children. **Adopted, narrowed** to the three names the resolver reads.
- `tests/fixtures/archive_isolation.py:71-102`: a refusal before opening. **Adapted** into a path check before start in the child, rather than an `ArchiveStore` patch.

**External prior art:** skipped. This is ProbOS plumbing, and the platform rules come from the stdlib (`ntpath.py:366-375`, `posixpath.py:271-284`). The reference-projects review does not apply to a bug fix.

**Blind spots, each settled:**
- Windows environment names are case-insensitive: inherited spellings are dropped (A1).
- Short (8.3), junction or case-different temp paths: the child compares resolved paths and reports the archive relative to its folder, so the vitest side compares no absolute path (§2, item 3).
- Git for Windows reads `HOME` (`tests/test_bf892_spawn_env.py:240`): both ProbOS Git stores set their identity per repository (`records_store.py:741`, `knowledge/store.py:1067`).
- The home sits inside the data folder: R1 is the measured check.
- Unfixed copies in other trees keep touching the live file until they rebase: §7 treats the live-file check as evidence only in a quiet window.

## 16. Verified Against Codebase (2026-12-19, base `f686550d210c101c29d299adbb1a012bd973df9a`, clean)

```
ui/src/__tests__/IntentSurface.bf812.test.tsx
  11-14  imports (fs, fs/promises without readdir, os, path without basename)
  122    async function loadCalculatorPairs()
  124    const root = resolve(dirname(fileURLToPath(import.meta.url)), '../../..');
  133-136 budget check; script = [ 'import json, os, runpy, sys', "with os.fdopen(...)"
  139    runpy.run_path('tests/test_hxi_chat_integration.py', run_name='probos_test_bridge')
  146    execFile(python, ['-c', script], {
  153-160 env: {...process.env, PYTHONPATH, PROBOS_DATA_DIR, PROBOS_EMBEDDINGS, PROBOS_NATS_ENABLED, HF_HUB_OFFLINE}
  176-178 stderr/stdout native-check expects; parseCalculatorBatch
  199-201 cleanupCalculatorDirectory; existsSync(temporary) false
  208-211 calculatorSetup captures error;  331-333 beforeEach rethrows
  490-493 final lines of 'Issue 1378 fixture failure diagnostics'
tests/test_hxi_chat_integration.py:237-242, 269, 308, 320-350 (337-343 folder check)
src/probos/config.py:2642-2666 resolve_archive_db_path;  3928 class SystemConfig(BaseModel)
src/probos/config_models/knowledge.py:389-390 ArchiveConfig enabled=True, db_path=""
src/probos/startup/cognitive_services.py:768-786 archive open;  596-597 knowledge -> data_dir
src/probos/knowledge/embeddings.py:170-173 PROBOS_EMBEDDINGS=local returns None
cpython-3.12 Lib/pathlib.py:1198-1202; ntpath.py:366-375; posixpath.py:271-284
d:/ProbOS/.venv/pyvenv.cfg: version_info = 3.12.13, home = <absolute uv path>
.github/workflows/ci.yml:230-274 ui-tests on ubuntu-latest
ui/tsconfig.json: target/lib ES2020, include ["src"];  ui/package.json:46 vitest 4.1.12
ui/node_modules/@types/node/child_process.d.ts:963 ExecFileException code?: string | number | null
Round 1 (2026-12-19, candidate 12e58217b):
ui/src/__tests__/IntentSurface.bf812.test.tsx 124-135 archiveGuardScript; 157-165 reportedArchive; 230 setup call;
  565-602 A2, A3; 471, 520 resolveCalculatorPython(..., {}) reach the Git fallback (75); 499-512 runGit
cpython-3.12 Lib/pathlib.py:663 relative_to(..., walk_up=False); :682 ValueError "is not in the subpath of"
cpython-3.12 Lib/tempfile.py:156 _candidate_tempdir_list; :169 expanduser(r'~\AppData\Local\Temp')
tests/test_hxi_chat_integration.py:337-343 raises ValueError unless the data dir's parent is gettempdir()
.gitignore:8 __pycache__/
ui/node_modules/@vitest/runner/dist/tasks.d-*.d.ts:696 each<T extends any[] | [any]> (tuple inference)
```

### Absence Verified (2026-12-19)

```
CLAIM: ArchiveConfig takes no value from the environment (SystemConfig as a whole does: the reads below)
RUN:   rg -n "os\.environ|os\.getenv|BaseSettings|env_prefix" src/probos/config.py src/probos/config_models
FOUND: config.py:343 PROBOS_LLM_URL; config.py:2660 XDG_DATA_HOME (inside resolve_archive_db_path, a redirected name);
       config.py:3701 PROBOS_NATS_ENABLED (set by the fixture); config_models: (nothing)
       config_models/knowledge.py:386-390 class ArchiveConfig(BaseModel): enabled = True, db_path = ""
HOLDS: yes, for ArchiveConfig

CLAIM: no other ui/ child-process site boots ProbOSRuntime.start()
RUN:   section 5's two commands
FOUND: section 5's table
HOLDS: yes

CLAIM: during the boot, the archive is the one write that derives from the home
RUN:   rg -n "Path\.home\(\)|expanduser" src/probos
FOUND: runtime.py:254, execution/workspace.py:82, cognitive/scout.py:37 (each reads PROBOS_DATA_DIR first: :250, :78, :33);
       knowledge/store.py:113 (bypassed by cognitive_services.py:596-597); security/file_access.py:473 (a read);
       utility organizer/productivity agents (inside perceive/act); doctor, desktop, migration, __main__ (not on the boot path)
HOLDS: yes

CLAIM: the boot downloads no model and reads no Hugging Face cache path
RUN:   rg -n "hf_hub_download|snapshot_download|HF_HOME|XDG_CACHE_HOME" src/probos
FOUND: execution/command_env.py:47 (an allow-list of names for spawned commands)
HOLDS: yes

CLAIM: the credential store writes no keyring entry
RUN:   rg -n "set_password" src/probos/credential_store.py
FOUND: (nothing)
HOLDS: yes
```

## Build notes

Written at M3 on 2026-12-19 from the tree at `c4e5c5be7c88c237cccd1f717a11cad411052ff4` (branch `fix/bf-1089-vitest-fixture-archive-isolation-20261219`), the Builders' reports and the orchestrator's own runs. Counts of cases and rows are section 4's and section 6's, stated there once; the figures below are measurements, each labelled with its command and tree.

### What was built

| Commit | What it is | Tree | `ui` tree |
|---|---|---|---|
| `16cdc1a9eb4ce86a33397014022fb6f72f9a2a10` | this prompt: the Architect's draft (`Drafted by: claude-architect`, a read-only consult of 2026-12-19, 12:20Z to 12:34Z, against `f686550d2`), copied byte for byte by the orchestrator's extraction script (`extract_architect_prompt.py`, not in the repository) | `f4cd6b9c6c3841e8aa559933ab2d8a45bdf5efcb` | `19ca3b47e1ce7a9a818d4d4bd68df0eb4e0a1d81` |
| `12e58217b9155882ad7048088e7d8f5fbb569d2e` | M1 (Builder `bf1089-m1`): section 3's blocks 1 to 6 in the test file; no production line | `aa12113f0a43616b8629e83a426cb0f579e63c03` | `35c550199456583db6e7c8c93a57c6e8e10cbeee` |
| `c27cb718840aa68a317bd498f0ffdb1bb43bff10` | the round-1 repair's contract amendment: the Architect's answer pasted by the orchestrator's script (`apply_bf1089_repair1.py`, not in the repository); no `ui` file changes | `4d9ddb9ba35d0bf1e93eb99b6f011e101f128039` | `35c550199456583db6e7c8c93a57c6e8e10cbeee` |
| `c4e5c5be7c88c237cccd1f717a11cad411052ff4` | M1b (Builder `bf1089-m1b`): section 3a's blocks 7 to 10 in the test file; no production line | `4bdb1e97e91ee75b04743d3aab129b6a874a990a` | `7b8c488a9d1aa6300a414bdbc29967dd49961808` |

This change's base is `origin/main` `f686550d210c101c29d299adbb1a012bd973df9a`. `git diff --name-status f686550d2 c4e5c5be7c88c237cccd1f717a11cad411052ff4 -- ui`, at `c4e5c5be7c88c237cccd1f717a11cad411052ff4`:

```
M	ui/src/__tests__/IntentSurface.bf812.test.tsx
```

`git diff --numstat f686550d2 c4e5c5be7c88c237cccd1f717a11cad411052ff4 -- ui`, at `c4e5c5be7c88c237cccd1f717a11cad411052ff4`:

```
157	12	ui/src/__tests__/IntentSurface.bf812.test.tsx
```

The test file is the contract's blocks byte for byte. The orchestrator's script `check_blocks_bf1089.py` (not in the repository) applied section 3's blocks 1 to 6 to the base's file and emitted the expected file; M1's file has the same sha256, `FE869574F38678E0F6651CAB27285A775A46F32322B3B3710D9E545AEBFE82D7` (working-tree line endings). After the round-1 repair the script `check_blocks_bf1089_r1.py` (not in the repository) applied section 3a's blocks 7 to 10 to M1's file the same way, asserting that each SEARCH occurs once, and M1b's file has the same sha256, `F63941492FB599446A425B4D113CB2A7D3267ADB07AEF6DCF05C3ACEB11BACFF`. Git blob, first 12 hex digits (`git rev-parse c4e5c5be7c88c237cccd1f717a11cad411052ff4:ui/src/__tests__/IntentSurface.bf812.test.tsx`): `afa019165321`.

### Red first

The base never runs the new cases, so the red-first run is B0, the base's child behaviour recreated on the candidate by scratch edits (section 7): the three redirect lines deleted and the guard neutered and silent (M1 and M2). It ran behind the outer home redirect of section 7, on the tree of `c4e5c5be7c88c237cccd1f717a11cad411052ff4`, and the file was restored by sha256 afterwards.

- **B0** (`30.2 s` wall, `25.3 s` in the runner): `Tests  8 failed | 20 passed (28)`; the messages are the lines of its log:

| Case | Failure message |
|---|---|
| A1 | `expected 'operator-home' to be 'owned-root\probos-calculator-test-a1\...' // Object.is equality` |
| A2 | `expected '%USERPROFILE%\AppData\Local\Temp\pro...' to be '%USERPROFILE%\AppData\Local\Temp\pro...' // Object.is equality` |
| A3 | `expected '' to contain 'probos-calculator-decoy-83Rj2H'` |
| the Issue 1378 cases (5 in the log) | `BF-1089: the child reported no archive inside its own home: (none)` |

- The passing cases are the BF-812 cases, the diagnostics cases and the rows of A4 and A5. A2 and A3 fail at their premise assertions (the redirect line is gone, so `USERPROFILE` is OUTER's; the neutered child prints nothing, so its stderr does not name the decoy), as the contract's section 4 says.
- OUTER archive created by the neutered child: `True` (the defect, shown on a decoy home, the section 7 expectation); the live file was unchanged: `True`.

### Campaign of record (M2)

Each run is `tools/run_bf1089_rows.py` (the orchestrator's script, not in the repository) calling its capped runner: one worker, 2,560 MB tree cap, a fresh empty OUTER home per run, on the tree of `c4e5c5be7c88c237cccd1f717a11cad411052ff4`; the test file's sha256 before each run is M1b's, and each scratch edit was reverted by restoring the file's bytes and comparing the sha256. A kill counts only when it comes from the case the row names.

| Run | Scratch edit | `Tests` line | Cases that failed | OUTER archive | Live file unchanged |
|---|---|---|---|---|---|
| R1 | none (the candidate as built) | 28 passed (28) | none | False | True |
| M1 | the guard never refuses (`if False:`) | 1 failed, 27 passed (28) | A3 | False | True |
| M2 | the guard prints no marker | 6 failed, 22 passed (28) | A2 and 5 Issue 1378 cases | False | True |
| M3 | the guard compares with `Path.home()`, not the fixture folder | 7 failed, 21 passed (28) | A2, A3 and 5 Issue 1378 cases | False | True |
| M4 | the first-segment test of `reportedArchive` replaced by `true` | 3 failed, 25 passed (28) | A5 rows: a path outside the home; an absolute POSIX path; an absolute Windows path | False | True |
| M5 | the last-segment test of `reportedArchive` replaced by `true` | 1 failed, 27 passed (28) | A5 rows: another file name | False | True |
| M6 | the parent-step test of `reportedArchive` replaced by `true` | 2 failed, 26 passed (28) | A5 rows: a parent step; a parent step in Windows form | False | True |

Restore failures: 0 (each run restored the file's bytes and compared the sha256).

**The live archive.** The path the production resolver names in the orchestrator's original environment (section 7) is `%USERPROFILE%\AppData\Local\ProbOS\archive\archive.db`; it equals the LOCALAPPDATA-based path on this host: `True`.
Before and after each of the runs above and B0 its `LastWriteTimeUtc` and length were `2026-12-19 09:41:45.143Z length 61440`, and `LIVE UNCHANGED` was `True` in each run; other trees' unfixed copies of this fixture can still change the file, so a change would be reported with the runs active at that time.

**Cap culprit.** R1 peaked at `1,335` MB of process tree (the capped runner's `peakTreeMB`, one worker), above the 1,024 MB cap of the guarded runs: this file boots a real Python runtime and runs only under the capped runner in a window with no gate.

### Review round 1 and its repair

The first review (a fresh `Diff Reviewer` on `gpt-6.1-sol`, the whole candidate at `12e58217b`, a read-only review that ran no test) returned NOT READY with `Size findings: 0` and the findings F1 to F8. The Architect read each and ruled; the contract amendment is the commit `c27cb7188` and the test repair is M1b.

| Finding | Priority | What it was | Resolution |
|---|---|---|---|
| F1 | P2 | `reportedArchive` checked the first segment equal to the fixture folder's name, which is a shape check and not the folder | The child reports the archive path relative to the fixture folder (`archive.relative_to(owned).as_posix()`); `reportedArchive(stderr)` accepts a first segment `home`, a last segment `archive.db` and no `..`; cases A4 and A5 pin it and rows M4 to M6 kill each weakening |
| F2 | P2 | The live-file audit used the LOCALAPPDATA path, not the path the resolver names | Section 7 audits the path the production resolver names in the original environment; on this host it equals the LOCALAPPDATA-based path (see above) |
| F3 | P3 | A2's reason in B0 was wrong: its premise assertion fails before the child starts | Sections 4 and 7 say so; B0 is the three deletions plus M1 and M2 |
| F4 | P3 | "SystemConfig reads no environment" is false | The claim is narrowed to `ArchiveConfig`, and the census states its command (section 16) |
| F5 | P3 | "The resolver never runs git" is false for the diagnostics cases | The sentence is qualified to the calculator setup and A2 and A3 (section 7) |
| F6 | P3 | Isolation claims and the titles of A2 and A3 were broader than their assertions | The titles say what is asserted; section 2 states that the redirect is not a sandbox; `PYTHONDONTWRITEBYTECODE` is considered and rejected (section 10) |
| F7 | P3 | A3 allocated two folders before its `try`, and a failed removal skipped the second | The decoy is allocated inside the fixture folder's `try` and removed in its own `finally` |
| F8 | P3 | M3 was a Builder milestone that needs Python | M3 is the orchestrator's, and its reference is section 12 |

### Review round 2 and its repair

The second review (a fresh `Diff Reviewer` on `gpt-6.1-sol`, the delta `refs/review/bf1089-c1..refs/review/bf1089-c2` at `810a1de91`, read-only apart from reading the orchestrator's saved run records) returned NOT READY with `Size findings: 0` and the findings F9 to F11, all P3 and documentation only; it held F6 of round 1 open until F9 is repaired. The repair is a documentation-only commit.

| Finding | Priority | What it was | Resolution |
|---|---|---|---|
| F9 | P3 | Section 2's sentence on the Windows temporary directory promised an outcome for unusable inherited variables, but Python takes the first usable candidate of a longer list | The sentence states the bridge's requirement (the fixture's parent equals the directory the child's `tempfile.gettempdir()` selects), the selection rule and that a home-derived candidate can be selected, and says that a mismatch fails visibly |
| F10 | P3 | "The other children boot no runtime" is broader than the census: `ApprovalUiBridge` subclasses `ProbOSRuntime` and has its own `start()` | Section 12's DECISIONS text and `DECISIONS.md` say that the other children do not call production `ProbOSRuntime.start()`, which is what the census in section 5 shows |
| F11 | P3 | Departure 1 of these notes stated line counts of the orchestrator's briefs without the command or the tree | The departure is deleted |

### Departures

1. No block needed a departure: the Builder's guarded `tsc` run (`tsc_guarded.ps1`, exit 0, on the tree of `c4e5c5be7c88c237cccd1f717a11cad411052ff4`) accepted the tuple types of the `it.each` tables of A4 and A5, so section 3a's fallback (`as const`) was not used.

### Findings recorded

1. R1 passes the whole file, the diagnostics cases included, with `HOME`, `USERPROFILE` and `XDG_DATA_HOME` of the orchestrator's process pointing at OUTER: the diagnostics' direct `git` calls and the resolver's Git fallback (review finding F5) run under that home and do not fail.
2. The guard imports checkout modules before it checks the archive, so a bytecode-cache miss can write the checkout's own `__pycache__`, which lies outside the fixture folder (review finding F6, part a). This is not new behaviour of the child and is not changed; section 2 (Scope) states it and section 10 records `PYTHONDONTWRITEBYTECODE` as considered and rejected.
3. The whole UI suite had not been run on this candidate when these notes were written; it runs once on the frozen candidate, behind the same kind of redirect, and the pull request carries the result.
