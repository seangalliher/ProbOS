# AD-815d: ProbOS Cowork base image.
#
# Provides the default container that AD-815a TaskSessions run in when the
# operator doesn't override container_image. The Python cohort's pins are in
# the adjacent requirements.txt (#1905 F3); a bump is its own change. #1905 F16:
# .github/workflows/cowork-image.yml builds this image and runs smoke/cowork_smoke.py in it (README.md).
#
# Architecture: python:3.12-slim base + non-root user + pre-installed
# office/PDF/Playwright stack + entrypoint that honors per-session
# requirements.txt (AD-815e auto pip-install).

FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1 \
    DEBIAN_FRONTEND=noninteractive

# System deps: Playwright Chromium needs a long list of libs; WeasyPrint
# needs the fontconfig + cairo stack. Apt install in one layer to keep
# image size sane.
RUN apt-get update && apt-get install -y --no-install-recommends \
        # Playwright (Chromium runtime deps)
        libnss3 libnspr4 libdbus-1-3 libatk1.0-0 libatk-bridge2.0-0 \
        libcups2 libdrm2 libxcomposite1 libxdamage1 libxfixes3 \
        libxrandr2 libgbm1 libxkbcommon0 libpango-1.0-0 libcairo2 \
        libasound2 libatspi2.0-0 \
        # WeasyPrint / cairo / fontconfig
        libpangocairo-1.0-0 libpangoft2-1.0-0 libharfbuzz-subset0 fonts-liberation \
        # build/runtime convenience
        ca-certificates curl tini \
    && rm -rf /var/lib/apt/lists/*

# Non-root user + workspace mount point.
RUN useradd --create-home --uid 1500 --shell /bin/bash probos && \
    mkdir -p /workspace && chown probos:probos /workspace && chmod 0750 /workspace

WORKDIR /workspace

# Base Python stack (#1905 F3). The cohort's pins live in requirements.txt beside this file, where
# Dependabot's pip entry for this directory reads them; this file names no package version. Change a pin
# there, then rebuild and run the smoke test (README.md). Playwright's Chromium is installed in the next
# layer, so a Chromium re-pin doesn't invalidate the python deps layer.
COPY requirements.txt /opt/probos-cowork/requirements.txt
RUN pip install --no-cache-dir -r /opt/probos-cowork/requirements.txt

# Install Chromium for Playwright. --with-deps not used here because we
# already apt-installed runtime libs above (keeps the layer deterministic).
# #1905 F17: root installs it here, so it goes where the image's user (probos, uid 1500) looks for it at run time.
ENV PLAYWRIGHT_BROWSERS_PATH=/ms-playwright
RUN python -m playwright install chromium

USER probos
ENV PATH="/home/probos/.local/bin:${PATH}"

COPY cowork-entrypoint.sh /usr/local/bin/cowork-entrypoint
USER root
RUN chmod +x /usr/local/bin/cowork-entrypoint
USER probos

ENTRYPOINT ["/usr/bin/tini", "--", "/usr/local/bin/cowork-entrypoint"]
CMD ["python", "-c", "print('probos cowork-base ready')"]
