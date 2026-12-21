"""AD-1391 S5 (#1968): the selected gate's standing orders, the nightly merge freeze and the activation line.

The Captain approved the AD-1270f promotion on 2026-12-02 (#1968 comment 7354070651): impact selection becomes the
per-change Windows gate only after #1967's 20-run watch ends, with the week-one stop rules and the nightly merge
freeze as its compensating controls. S5 writes those rules into the Gate, Batch and Push section of
.github/agents/orchestrator.agent.md and leaves selection off. One status line decides: activating selection, or
stopping it, is a one-line edit of that line, and these tests accept the line only in one of its three forms.
"""

from __future__ import annotations

import ast
import importlib.util
import re
import sys
from collections.abc import Callable
from datetime import date, timedelta
from pathlib import Path
from types import ModuleType

import pytest

REPO_ROOT = Path(__file__).resolve().parents[1]
PROFILE = REPO_ROOT / ".github" / "agents" / "orchestrator.agent.md"
CLAUDE_MD = REPO_ROOT / "CLAUDE.md"
ENGINEERING = REPO_ROOT / "docs" / "development" / "engineering-principles.md"
PAGE = REPO_ROOT / "docs" / "development" / "nightly-gate.md"
NIGHTLY = REPO_ROOT / "scripts" / "nightly_gate.py"
SELECTOR = REPO_ROOT / "scripts" / "select_tests.py"

SECTION_HEADING = "\n## Gate, Batch and Push (Standing Order)\n"
STOPPING_HEADING = "\n## Stopping (Standing Order)\n"
STATUS_MARKER = "- **Selected gate status (AD-1391 S5):** "
NOT_IN_EFFECT = "not in effect."
_DATE = r"(\d{4}-\d{2}-\d{2})"
_COMMENT = r"#1968 comment (\d+)"
IN_EFFECT = re.compile(
    r"in effect from " + _DATE + r" \(#1967 closed " + _DATE + r"; A2: " + _COMMENT
    + r"; validators: " + _COMMENT + r"; corpus: " + _COMMENT + r"; nightly: " + _COMMENT + r"\)\."
)
STOPPED = re.compile(r"stopped on " + _DATE + r" \(" + _COMMENT + r"\)\.")

# The promotion's rules: each occurs exactly once in the profile, inside Gate, Batch and Push.
RULES: tuple[tuple[str, str], ...] = (
    ("approval", "#1968 comment 7354070651"),
    ("full-until-in-effect", "every broad gate is the full gate above, without `--select`"),
    (
        "select-command",
        "scripts/run_test_gate.py --select --label <issue-or-wave> --receipt logs/gates/<issue-or-wave>.receipt.json",
    ),
    ("own-push-only", "authorizes the push of the one item or batch it was gated for and nothing else"),
    ("never-full-evidence", "it is never full-suite evidence"),
    ("never-counts", "Selected runs never count toward #1967's watch or the flake record"),
    ("stay-full", "Three kinds of gate stay full, without `--select`"),
    ("merge-check", "scripts/nightly_status.py --check-merge"),
    ("frozen-merges", "Merge only the revert of the night's culprit, or a repair of its failing tests gated full"),
    ("revert-by-default", "A `culprit` is reverted by default"),
    ("bf-filed", "File a BF for the regression the culprit brought"),
    ("stop-escapes", "two or more escapes occur in week one"),
    ("stop-fallback", "the fall-back rate is above 70%"),
    ("stop-median", "the median selected gate takes longer than 10 minutes"),
    ("stop-reported", "report the stop to the Captain"),
    ("target", "the fall-back rate should be 50% or less"),
    (
        "week-one-start",
        "Week one starts with the first broad gate run with `--select` after the status line reads `in effect from ...`",
    ),
)

