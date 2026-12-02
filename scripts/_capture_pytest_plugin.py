"""AD-1391 S2b (#1968): the map capture's pytest plugin.

The capture copies this file into its scratch directory as
``_probos_capture_plugin.py`` and loads it with ``-p``. It tells the audit hook
(``scripts/_capture_audit.py``) which test is running, through the environment
so that a test's Python children inherit it, and lists each process's
collected and deselected node ids for the capture.

``PROBOS_CAPTURE_CONTEXT`` is ``<node id>|setup``, ``|run`` or ``|teardown``
while a test runs and ``""`` between tests. While a fixture wider than a
function sets up it is ``""`` too: what such a fixture opens serves every test
that uses it, so it is doubt, never one test's (S2a-C2).
"""

from __future__ import annotations

import os
from collections.abc import Generator, Iterable
from typing import Any

import pytest

#: The audit hook's names (``_capture_audit``); a test pins them equal.
CONTEXT_VARIABLE = "PROBOS_CAPTURE_CONTEXT"
RECORDS_VARIABLE = "PROBOS_CAPTURE_RECORDS"
TOKEN_VARIABLE = "PROBOS_CAPTURE_TOKEN"


def _set(value: str) -> None:
    os.environ[CONTEXT_VARIABLE] = value


@pytest.hookimpl(tryfirst=True)
def pytest_runtest_setup(item: pytest.Item) -> None:
    _set(f"{item.nodeid}|setup")


@pytest.hookimpl(tryfirst=True)
def pytest_runtest_call(item: pytest.Item) -> None:
    _set(f"{item.nodeid}|run")


@pytest.hookimpl(tryfirst=True)
def pytest_runtest_teardown(item: pytest.Item, nextitem: pytest.Item | None) -> None:
    _set(f"{item.nodeid}|teardown")


@pytest.hookimpl(trylast=True)
def pytest_runtest_logfinish(nodeid: str, location: tuple[str, int | None, str]) -> None:
    _set("")


@pytest.hookimpl(wrapper=True)
def pytest_fixture_setup(fixturedef: Any, request: Any) -> Generator[None, Any, Any]:
    if fixturedef.scope == "function":
        return (yield)
    saved = os.environ.get(CONTEXT_VARIABLE, "")
    _set("")
    try:
        return (yield)
    finally:
        _set(saved)


def _append(prefix: str, node_ids: Iterable[str]) -> None:
    records = os.environ.get(RECORDS_VARIABLE, "")
    token = os.environ.get(TOKEN_VARIABLE, "")
    lines = [f"{prefix}{node_id}\n" for node_id in node_ids]
    if not records or not token or not lines:
        return
    with open(os.path.join(records, f"collected-{token}.txt"), "a", encoding="utf-8") as handle:
        handle.writelines(lines)


def pytest_deselected(items: list[pytest.Item]) -> None:
    _append("-", (item.nodeid for item in items))


@pytest.hookimpl(trylast=True)
def pytest_collection_finish(session: pytest.Session) -> None:
    _append("+", (item.nodeid for item in session.items))
