"""#1905 F16 (BF-1008): the cowork image's smoke test. It runs inside the built image, never on the host.

.github/workflows/cowork-image.yml and the slow test in tests/test_ad815d_cowork_base.py mount this directory
read-only at /smoke and run ``python /smoke/cowork_smoke.py`` with no network, through the image's own entrypoint,
as DockerContainerSandbox runs a TaskSession's command. Each check uses the cohort the way a crew script would,
across the packages that share Pillow and lxml, and launches Playwright's Chromium as a TaskSession's browser does.
Nothing here reaches the network. Nothing writes a file except Chromium, whose temporary browser profile lives in
the container, which both callers remove (--rm).

Every output line starts with "cowork-smoke: ":
    PASS <check> | FAIL <check>: <error> | WARN <check>: <warning> | PROBE <name>: ok | PROBE <name>: failed: <error>
and the last line is "cowork-smoke: <passed>/<total> checks passed". The exit status is 0 only when every check
passed. A warning is reported, not a failure. A probe is reported and never counted: it records something the
image is not yet required to do. tests/test_bf1008_c4_cowork_image.py pins the check names and their count.

Only the standard library is imported at module level, so the host's tests can import this file.
"""

from __future__ import annotations

import base64
import importlib
import io
import json
import logging
import re
import subprocess
import sys
import warnings
import zipfile
from collections.abc import Callable, Sequence
from importlib import metadata
from pathlib import Path
from typing import TextIO

PREFIX = "cowork-smoke: "
# Where the Dockerfile copies the cohort (its COPY line): the image's own copy, so the check reads what was built.
REQUIREMENTS = Path("/opt/probos-cowork/requirements.txt")
# Where the Dockerfile's ENV PLAYWRIGHT_BROWSERS_PATH puts Playwright's browsers (#1905 F17): root installs them at
# build time and the image's user runs them.
BROWSERS_PATH = Path("/ms-playwright")
# One module per pin in requirements.txt, in its order.
IMPORTS = (
    "docx", "openpyxl", "pptx", "xlsxwriter", "weasyprint", "reportlab", "PIL", "pandas",
    "markdown", "bs4", "lxml", "yaml", "jinja2", "httpx", "requests", "playwright", "pytest", "pytest_asyncio",
)

_NAME = re.compile(r"[A-Za-z0-9][A-Za-z0-9._-]*")
_VERSION = re.compile(r"[0-9][0-9A-Za-z.+-]*")

Check = Callable[[], None]


def read_pins(text: str) -> dict[str, str]:
    """Name -> version for each ``name==version`` line, names as written; comments and blank lines are skipped.

    Any other line raises ValueError, so a pin this reader cannot read fails the check instead of being skipped.
    """
    pins: dict[str, str] = {}
    seen: set[str] = set()
    for raw in text.splitlines():
        line = raw.split("#", 1)[0].strip()
        if not line:
            continue
        name, separator, version = (part.strip() for part in line.partition("=="))
        if not separator or not _NAME.fullmatch(name) or not _VERSION.fullmatch(version):
            raise ValueError(f"not an exact name==version pin: {raw.strip()!r}")
        canonical = re.sub(r"[-_.]+", "-", name).lower()
        if canonical in seen:
            raise ValueError(f"pinned twice: {name}")
        seen.add(canonical)
        pins[name] = version
    return pins


def _one_line(text: str) -> str:
    return " | ".join(part.strip() for part in text.splitlines() if part.strip()) or "(no message)"


def _png(size: tuple[int, int] = (16, 12)) -> bytes:
    from PIL import Image

    buffer = io.BytesIO()
    Image.new("RGB", size, (200, 30, 60)).save(buffer, format="PNG")
    return buffer.getvalue()


def _installed(name: str) -> str | None:
    try:
        return metadata.version(name)
    except metadata.PackageNotFoundError:
        return None