# The texts that said the nightly "is to pass" --serial-process-timing: (file, the phrase now, how often).
STALE = "the AD-1391 nightly is " + "to pass"
MOVED: tuple[tuple[Path, str, int], ...] = (
    (ENGINEERING, "the AD-1391 nightly passes it", 1),
    (REPO_ROOT / "pyproject.toml", "the AD-1391 nightly passes the flag", 1),
    (REPO_ROOT / "scripts" / "run_test_gate.py", "the AD-1391 nightly passes it", 2),
    (REPO_ROOT / "tests" / "test_bf1030_process_timing_marker.py", "the AD-1391 nightly passes it", 1),
)

# Bold names other documents use to point into the profile, and the profile text each must name once.
TITLES: dict[str, str] = {
    "**Selected gate status**": STATUS_MARKER,
    "**Selected gate**": "- **Selected gate (AD-1391 S3b and S5, #1968).**",
    "**Nightly merge freeze**": "- **Nightly merge freeze (",
    "**Gate, Batch and Push**": SECTION_HEADING,
}
POINTERS: tuple[tuple[Path, tuple[str, ...]], ...] = (
    (CLAUDE_MD, ("**Selected gate status**", "**Selected gate**", "**Nightly merge freeze**")),
    (ENGINEERING, ("**Gate, Batch and Push**", "**Nightly merge freeze**")),
    (PAGE, ("**Nightly merge freeze**", "**Gate, Batch and Push**")),
)


def _live() -> str:
    """The profile as text with LF line endings, whatever the checkout's EOL."""
    return PROFILE.read_text(encoding="utf-8")


def _section(text: str) -> str:
    """Gate, Batch and Push's text, or "" unless its heading occurs exactly once."""
    if text.count(SECTION_HEADING) != 1:
        return ""
    start = text.index(SECTION_HEADING) + len(SECTION_HEADING)
    end = text.find("\n## ", start)
    return text[start:] if end == -1 else text[start:end]


def _status_line(text: str) -> str | None:
    """The status line, or None unless its marker occurs exactly once and starts a line."""
    if text.count(STATUS_MARKER) != 1:
        return None
    lines = [line for line in text.split("\n") if line.startswith(STATUS_MARKER)]
    return lines[0] if lines else None


def _iso_dates(*values: str) -> list[date] | None:
    try:
        return [date.fromisoformat(value) for value in values]
    except ValueError:
        return None


def _form_holds(rest: str) -> bool:
    """Whether the text after the marker is one of the three forms; selection never starts before #1967 closed."""
    if rest == NOT_IN_EFFECT:
        return True
    stopped = STOPPED.fullmatch(rest)
    if stopped is not None:
        return _iso_dates(stopped.group(1)) is not None
    active = IN_EFFECT.fullmatch(rest)
    if active is None:
        return False
    dates = _iso_dates(active.group(1), active.group(2))
    return dates is not None and dates[0] >= dates[1]


def _status_problems(text: str) -> list[str]:
    """The labels of the status-line rules ``text`` breaks, in a fixed order."""
    line = _status_line(text)
    if line is None:
        return ["status-count"]
    problems: list[str] = []
    if line not in _section(text).split("\n"):
        problems.append("status-section")
    if not _form_holds(line[len(STATUS_MARKER):]):
        problems.append("status-form")
    return problems


def _with_form(form: str) -> Callable[[str, str], str]:
    return lambda text, line: text.replace(line, STATUS_MARKER + form, 1)


def _moved_out(text: str, line: str) -> str:
    return text.replace(line + "\n", "", 1).replace(STOPPING_HEADING, STOPPING_HEADING + "\n" + line + "\n", 1)


def _copied_mid_line(text: str, line: str) -> str:
    return text.replace(SECTION_HEADING, SECTION_HEADING + "\nSee " + STATUS_MARKER + "this line.\n", 1)


_ACTIVE = (
    "in effect from 2026-12-10 (#1967 closed 2026-12-09; A2: #1968 comment 7400000001; "
    "validators: #1968 comment 7400000002; corpus: #1968 comment 7400000003; nightly: #1968 comment 7400000004)."
)
ACCEPTED: tuple[tuple[str, str], ...] = (
    ("not-in-effect", NOT_IN_EFFECT),
    ("in-effect", _ACTIVE),
    ("stopped", "stopped on 2026-12-17 (#1968 comment 7400000005)."),
)

