# ProbOS Cowork Base Image (AD-815d)

Default container image consumed by AD-815a `TaskSession` runs when no
custom `container_image` is set. Provides:

* Python 3.12-slim base on a non-root `probos` UID 1500 user
* `/workspace` mountpoint (matches AD-799 per-thread workspace mount)
* Pre-installed office / PDF / data / markup / HTTP stack
* Playwright + Chromium pre-installed (powers AD-815f)
* Entrypoint that auto-installs declared extras (AD-815e)

## Build

```bash
docker build -t probos/cowork-base:latest docker/cowork-base
```

Image size ≈ 1.5 GB (Chromium dominates). First build is ~3-5 min on
broadband; subsequent rebuilds reuse layers.

## Pinned versions (AD-815d-pins)

The Python cohort is pinned in `requirements.txt` beside the `Dockerfile`, the
one place to change it (#1905 F3): the `Dockerfile` installs that file, and
Dependabot's pip entry for this directory reads it. The base image is
`python:3.12-slim`. A pin bump is its own change: rebuild the image and run the
smoke test below (or the slow build test in `tests/test_ad815d_cowork_base.py`,
which runs where Docker is available or with `COWORK_SMOKE=1`).

## Smoke test

After building locally:

```bash
docker run --rm probos/cowork-base:latest \
  python -c "import docx, openpyxl, pptx, weasyprint, pandas, playwright; print('OK')"
```

Expected output: `OK`.

## AD-815e — declaring extra packages

The entrypoint inspects two sources for extra packages to install at
startup:

1. `/workspace/requirements.txt` or `/workspace/scratch/requirements.txt`
2. The `PROBOS_PIP_EXTRAS` env var (comma-separated)

Installs use `pip install --user --no-deps` so the base cohort stays
internally consistent. Failed installs log a warning and continue;
successful installs are summarized in a final `AD-815e: installed
extras: [...]` line that the runtime parses into
`task_session_runs.pip_installed_extras`.

## AD-815f — Playwright usage

Chromium is pre-installed at build time. Inside a TaskSession the agent
can:

```python
from playwright.sync_api import sync_playwright

with sync_playwright() as p:
    browser = p.chromium.launch(headless=True)
    page = browser.new_page()
    page.goto("https://example.com")
    page.screenshot(path="/workspace/outputs/screenshot.png")
    browser.close()
```

The CDP "shared browser" mode (operator's local browser session) is
documented in AD-815f.

## Honest-degrade

If this image is not present on the host, the `DockerContainerSandbox`
backend (AD-798) returns a `CommandOutcome` with
`error="image not found: probos/cowork-base:latest"` rather than
silently falling back to a different image. Operators see the gap and
can either pull/build the image or set a custom `container_image` on
the TaskSession.
