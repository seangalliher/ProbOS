#!/usr/bin/env python3
"""#1905 C2a (BF-1008 F10): fail a CI step when a pytest JUnit report shows a skipped test, or no test.

pytest exits 0 when a test is skipped, so the discord-adapter job would stay green if the discord extra went
missing and ``pytest.importorskip("discord")`` skipped its test (``tests/test_ad472_channel_adapters.py``). This
reads the report pytest wrote with ``--junitxml`` and sums the counters of every ``testsuite`` element.

    python scripts/junit_require_all_ran.py REPORT.xml

Exit 0: the ``tests`` counters sum to at least one, and every ``skipped`` counter is 0.
Exit 1: a ``skipped`` counter is not 0, or the ``tests`` counters sum to 0.
Exit 2: usage; or the report is missing or unreadable (an XML encoding Python does not know included); or its
root is not ``testsuite`` or ``testsuites``; or it holds no ``testsuite``; or a ``testsuite`` lacks one of the
``tests``, ``skipped``, ``failures`` and ``errors`` attributes, or holds one that is not a run of ASCII digits
(a sign, a space, an underscore or an empty value is refused) or that has more digits than ``int()`` converts.

It reads the ``testsuite`` counters only. pytest writes them from the same totals as its ``testcase`` elements,
so a ``<skipped>`` child under a suite whose ``skipped`` counter is 0 is not seen. Nested suites are each summed.
"""

from __future__ import annotations

import sys
import xml.etree.ElementTree as ET
from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class JunitTotals:
    tests: int
    skipped: int
    failures: int
    errors: int


def _count(path: Path, index: int, suite: ET.Element, key: str) -> int:
    """One counter of the ``index``-th testsuite (from 1); ``ValueError`` unless it is a run of ASCII digits."""
    raw = suite.get(key)
    if raw is None or not (raw.isascii() and raw.isdigit()):
        raise ValueError(f"{path}: testsuite {index} has {key}={raw!a}, not a run of ASCII digits")
    return int(raw)


def read_totals(path: Path) -> JunitTotals:
    """The summed counts of every ``testsuite`` element; ``ValueError`` when the file is not a JUnit report."""
    try:
        root = ET.parse(path).getroot()
    except (OSError, ET.ParseError, LookupError) as exc:  # LookupError: an encoding Python does not know
        raise ValueError(f"{path}: unreadable JUnit report ({type(exc).__name__}: {exc})") from exc
    if root.tag not in {"testsuite", "testsuites"}:
        raise ValueError(f"{path}: the root element is {root.tag!r}, not testsuite or testsuites")
    suites = list(root.iter("testsuite"))
    if not suites:
        raise ValueError(f"{path}: no testsuite element")

    def total(key: str) -> int:
        return sum(_count(path, index, suite, key) for index, suite in enumerate(suites, start=1))

    return JunitTotals(total("tests"), total("skipped"), total("failures"), total("errors"))


def main(argv: Sequence[str] | None = None) -> int:
    args = list(sys.argv[1:] if argv is None else argv)
    if len(args) != 1:
        print("usage: junit_require_all_ran.py REPORT.xml", file=sys.stderr)
        return 2
    try:
        totals = read_totals(Path(args[0]))
    except ValueError as exc:
        print(f"junit: {exc}", file=sys.stderr)
        return 2
    print(
        f"junit: {totals.tests} tests, {totals.skipped} skipped, "
        f"{totals.failures} failures, {totals.errors} errors"
    )
    if totals.tests == 0:
        print("junit: the report holds no test", file=sys.stderr)
        return 1
    if totals.skipped:
        print("junit: a test was skipped; this job requires every test to run", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