# Each planted case is the live profile after one edit of its status line (or of the section around it), and
# exactly one rule refuses it. The edits are computed from the live line, so activating or stopping selection
# (a one-line edit) keeps every case valid.
PLANTED: tuple[tuple[str, Callable[[str, str], str], str], ...] = (
    ("dropped", lambda text, line: text.replace(line + "\n", "", 1), "status-count"),
    ("doubled", lambda text, line: text.replace(line, line + "\n" + line, 1), "status-count"),
    ("copied-mid-line", _copied_mid_line, "status-count"),
    ("moved-out", _moved_out, "status-section"),
    ("reworded", _with_form("off for now."), "status-form"),
    ("in-effect-without-the-corpus", _with_form(_ACTIVE.replace("corpus: #1968 comment 7400000003; ", "")), "status-form"),
    ("in-effect-before-the-watch-ended", _with_form(_ACTIVE.replace("from 2026-12-10", "from 2026-12-08")), "status-form"),
    ("in-effect-impossible-date", _with_form(_ACTIVE.replace("from 2026-12-10", "from 2026-02-30")), "status-form"),
    ("stopped-without-its-record", _with_form("stopped on 2026-12-17."), "status-form"),
    ("stopped-impossible-date", _with_form("stopped on 2026-02-30 (#1968 comment 7400000005)."), "status-form"),
)


def _load(name: str, path: Path) -> ModuleType:
    if name in sys.modules:
        return sys.modules[name]
    spec = importlib.util.spec_from_file_location(name, path)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


def _string_constants_of(path: Path, function_name: str) -> set[str]:
    tree = ast.parse(path.read_text(encoding="utf-8"))
    function = next(
        node for node in tree.body if isinstance(node, ast.FunctionDef) and node.name == function_name
    )
    return {node.value for node in ast.walk(function) if isinstance(node, ast.Constant) and isinstance(node.value, str)}


def test_the_live_status_line_has_an_accepted_form() -> None:
    """S5 merges the line as "not in effect."; activation and a stop each rewrite it in one of two other forms."""
    assert _status_problems(_live()) == []


@pytest.mark.parametrize(("label", "form"), ACCEPTED, ids=[label for label, _ in ACCEPTED])
def test_the_status_checker_accepts_each_form(label: str, form: str) -> None:
    text = _live()
    line = _status_line(text)
    assert line is not None, "premise: the live profile has one status line"
    assert _status_problems(text.replace(line, STATUS_MARKER + form, 1)) == [], label


@pytest.mark.parametrize(
    ("label", "edit", "refused_by"), PLANTED, ids=[label for label, _, _ in PLANTED],
)
def test_the_status_checker_refuses_each_planted_case_by_one_rule(
    label: str, edit: Callable[[str, str], str], refused_by: str,
) -> None:
    text = _live()
    line = _status_line(text)
    assert line is not None and _status_problems(text) == [], "premise: the live status line is accepted"
    assert text.count(STOPPING_HEADING) == 1, "premise: one Stopping section"
    planted = edit(text, line)
    assert planted != text, f"premise of {label}: the edit changed the profile"
    assert _status_problems(planted) == [refused_by], f"{label} must be refused by {refused_by} alone"


def test_the_promotion_rules_hold_once_in_gate_batch_and_push() -> None:
    """The approval's compensating controls and the selected receipt's limits cannot be dropped silently."""
    text = _live()
    section = _section(text)
    assert section, "premise: one Gate, Batch and Push section"
    broken = [label for label, rule in RULES if text.count(rule) != 1 or section.count(rule) != 1]
    assert broken == []


def test_the_moved_texts_say_the_nightly_passes_the_serial_flag() -> None:
    assert "--serial-process-timing" in _string_constants_of(NIGHTLY, "wrapper_command"), (
        "premise: the nightly's one gate command passes the flag"
    )
    wrong: list[str] = []
    for path, phrase, count in MOVED:
        text = path.read_text(encoding="utf-8")
        if text.count(phrase) != count or STALE in text:
            wrong.append(path.relative_to(REPO_ROOT).as_posix())
    assert wrong == []