class _Records(logging.Handler):
    """Keeps every record at WARNING or above."""

    def __init__(self) -> None:
        super().__init__(logging.WARNING)
        self.records: list[logging.LogRecord] = []

    def emit(self, record: logging.LogRecord) -> None:
        self.records.append(record)


# -- the checks -------------------------------------------------------------------------------------------------


def check_pip_check() -> None:
    result = subprocess.run(
        [sys.executable, "-m", "pip", "check"], capture_output=True, text=True, timeout=120, check=False
    )
    if result.returncode != 0:
        raise AssertionError(f"pip check exited {result.returncode}: {result.stdout}{result.stderr}")


def check_pins_installed() -> None:
    pins = read_pins(REQUIREMENTS.read_text(encoding="utf-8"))
    if not pins:
        raise AssertionError(f"{REQUIREMENTS} pins nothing")
    wrong = {name: (version, _installed(name)) for name, version in pins.items() if _installed(name) != version}
    if wrong:
        raise AssertionError(f"pinned != installed: {wrong}")


def check_imports() -> None:
    for module in IMPORTS:
        importlib.import_module(module)


def check_pillow_roundtrip() -> None:
    from PIL import Image

    for fmt, mode in (("PNG", "RGBA"), ("JPEG", "RGB")):
        buffer = io.BytesIO()
        Image.new(mode, (17, 9), "teal").save(buffer, format=fmt)
        buffer.seek(0)
        with Image.open(buffer) as image:
            image.load()
            found = (image.format, image.size, image.mode)
        if found != (fmt, (17, 9), mode):
            raise AssertionError(f"{fmt}: {found}")


def check_docx_picture() -> None:
    import docx
    from docx.shared import Inches

    document = docx.Document()
    document.add_paragraph("cowork smoke")
    document.add_picture(io.BytesIO(_png()), width=Inches(1))
    buffer = io.BytesIO()
    document.save(buffer)
    buffer.seek(0)
    reopened = docx.Document(buffer)
    texts = [paragraph.text for paragraph in reopened.paragraphs]
    if "cowork smoke" not in texts or len(reopened.inline_shapes) != 1:
        raise AssertionError(f"texts={texts} inline_shapes={len(reopened.inline_shapes)}")


def check_pptx_picture() -> None:
    from pptx import Presentation
    from pptx.enum.shapes import MSO_SHAPE_TYPE
    from pptx.util import Inches

    presentation = Presentation()
    slide = presentation.slides.add_slide(presentation.slide_layouts[6])
    slide.shapes.add_picture(io.BytesIO(_png()), Inches(1), Inches(1))
    buffer = io.BytesIO()
    presentation.save(buffer)
    buffer.seek(0)
    shapes = list(Presentation(buffer).slides[0].shapes)
    pictures = [shape for shape in shapes if shape.shape_type == MSO_SHAPE_TYPE.PICTURE]
    if len(pictures) != 1:
        raise AssertionError(f"{len(pictures)} pictures among {len(shapes)} shapes")


def check_openpyxl_image() -> None:
    import openpyxl
    from openpyxl.drawing.image import Image as SheetImage

    workbook = openpyxl.Workbook()
    sheet = workbook.active
    sheet["A1"] = "cowork smoke"
    sheet.add_image(SheetImage(io.BytesIO(_png())), "B2")
    first = io.BytesIO()
    workbook.save(first)
    first.seek(0)
    reopened = openpyxl.load_workbook(first)
    if reopened.active["A1"].value != "cowork smoke":
        raise AssertionError(f"A1={reopened.active['A1'].value!r}")
    # Saved again after loading: the image survives only if the reader loaded it (through Pillow).
    second = io.BytesIO()
    reopened.save(second)
    with zipfile.ZipFile(second) as archive:
        media = [name for name in archive.namelist() if name.startswith("xl/media/")]
    if len(media) != 1:
        raise AssertionError(f"media after a reload: {media}")