def test_the_page_points_to_the_freeze_and_states_the_bisects_time_rules() -> None:
    text = PAGE.read_text(encoding="utf-8")
    assert "**Nightly merge freeze** in `.github/agents/orchestrator.agent.md`" in text
    assert "AD-1391 S5 makes this a standing order" not in text
    lines = [line for line in text.split("\n") if line.startswith("5. **Time.**")]
    assert len(lines) == 1
    ng = _load("ad1391_s5_nightly_gate", NIGHTLY)
    assert ng.BISECT_BUDGET == timedelta(hours=2) and "2 hours after it began" in lines[0]
    assert ng.NIGHT_LIMIT == timedelta(hours=5, minutes=30) and "5 h 30 min after the night began" in lines[0]
    assert ng.BISECT_RUN_TIMEOUT == 20 * 60 and "stopped after 20 minutes, or at the deadline" in lines[0]
    assert ng.BISECT_MIN_RUN_SECONDS == 60 and "less than a minute left" in lines[0]


def test_the_selector_docstring_records_the_approval() -> None:
    doc = ast.get_docstring(ast.parse(SELECTOR.read_text(encoding="utf-8"))) or ""
    assert "#1968 comment 7354070651" in doc
    assert "``Selected gate status``" in doc
    assert "Condition 2 is kept as an acceptance test" in doc


def test_the_pointers_name_entries_the_profile_holds() -> None:
    profile = _live()
    missing: list[str] = []
    for path, names in POINTERS:
        text = path.read_text(encoding="utf-8")
        for name in names:
            if name not in text or profile.count(TITLES[name]) != 1:
                missing.append(f"{path.relative_to(REPO_ROOT).as_posix()}: {name}")
    assert missing == []


# AD-1391 S7 (#1968): the Captain's base-move ruling of 2026-12-04, as the profile's bullet records it.
BASE_MOVE_MARKER = "- **Base move after a gate ("
BASE_MOVE_RULING: tuple[tuple[str, str], ...] = (
    ("authority", "#1968 comment 7420778370, 2026-12-04"),
    (
        "a",
        "**(a)** It touches no path under `src/`, `tests/`, `scripts/`, `config/` or `.github/`, and none of "
        "`pyproject.toml`, `uv.lock`, a conftest file, `ui/package*.json` or the ui build configs.",
    ),
    (
        "b",
        "**(b)** It overlaps the branch only in `PROGRESS.md`, `DECISIONS.md` and the ledger pair. Those are merged "
        "with the lossless-merge script, and the pair is regenerated with `--check` passing.",
    ),
    ("c", "**(c)** It is covered by the moving lane's own canonical receipt."),
    ("d", "**(d)** It passes a focused check on the merge commit: the ledger, layout and docs tests, plus the batch's tests."),
    ("e", "**(e)** CI's full suite is green on the merge ref before merge."),
    ("any-fails", "If any one condition fails, the move is merged, regenerated and gated again."),
    (
        "rest-unchanged",
        "Everything else in the ruling of comment 7388360795 is unchanged, including the cases that always re-gate "
        "and the second-move rule, and both lanes apply it.",
    ),
)


def test_the_base_move_bullet_records_the_captains_ruling() -> None:
    """The ruling said it is recorded in this bullet; dropping a condition or the authority fails here."""
    bullets = [line for line in _section(_live()).split("\n") if line.startswith(BASE_MOVE_MARKER)]
    assert len(bullets) == 1, "premise: one Base move after a gate bullet, inside Gate, Batch and Push"
    bullet = bullets[0]
    heading = bullet.split(")**:", 1)[0]
    assert "the Captain's ruling of 2026-12-04" in heading
    assert [label for label, rule in BASE_MOVE_RULING if bullet.count(rule) != 1] == []
    assert "proposed and not in effect" not in bullet