def check_pandas_excel() -> None:
    import pandas as pd

    frame = pd.DataFrame({"name": ["a", "b"], "value": [1, 2]})
    for engine in ("openpyxl", "xlsxwriter"):
        buffer = io.BytesIO()
        frame.to_excel(buffer, index=False, engine=engine)
        buffer.seek(0)
        back = pd.read_excel(buffer, engine="openpyxl")
        if not back.equals(frame):
            raise AssertionError(f"{engine}: {back.to_dict()}")


def check_weasyprint_pdf() -> None:
    from weasyprint import HTML

    png = base64.b64encode(_png((8, 8))).decode("ascii")
    html = (
        "<html><head><style>body{font-family:sans-serif} td{border:1px solid #000;padding:2px}</style></head>"
        f'<body><h1>cowork smoke</h1><img src="data:image/png;base64,{png}" width="8" height="8">'
        "<table><tr><td>a</td><td>1</td></tr><tr><td>b</td><td>2</td></tr></table></body></html>"
    )
    records = _Records()
    logger = logging.getLogger("weasyprint")
    logger.addHandler(records)
    try:
        document = HTML(string=html).render()
        pdf = document.write_pdf()
    finally:
        logger.removeHandler(records)
    if len(document.pages) != 1 or not pdf.startswith(b"%PDF-"):
        raise AssertionError(f"pages={len(document.pages)} head={pdf[:8]!r}")
    if records.records:
        raise AssertionError("weasyprint logged: " + "; ".join(record.getMessage() for record in records.records))


def check_reportlab_image() -> None:
    from reportlab.lib.utils import ImageReader
    from reportlab.pdfgen import canvas

    buffer = io.BytesIO()
    pdf = canvas.Canvas(buffer)
    pdf.drawString(72, 720, "cowork smoke")
    pdf.drawImage(ImageReader(io.BytesIO(_png())), 72, 600, width=32, height=24)
    pdf.showPage()
    pdf.save()
    if not buffer.getvalue().startswith(b"%PDF-"):
        raise AssertionError(f"head={buffer.getvalue()[:8]!r}")


def check_lxml_xpath() -> None:
    from lxml import etree

    root = etree.fromstring(b"<r><i n='1'>a</i><i n='2'>b</i></r>")
    found = root.xpath("//i[@n='2']/text()")
    if found != ["b"]:
        raise AssertionError(f"xpath={found}")


def check_bs4_lxml() -> None:
    from bs4 import BeautifulSoup

    soup = BeautifulSoup("<html><body><p class='x'>cowork</p><p>smoke</p></body></html>", "lxml")
    texts = [paragraph.get_text() for paragraph in soup.select("p")]
    marked = soup.select_one("p.x")
    if texts != ["cowork", "smoke"] or marked is None or marked.get_text() != "cowork":
        raise AssertionError(f"texts={texts} marked={marked}")


def check_jinja2_render() -> None:
    from jinja2 import Environment

    out = Environment(autoescape=True).from_string("{% for n in names %}<b>{{ n }}</b>{% endfor %}").render(
        names=["a", "<x>"]
    )
    if out != "<b>a</b><b>&lt;x&gt;</b>":
        raise AssertionError(f"render={out!r}")


def check_markdown_convert() -> None:
    import markdown

    html = markdown.markdown("# Title\n\n| a | b |\n|---|---|\n| 1 | 2 |\n", extensions=["tables"])
    if "<h1>Title</h1>" not in html or "<table>" not in html:
        raise AssertionError(f"html={html!r}")


def check_yaml_roundtrip() -> None:
    import yaml

    data = {"a": [1, 2], "b": {"c": "d"}}
    back = yaml.safe_load(yaml.safe_dump(data))
    if back != data:
        raise AssertionError(f"back={back}")


def check_requests_prepare() -> None:
    import requests

    prepared = requests.Request(
        "POST", "https://example.invalid/api", params={"q": "a b"}, json={"k": 1}
    ).prepare()
    if prepared.url != "https://example.invalid/api?q=a+b" or prepared.headers.get("Content-Type") != "application/json":
        raise AssertionError(f"url={prepared.url} headers={dict(prepared.headers)}")
    if json.loads(prepared.body) != {"k": 1}:
        raise AssertionError(f"body={prepared.body!r}")


def check_httpx_request() -> None:
    import httpx

    request = httpx.Request("GET", "https://example.invalid/path", params={"q": "a b"})
    if request.url.host != "example.invalid" or request.url.params.get("q") != "a b":
        raise AssertionError(f"url={request.url}")


def check_chromium_launch() -> None:
    from playwright.sync_api import sync_playwright

    # Launched as src/probos/task_sessions/browser.py launches it: headless, a new context, a new page, and no other
    # launch option. The timeouts bound only Playwright's own waits: 30 s to start, 10 s per page step.
    with sync_playwright() as playwright:
        executable = Path(playwright.chromium.executable_path)
        browser = playwright.chromium.launch(headless=True, timeout=30_000)
        try:
            page = browser.new_context().new_page()
            page.set_default_timeout(10_000)
            page.set_content("<p id='x'>cowork smoke</p>")
            text = page.inner_text("#x")
        finally:
            browser.close()
    if text != "cowork smoke":
        raise AssertionError(f"text={text!r}")
    if not executable.is_relative_to(BROWSERS_PATH):
        raise AssertionError(f"chromium ran from {executable}, not under {BROWSERS_PATH}")


CHECKS: tuple[tuple[str, Check], ...] = (
    ("pip_check", check_pip_check),
    ("pins_installed", check_pins_installed),
    ("imports", check_imports),
    ("pillow_roundtrip", check_pillow_roundtrip),
    ("docx_picture", check_docx_picture),
    ("pptx_picture", check_pptx_picture),
    ("openpyxl_image", check_openpyxl_image),
    ("pandas_excel", check_pandas_excel),
    ("weasyprint_pdf", check_weasyprint_pdf),
    ("reportlab_image", check_reportlab_image),
    ("lxml_xpath", check_lxml_xpath),
    ("bs4_lxml", check_bs4_lxml),
    ("jinja2_render", check_jinja2_render),
    ("markdown_convert", check_markdown_convert),
    ("yaml_roundtrip", check_yaml_roundtrip),
    ("requests_prepare", check_requests_prepare),
    ("httpx_request", check_httpx_request),
    ("chromium_launch", check_chromium_launch),
)
# None registered: the Chromium launch was the one probe until #1905 F17 made it check 18. The runner keeps the
# machinery for the next thing the image is not yet required to do.
PROBES: tuple[tuple[str, Check], ...] = ()


def run(checks: Sequence[tuple[str, Check]], probes: Sequence[tuple[str, Check]], out: TextIO) -> int:
    """Run every check, then every probe; print one line each and the total last. 0 only when every check passed."""
    if not checks:
        raise ValueError("no checks to run")
    passed = 0
    for name, check in checks:
        with warnings.catch_warnings(record=True) as caught:
            warnings.simplefilter("always")
            try:
                check()
            except Exception as exc:  # a failed check is reported and the next one runs
                print(f"{PREFIX}FAIL {name}: {type(exc).__name__}: {_one_line(str(exc))}", file=out)
            else:
                passed += 1
                print(f"{PREFIX}PASS {name}", file=out)
        for warning in caught:
            print(f"{PREFIX}WARN {name}: {warning.category.__name__}: {_one_line(str(warning.message))}", file=out)
    for name, probe in probes:
        try:
            probe()
        except Exception as exc:  # a probe is reported, never counted
            print(f"{PREFIX}PROBE {name}: failed: {type(exc).__name__}: {_one_line(str(exc))}", file=out)
        else:
            print(f"{PREFIX}PROBE {name}: ok", file=out)
    print(f"{PREFIX}{passed}/{len(checks)} checks passed", file=out)
    out.flush()
    return 0 if passed == len(checks) else 1


def main() -> int:
    return run(CHECKS, PROBES, sys.stdout)


if __name__ == "__main__":
    raise SystemExit(main())
