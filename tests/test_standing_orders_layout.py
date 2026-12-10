"""Layout guard for the standing-orders split (the ProbOS Orchestrator profile).

``.github/copilot-instructions.md`` (C, the constitution) used to carry the
orchestration procedure, the full Engineering Principles, the architect standards
and the architecture reference in one large file that Copilot injects into every
call. It was split into:

- C, now short: the shared rules, an index of the rest and "Where Each Rule Lives".
- O, ``.github/agents/orchestrator.agent.md``: the orchestration procedure.
- EP, AS and AR, under ``docs/development/``: ``engineering-principles.md``,
  ``architect-standards.md`` and ``architecture-reference.md``, read by section.

These tests pin that layout over the governed set: C, O, EP, AS, AR and
``CLAUDE.md``. They check one owner per rule, no sentence in two files, a
constitution that stays small, a profile Copilot can load, pointers that resolve
and the retired Supervised Worker profiles gone.

Each test asserts its own premise first (the file exists, the scan saw enough
files, the detector finds a planted duplicate), so a vacuous pass reads as a
failure. Fix a failing layout test by moving text to its owner or by replacing a
copy with a pointer, never by loosening the test.
"""

from __future__ import annotations

import json
import re
import shutil
from pathlib import Path

import pytest
import yaml

from probos.repository_instructions import (
    discover_repository_instructions,
    render_repository_instructions,
)
from probos.security.file_access import INSTRUCTION_FILE_BYTES

_THIS_FILE = Path(__file__).resolve()
_REPO_ROOT = _THIS_FILE.parents[1]
_AGENTS_DIR = _REPO_ROOT / ".github" / "agents"

CONSTITUTION = _REPO_ROOT / ".github" / "copilot-instructions.md"
ORCHESTRATOR = _AGENTS_DIR / "orchestrator.agent.md"
ENGINEERING = _REPO_ROOT / "docs" / "development" / "engineering-principles.md"
STANDARDS = _REPO_ROOT / "docs" / "development" / "architect-standards.md"
ARCHITECTURE = _REPO_ROOT / "docs" / "development" / "architecture-reference.md"
CLAUDE_MD = _REPO_ROOT / "CLAUDE.md"
GOVERNED = (CONSTITUTION, ORCHESTRATOR, ENGINEERING, STANDARDS, ARCHITECTURE, CLAUDE_MD)

# The Captain's routing line and the compaction safeguard that follows it, verbatim.
R0A = (
    "Orchestrating the queue? You must be the ProbOS Orchestrator agent; "
    "if you are not, read .github/agents/orchestrator.agent.md before doing anything else."
)
R0B = (
    "If that profile's sections are no longer in your context "
    "(for example after a context compaction), read it again before your next step."
)

CONSTITUTION_CAP_BYTES = 18_000

# Heading text (without the leading #s) -> the one file that owns that section.
OWNERS: dict[str, Path] = {
    "Evidence Standard (Standing Order, both modes)": CONSTITUTION,
    "Adversarial Review Before Every Commit (Standing Order, both modes)": CONSTITUTION,
    "AD and BF Numbering — Hard Rule": CONSTITUTION,
    "Repository Boundary — OSS vs Commercial": CONSTITUTION,
    "Building: Engineering Principles (Standing Order)": CONSTITUTION,
    "Delegation and Waiting (Standing Order)": ORCHESTRATOR,
    "Backlog Burn-Down Mode (Standing Order)": ORCHESTRATOR,
    "Delegated AD Execution Mode (Standing Order)": ORCHESTRATOR,
    "Gate, Batch and Push (Standing Order)": ORCHESTRATOR,
    "Review Rounds and Progress (Standing Order)": ORCHESTRATOR,
    "Claims (Standing Order)": ORCHESTRATOR,
    "Session Log Trim (Standing Order)": ORCHESTRATOR,
    "SOLID Principles": ENGINEERING,
    "Testing Standards": ENGINEERING,
    "Architect: Review Checklist": STANDARDS,
    "Common Review Flags": STANDARDS,
    "Architect: Claude Code Prompt Drafting": STANDARDS,
    "Architect: Strategy": STANDARDS,
    "Design Principles": ARCHITECTURE,
    "HXI Design Principles": ARCHITECTURE,
}

# A sentence is compared once it has at least this many characters after normalisation.
_MIN_SENTENCE_CHARS = 60

# Front-matter keys the Copilot CLI accepts in an agent profile.
_PROFILE_KEYS = frozenset({
    "name", "description", "model", "tools", "user-invocable", "disable-model-invocation",
    "argument-hint", "target", "agents", "handoffs", "mcp-servers", "hooks",
})

# A profile's `model` is a plain model id (lowercase letters, digits, dots and hyphens), never a
# display name such as "GPT-6.1 Sol (copilot)" and never a list: it is the id a delegation passes.
PLAIN_MODEL_ID = re.compile(r"^[a-z][a-z0-9]*(?:[.-][a-z0-9]+)*$")

# Procedure text the orchestrator profile owns, and the constitution must not repeat.
PROCEDURE = (
    "scripts/claude_architect.py --task-file",
    "Start-Sleep -Seconds 270",
    "scripts/run_test_gate.py --label <issue-or-wave> --receipt",
    "**Still requires the Captain.**",
    "Discovery budget",
    "Freeze the batch, then run ONE full repository gate",
    "**Route decisions through the Architect, not the Captain (Captain, 2026-10-14).**",
    "**decided by the Architect**",
    "Before parking, ask whether the blocking requirement itself can be narrowed or reframed",
    "**Convergence (codified 2026-10-15).**",
    "**Round-three brake (Captain, 2026-10-15).**",
    "Do not start a fourth round on your own, whatever leads to it",
    "the exact command that shows the delta (`git diff <base> <head>` for a committed candidate",
    "`git diff --cached <base>` in the worktree for a staged one",
    "or staged in full (`git add <paths>`, new files included; never `git add -N`",
    "that exists only in the working tree has neither form, so stage it before the call and never hand it off unstaged",
    "kept out of the index and named by `git diff` in the worktree for a staged candidate or by `git diff <head>` for a committed one",
    "**Progress comments (Captain, 2026-10-15).**",
    "Phase: draft | build | review round N | gate | CI",
    "**Explicit models and the model guard (Captain, 2026-10-17",
    "on every Builder call",
    "whose `interactionType` is `conversation-agent`",
    "`firstDispatchedModel`",
    "**Session log trim (Captain, 2026-11-04).**",
    "d:/ProbOS/logs/session-log-status.json",
    "d:/ProbOS/logs/trim-request.json",
    "Stopped for log trim",
    "Read it after every merge, even while an overlapped consult is still running",
    "Each progress comment's `Log:` line (**Progress comments**) states the file's `size_mib` and `trim_due`",
    "While `trim_due` is `true`, start no new background consult or overlapped preparation",
    "scripts/issue_claim.py claim <issue> --lane <lane> --branch <branch>",
    "an `extra` entry whose `trim_due` is `true` counts in this rule as this session's own `trim_due`",
    "`session_id` (the file's top-level `session_id`, this session's, never an `extra` entry's)",
)

# Shared rules the constitution keeps.
SHARED_RULES = (
    "Claims that something does NOT exist require an enumeration you actually ran",
    "run the `Diff Reviewer` subagent on the staged diff",
    "scripts/ad_ceiling.py",
    "`ad_ceiling.py` does not cover BF numbers",
    "How the product makes money",
)

# The review-rounds section: its owner is O; C, CLAUDE.md and the Architect's profile point to it by name,
# and both sides of the round-three brake name the same four options and the same design line.
ARCHITECT_PROFILE = _REPO_ROOT / ".claude" / "agents" / "claude-architect.md"
REVIEW_ROUNDS = "Review Rounds and Progress"
BRAKE_OPTIONS = ("**continue**", "**rescope**", "**split**", "**redesign**")
BRAKE_DESIGN_LINES = ("`Design: holds: <one line of evidence>`", "`Design: suspect:")

_POINTER = re.compile(r"`((?:\.github|\.claude|docs|scripts)/[^`\s]*\.(?:md|py))`")
# Local role profiles that exist only in a developer's checkout (.claude/ is gitignored).
UNTRACKED_LOCAL = frozenset({".claude/agents/builder.md", ".claude/agents/architect.md"})

RETIRED = re.compile(r"probos-(?:architect|builder|diff-reviewer)(?![-\w])|ProbOS Supervised|supervised-worker\.json")
RETIRED_FILES = (
    ".github/agents/probos-architect.agent.md",
    ".github/agents/probos-builder.agent.md",
    ".github/agents/probos-diff-reviewer.agent.md",
    ".github/supervised-worker.json",
)
_SCANNED_TREES = (".github", "scripts", "src", "tests")

_FRONT_MATTER = re.compile(r"\A---\n(.*?)\n---[ \t]*(?:\n|\Z)", re.DOTALL)
_HEADING = re.compile(r"^#{1,6}\s+(.+?)\s*$")
_LIST_MARKER = re.compile(r"^(?:[-*+]|\d+[.)])\s+")
_SENTENCE_END = re.compile(r"(?<=[.!?])\s+")

# Two synthetic texts that share exactly one long sentence, written with different
# markup and case, plus a short sentence they also share that must not be reported.
_PLANTED_PAIR = {
    "first": (
        "# First\n\n"
        "- **Every changed contract** has to be traced through all of its   production consumers before commit.\n"
        "A sentence that exists only in the first of these two texts and is long enough to count.\n"
    ),
    "second": (
        "# Second\n\n"
        "every Changed contract has to be traced through all of its production consumers before commit. Short shared line.\n"
        "A sentence that exists only in the second of these two texts and is long enough to count.\n"
        "Short shared line.\n"
    ),
}
_PLANTED_NORMALISED = (
    "every changed contract has to be traced through all of its production consumers before commit."
)


def _text(path: Path) -> str:
    """The file as UTF-8 text with LF line endings (universal newlines), whatever the checkout's EOL."""
    return path.read_text(encoding="utf-8")


def _rel(path: Path) -> str:
    return path.relative_to(_REPO_ROOT).as_posix()


def _front_matter(path: Path) -> dict[str, object] | None:
    """The parsed YAML front matter of a profile, or None when it has none."""
    match = _FRONT_MATTER.match(_text(path))
    if match is None:
        return None
    meta = yaml.safe_load(match.group(1))
    assert isinstance(meta, dict), f"{_rel(path)}: front matter is not a mapping"
    return meta


def _headings(path: Path) -> list[str]:
    """Markdown heading texts (leading #s removed) outside fenced code blocks."""
    found: list[str] = []
    in_fence = False
    for line in _text(path).split("\n"):
        if line.lstrip().startswith("```"):
            in_fence = not in_fence
        elif not in_fence:
            match = _HEADING.match(line)
            if match is not None:
                found.append(match.group(1))
    return found


def _normalise(sentence: str) -> str:
    """Strip emphasis markers and a list marker, collapse whitespace, lowercase."""
    plain = _LIST_MARKER.sub("", sentence.replace("**", "").strip())
    return re.sub(r"\s+", " ", plain).strip().lower()


def _sentence_units(text: str) -> list[str]:
    """Normalised sentences of at least ``_MIN_SENTENCE_CHARS`` characters, YAML front matter excluded."""
    match = _FRONT_MATTER.match(text)
    body = text[match.end():] if match is not None else text
    units: list[str] = []
    for line in body.split("\n"):
        for raw in _SENTENCE_END.split(line.replace("**", "")):
            unit = _normalise(raw)
            if len(unit) >= _MIN_SENTENCE_CHARS:
                units.append(unit)
    return units


def _duplicated_sentences(texts: dict[str, str]) -> dict[str, list[str]]:
    """Each normalised sentence found more than once across ``texts``, with the names holding it."""
    seen: dict[str, list[str]] = {}
    for name, text in texts.items():
        for unit in _sentence_units(text):
            seen.setdefault(unit, []).append(name)
    return {unit: names for unit, names in seen.items() if len(names) > 1}


def _scan_for_retired_references() -> tuple[list[str], list[str]]:
    """Walk the scanned paths and return (files visited, ``path:line: text`` hits).

    The walk uses ``pathlib``, never a gitignore-aware search: ``.gitignore`` excludes
    ``.claude/``, so ripgrep from the repository root skips the tracked
    ``.claude/agents/claude-*.md`` files, one of which names a memory file that this
    pattern must not match. Bytecode caches are build output, and this file's own cache
    holds the pattern text, so ``__pycache__`` is skipped along with this file.
    """
    candidates: list[Path] = []
    for tree in _SCANNED_TREES:
        candidates.extend(path for path in (_REPO_ROOT / tree).rglob("*") if path.is_file())
    candidates.extend(sorted((_REPO_ROOT / ".claude" / "agents").glob("claude-*.md")))
    candidates.append(CLAUDE_MD)
    visited: list[str] = []
    hits: list[str] = []
    for path in candidates:
        if path == _THIS_FILE or "__pycache__" in path.parts:
            continue
        try:
            text = path.read_text(encoding="utf-8", errors="replace")
        except OSError:
            continue  # a temp file another test removed mid-walk is not tracked content
        rel = _rel(path)
        visited.append(rel)
        for match in RETIRED.finditer(text):
            hits.append(f"{rel}:{text.count(chr(10), 0, match.start()) + 1}: {match.group(0)}")
    return visited, hits


# ── the constitution ───────────────────────────────────────────────


def test_constitution_opens_with_orchestrator_routing_line() -> None:
    assert CONSTITUTION.is_file(), f"{_rel(CONSTITUTION)} is missing"
    lines = [line for line in _text(CONSTITUTION).split("\n") if line.strip()]
    assert len(lines) >= 3, "the constitution is nearly empty"
    assert lines[0].startswith("# "), f"the first line is not the title: {lines[0]!r}"
    assert lines[1] == R0A
    assert lines[2] == R0B


def test_constitution_stays_slim() -> None:
    """The constitution is injected into every Copilot call, so every byte is paid on every call.

    18,000 bytes (LF-normalised UTF-8) is a deliberate cap. Raising it is a deliberate
    decision, taken with the Captain's knowledge and recorded in DECISIONS.md. It is never
    the way to make this test pass: move reference material to ``docs/development/`` and
    point to it from "Where Each Rule Lives".
    """
    text = _text(CONSTITUTION)
    assert text.strip(), f"{_rel(CONSTITUTION)} is empty"
    size = len(text.encode("utf-8"))
    assert size <= CONSTITUTION_CAP_BYTES, (
        f"{_rel(CONSTITUTION)} is {size} bytes, over the {CONSTITUTION_CAP_BYTES}-byte cap"
    )


def test_constitution_prefix_delivered_to_the_native_builder(tmp_path: Path) -> None:
    """AD-1200 reads at most INSTRUCTION_FILE_BYTES of each instruction file, so ProbOS's own
    builder receives a typed prefix of the constitution, not the whole file. The prefix must
    still carry the title, the routing lines and the whole Evidence Standard (it ends where
    the Adversarial Review heading begins).

    If the premise fails (the cap changed, or C now fits), restate this test deliberately:
    a C that fits must be asserted ``delivery == "complete"``.
    """
    # Premise: the per-file cap and C's size are what this test was written against.
    assert INSTRUCTION_FILE_BYTES == 8192, (
        f"AD-1200's per-file cap changed to {INSTRUCTION_FILE_BYTES}; restate T3"
    )
    file_text = CONSTITUTION.read_bytes().decode("utf-8-sig")
    size = len(file_text.encode("utf-8"))
    assert size > INSTRUCTION_FILE_BYTES, (
        f"{_rel(CONSTITUTION)} is {size} bytes and now fits the {INSTRUCTION_FILE_BYTES}-byte "
        "per-file cap; restate T3 to assert delivery == 'complete'"
    )

    repo = tmp_path / "project"
    (repo / ".git").mkdir(parents=True)
    copied = repo / ".github" / "copilot-instructions.md"
    copied.parent.mkdir()
    shutil.copyfile(CONSTITUTION, copied)

    rendered = render_repository_instructions(discover_repository_instructions(repo))

    frames = [json.loads(line) for line in rendered.splitlines() if line.startswith('{"source":')]
    ours = [frame for frame in frames if str(frame["source"]).endswith("copilot-instructions.md")]
    assert len(ours) == 1, f"expected one copilot-instructions.md frame, got {[f['source'] for f in frames]}"
    frame = ours[0]
    assert frame["status"] == "truncated", f"status {frame['status']!r}"
    assert frame["delivery"] == "prefix", f"delivery {frame['delivery']!r}"

    content = frame["content"]
    assert content, "the delivered prefix is empty"
    assert len(content.encode("utf-8")) <= INSTRUCTION_FILE_BYTES
    assert file_text.startswith(content), "the delivered text is not a prefix of the constitution"

    for required in (
        R0A,
        R0B,
        "## Evidence Standard (Standing Order, both modes)",
        "## Adversarial Review Before Every Commit (Standing Order, both modes)",
    ):
        assert required in content, (
            f"{required!r} is no longer inside the first {INSTRUCTION_FILE_BYTES} bytes "
            "that AD-1200 delivers to ProbOS's own builder"
        )


def test_engineering_principles_acceptance_line_still_resolves() -> None:
    """About 800 prompts say "comply with the Engineering Principles in `.github/copilot-instructions.md`"."""
    constitution = _text(CONSTITUTION)
    engineering = _text(ENGINEERING).split("\n")
    assert "## Building: Engineering Principles (Standing Order)" in constitution.split("\n")
    assert "docs/development/engineering-principles.md" in constitution
    assert "### SOLID Principles" in engineering
    assert "### Testing Standards" in engineering


# ── one owner per rule ─────────────────────────────────────────────


def test_each_section_has_exactly_one_owner() -> None:
    absent = [_rel(path) for path in GOVERNED if not path.is_file()]
    assert not absent, f"governed files are missing: {absent}"
    headings = {path: _headings(path) for path in GOVERNED}
    problems: list[str] = []
    for heading, owner in OWNERS.items():
        where = {_rel(path): found.count(heading) for path, found in headings.items() if heading in found}
        if where != {_rel(owner): 1}:
            problems.append(f"{heading!r}: expected once in {_rel(owner)}, found {where or 'nowhere'}")
    assert not problems, "\n".join(problems)


def test_no_sentence_is_duplicated_across_instruction_files() -> None:
    """A rule lives in one file. A duplicate, in ``CLAUDE.md`` too, is replaced by a pointer."""
    texts = {_rel(path): _text(path) for path in GOVERNED}
    compared = sum(len(_sentence_units(text)) for text in texts.values())
    assert compared >= 200, f"only {compared} sentences were compared; the detector is not seeing the files"
    planted = _duplicated_sentences(_PLANTED_PAIR)
    assert list(planted) == [_PLANTED_NORMALISED], "the detector missed its own planted duplicate"

    duplicates = _duplicated_sentences(texts)

    assert not duplicates, "sentences in more than one place:\n" + "\n".join(
        f"  {names}: {unit[:100]}" for unit, names in duplicates.items()
    )


def test_duplicate_detector_finds_a_planted_duplicate() -> None:
    found = _duplicated_sentences(_PLANTED_PAIR)

    assert list(found) == [_PLANTED_NORMALISED]
    assert found[_PLANTED_NORMALISED] == ["first", "second"]


# ── the profiles ───────────────────────────────────────────────────


def test_orchestrator_profile_frontmatter_has_cli_shape() -> None:
    meta = _front_matter(ORCHESTRATOR)
    assert meta is not None, f"{_rel(ORCHESTRATOR)} has no YAML front matter"
    assert meta.get("name") == "ProbOS Orchestrator"
    model = meta.get("model")
    assert isinstance(model, str) and model.strip(), f"model must be a non-empty string, got {model!r}"
    assert isinstance(meta.get("description"), str)
    assert meta.get("user-invocable") is True
    assert meta.get("disable-model-invocation") is True
    assert "tools" not in meta, "a tools list shrinks the system message; the profile must omit it"
    assert set(meta) <= _PROFILE_KEYS, f"unknown front-matter keys: {sorted(set(meta) - _PROFILE_KEYS)}"


def test_plain_model_id_pattern_rejects_display_names() -> None:
    for good in ("gpt-6.1-sol", "claude-sonnet-5.5"):
        assert PLAIN_MODEL_ID.match(good), f"premise: {good!r} is a plain id"
    for bad in ("GPT-6.1 Sol (copilot)", "Claude Sonnet 5.5 (copilot)", "GPT-6.1 Sol", "gpt-6.1-sol (copilot)", ""):
        assert not PLAIN_MODEL_ID.match(bad), f"{bad!r} is not a plain id"


def test_agent_profile_models_are_plain_ids() -> None:
    profiles = sorted(_AGENTS_DIR.glob("*.agent.md"))
    assert len(profiles) >= 2, f"only {len(profiles)} agent profiles were found"
    offenders: list[str] = []
    for profile in profiles:
        model = (_front_matter(profile) or {}).get("model")
        if not isinstance(model, str) or not PLAIN_MODEL_ID.match(model):
            offenders.append(f"{profile.name}: {model!r}")
    assert not offenders, f"a profile's model must be a plain id string: {offenders}"


def test_model_guard_quotes_the_profile_ids() -> None:
    orchestrator_model = (_front_matter(ORCHESTRATOR) or {}).get("model")
    reviewer_model = (_front_matter(_AGENTS_DIR / "diff-reviewer.agent.md") or {}).get("model")
    assert isinstance(orchestrator_model, str) and isinstance(reviewer_model, str), "premise: both models are strings"
    orchestrator = _text(ORCHESTRATOR)
    constitution = _text(CONSTITUTION)
    guard = orchestrator.find("\n**Explicit models and the model guard (")
    assert guard != -1, "the orchestrator profile has no model guard paragraph"
    assert f'`"model":"{orchestrator_model}"`' in orchestrator, "the guard must quote the orchestrator's own model"
    assert f'`model: "{reviewer_model}"` on every Diff Reviewer call' in orchestrator
    assert f"`{reviewer_model}`" in constitution, "the constitution must name the reviewer's model"
    # Paragraph starts, not mentions: the Architect-bridge paragraph also names "Overlap waiting" in a cross-reference.
    assert (
        orchestrator.index("\n**Delegate synchronously when the next step needs the result.**")
        < guard
        < orchestrator.index("\n**Overlap waiting with read-only preparation")
    ), "the guard sits between the sync-delegation and overlap paragraphs"


def test_orchestrator_profile_carries_the_procedure() -> None:
    orchestrator = _text(ORCHESTRATOR)
    constitution = _text(CONSTITUTION)
    missing = [needle for needle in PROCEDURE if needle not in orchestrator]
    repeated = [needle for needle in PROCEDURE if needle in constitution]
    assert not missing, f"missing from the orchestrator profile: {missing}"
    assert not repeated, f"also in the constitution, which must only point to them: {repeated}"


def test_constitution_keeps_the_shared_rules() -> None:
    constitution = _text(CONSTITUTION)
    missing = [needle for needle in SHARED_RULES if needle not in constitution]
    assert not missing, f"missing from the constitution: {missing}"


def test_review_rounds_pointers_and_brake_options_agree() -> None:
    """C, CLAUDE.md and claude-architect.md point to the review-rounds section by name
    instead of restating it, and both sides of the round-three brake name the same options and design line."""
    pointers = (CONSTITUTION, CLAUDE_MD, ARCHITECT_PROFILE)
    absent = [_rel(path) for path in (ORCHESTRATOR, *pointers) if not path.is_file()]
    assert not absent, f"files are missing: {absent}"
    assert f"{REVIEW_ROUNDS} (Standing Order)" in _headings(ORCHESTRATOR), "the section heading moved"

    unpointed = [_rel(path) for path in pointers if f"**{REVIEW_ROUNDS}**" not in _text(path)]
    assert not unpointed, f"no pointer to **{REVIEW_ROUNDS}** in: {unpointed}"

    orchestrator, architect = _text(ORCHESTRATOR), _text(ARCHITECT_PROFILE)
    missing = {
        _rel(ORCHESTRATOR): [option for option in BRAKE_OPTIONS if option not in orchestrator],
        _rel(ARCHITECT_PROFILE): [option for option in BRAKE_OPTIONS if option not in architect],
    }
    assert not any(missing.values()), f"brake options the two sides do not share: {missing}"
    lines = {
        _rel(ORCHESTRATOR): [line for line in BRAKE_DESIGN_LINES if line not in orchestrator],
        _rel(ARCHITECT_PROFILE): [line for line in BRAKE_DESIGN_LINES if line not in architect],
    }
    assert not any(lines.values()), f"brake design lines the two sides do not share: {lines}"


def test_brake_handoff_does_not_redefine_frozen() -> None:
    """'Frozen' keeps its plain meaning (a candidate held fixed during a pass) in the round definition and the
    focused check, so the brake's handoff forms are described without it and a working-tree pass still counts."""
    orchestrator = _text(ORCHESTRATOR)
    marker = "**Round-three brake (Captain, 2026-10-15).**"
    assert orchestrator.count(marker) == 1, "the brake paragraph moved or was duplicated"
    brake = orchestrator.split(marker, 1)[1].split("\n\n", 1)[0]
    assert "in one of two forms and no other" in brake, "the paragraph under test is not the handoff clause"
    assert not re.search(r"\bfrozen\b", brake, re.IGNORECASE), "the brake paragraph uses 'frozen' again"


def test_brake_states_the_redesign_rules() -> None:
    """The brake paragraph lists all four options and gates redesign on a suspect design line; the design check
    gives a rebuilt candidate one more round (never a fresh count, which would undo the brake), lands nothing at
    the brake, drafts the amendment outside the read-only call, and removes redesign, not the item, when it would
    need the Captain. The Architect's profile states the same answer rules. Text pins: they catch a dropped or
    reworded rule, not a misread one."""
    orchestrator, architect = _text(ORCHESTRATOR), _text(ARCHITECT_PROFILE)
    brake = orchestrator.split("**Round-three brake (Captain, 2026-10-15).**", 1)[1].split("\n\n", 1)[0]
    missing = [option for option in BRAKE_OPTIONS if option not in brake]
    assert not missing, f"options the brake paragraph does not list: {missing}"
    assert "**redesign** (only after a `Design: suspect:` line" in brake
    assert "the first review of a redesign's rebuilt candidate allows one more round; any later round needs a new decision" in brake
    assert "Ask for the design line first (`Design: holds: <one line of evidence>` or `Design: suspect:" in brake, "the brake request no longer asks for the design line with its evidence"
    marker = "**Design check at the brake (Captain, 2026-11-14).**"
    assert orchestrator.count(marker) == 1, "the design check moved or was duplicated"
    check = orchestrator.split(marker, 1)[1].split("\nWhy: ", 1)[0]
    for rule in (
        "The answer starts with one line, `Design: holds: <one line of evidence>` or `Design: suspect:",
        "a bare `Design: holds` is incomplete",
        "must say why that option does not repeat the suspect choice",
        "redesign lands nothing now",
        "without `--read-only`",
        "does not get a fresh count",
        "Remove redesign from the options",
        "be the second redesign of the same contract",
        "Park the issue only when no viable option remains",
    ):
        assert rule in check, f"the design check no longer says: {rule!r}"
    for rule in (
        "Start the answer with the design line",
        "A bare `Design: holds` without its evidence line is incomplete",
        "Choose **redesign** only after `Design: suspect:`",
        "say why that option does not repeat the suspect choice",
        "Redesign is not an option when it would meet a Captain condition, reverse a recorded Captain decision, "
        "or be the contract's second redesign",
        "separate drafting call without `--read-only`",
    ):
        assert rule in architect, f"claude-architect.md no longer says: {rule!r}"


# --- the Size findings exemption and its count (AD-1359 follow-up, #1769) ---------

SIZE_FINDINGS_MARKER = "**Size findings (AD-1359, #1765).**"
SIZE_COUNT_MARKER = "**Size findings count (AD-1359, #1769).**"
REVIEW_ROUNDS_HEADING = "\n## Review Rounds and Progress (Standing Order)\n"
SIZE_FINDINGS_SENTENCES = 7  # the paragraph's sentences; one added anywhere can widen the exemption

# One entry per condition of the Size findings paragraph's no-review exemption, and its carve-out. A repair that
# deletes only what this change added and nothing uses skips a review round, so dropping or loosening any entry
# widens the one rule that skips a review. Each text occurs once in the paragraph.
SIZE_EXEMPTION_PARTS: tuple[tuple[str, str], ...] = (
    ("carve-out", "unless the extra code breaks something"),
    ("only-repair", "When a deletion is the round's only repair"),
    ("exempt-set", "removes only imports, or bindings whose value makes no call,"),
    ("added-by-this-change", "that this change added"),
    ("unreferenced", "and nothing references"),
    ("plus-lines", "every deleted line is a `+` line of the candidate's diff"),
    (
        "git-grep",
        "a repo-wide `git grep` for each deleted name, config, docs and tests included, finds no other use",
    ),
    ("focused-tests", "run the focused tests and start no further review round"),
    (
        "delta-review",
        "A deleted `def`, class, decorator or call, an import marked `noqa` or inside a `try`, and any other size "
        "repair, such as reverting a change to neighbouring code, gets a delta review, which counts as a round.",
    ),
    (
        "review-rounds-only",
        "The exemption covers review-round repairs only: a repair after a failed gate or CI follows the brake below.",
    ),
)
SIZE_EXEMPTION_SENTENCE = (
    "When a deletion is the round's only repair and removes only imports, or bindings whose value makes no call, "
    "that this change added and nothing references (every deleted line is a `+` line of the candidate's diff, and a "
    "repo-wide `git grep` for each deleted name, config, docs and tests included, finds no other use), run the "
    "focused tests and start no further review round."
)
CONSTITUTION_SIZE_EXEMPTION = (
    "One review-round repair needs no re-review: a size repair that only deletes unreferenced imports or "
    "call-free bindings the change added (**Size findings** in `.github/agents/orchestrator.agent.md`)."
)
SIZE_TAG = "Tag each size finding **size**, so the orchestrator can apply its Size findings rule."
DIFF_REVIEWER_PROFILES = (
    _AGENTS_DIR / "diff-reviewer.agent.md",
    _REPO_ROOT / ".claude" / "agents" / "claude-diff-reviewer.md",
)
SIZE_COUNT_SENTENCE = (
    "The review summary of each item or slice in its pull request states `Size findings: <n>`, the findings tagged "
    "**size** under the rule above (`0` too: silence is not a count), and names each: deleted in round <k>, deleted "
    "without re-review, or filed."
)


def _size_findings_paragraph() -> str:
    """The orchestrator's Size findings paragraph: the text after its marker up to the next blank line."""
    orchestrator = _text(ORCHESTRATOR)
    assert orchestrator.count(SIZE_FINDINGS_MARKER) == 1, "the Size findings paragraph moved or was duplicated"
    return orchestrator.split(SIZE_FINDINGS_MARKER, 1)[1].split("\n\n", 1)[0].strip()


@pytest.mark.parametrize(
    ("label", "text"), SIZE_EXEMPTION_PARTS, ids=[label for label, _ in SIZE_EXEMPTION_PARTS],
)
def test_size_findings_keeps_each_condition_of_the_no_review_exemption(label: str, text: str) -> None:
    assert text in _size_findings_paragraph(), f"the Size findings paragraph lost or changed its {label} condition"


def test_size_findings_exemption_sentence_is_verbatim_and_the_paragraph_adds_no_other_sentence() -> None:
    paragraph = _size_findings_paragraph()
    assert SIZE_EXEMPTION_SENTENCE in paragraph, "the exemption sentence changed"
    sentences = [sentence for sentence in _SENTENCE_END.split(paragraph) if sentence]
    assert len(sentences) == SIZE_FINDINGS_SENTENCES, (
        f"the Size findings paragraph has {len(sentences)} sentences, not {SIZE_FINDINGS_SENTENCES}: a sentence "
        "added here can widen the exemption, so change this test on purpose"
    )


def test_constitution_states_the_size_exemption() -> None:
    assert CONSTITUTION_SIZE_EXEMPTION in _text(CONSTITUTION), "the constitution's size-exemption sentence changed"


@pytest.mark.parametrize("profile", DIFF_REVIEWER_PROFILES, ids=[path.name for path in DIFF_REVIEWER_PROFILES])
def test_diff_reviewer_profiles_tag_size_findings(profile: Path) -> None:
    """The orchestrator's size rules and its count apply to findings a reviewer tags size."""
    assert profile.is_file(), f"{_rel(profile)} is missing"
    assert SIZE_TAG in _text(profile), f"{_rel(profile)} no longer tells the reviewer to tag size findings"


def test_review_summaries_state_the_size_findings_count() -> None:
    """Each item's review summary states how many size findings it had, zero included (#1769): a pull request that
    says nothing cannot be told from one that had none. The sentence has its own paragraph, outside the pinned one."""
    orchestrator = _text(ORCHESTRATOR)
    assert orchestrator.count(SIZE_COUNT_MARKER) == 1, "the count paragraph is missing, moved or duplicated"
    count = orchestrator.split(SIZE_COUNT_MARKER, 1)[1].split("\n\n", 1)[0].strip()
    assert count == SIZE_COUNT_SENTENCE, "the count sentence changed"
    assert orchestrator.count(REVIEW_ROUNDS_HEADING) == 1, "premise: the section heading is unique"
    start = orchestrator.index(REVIEW_ROUNDS_HEADING)
    end = orchestrator.index("\n## ", start + len(REVIEW_ROUNDS_HEADING))
    assert start < orchestrator.index(SIZE_COUNT_MARKER) < end, "the count paragraph is outside its section"
    assert "Size findings: <n>" not in _size_findings_paragraph(), "the count sentence is inside the pinned paragraph"


# --- the log trim: read after every merge, stated in each progress comment, no overlap while due (BF-1031) -------

TRIM_SECTION_HEADING = "\n## Session Log Trim (Standing Order)\n"
TRIM_READ_RULE = "Read it after every merge, even while an overlapped consult is still running"
TRIM_PROGRESS_RULE = (
    "Each progress comment's `Log:` line (**Progress comments**) states the file's `size_mib` and `trim_due`"
)
TRIM_NO_CONSULT_RULE = "While `trim_due` is `true`, start no new background consult or overlapped preparation"
# BF-1039 (#2043): another lane's due log counts as this session's, and the request keeps this session's id.
TRIM_EXTRA_RULE = "an `extra` entry whose `trim_due` is `true` counts in this rule as this session's own `trim_due`"
TRIM_SESSION_RULE = "`session_id` (the file's top-level `session_id`, this session's, never an `extra` entry's)"
TRIM_RULES = (
    ("post-merge-read", TRIM_READ_RULE),
    ("progress-log-rule", TRIM_PROGRESS_RULE),
    ("no-new-consult", TRIM_NO_CONSULT_RULE),
    ("extra-entries", TRIM_EXTRA_RULE),
    ("main-session-id", TRIM_SESSION_RULE),
)
PROGRESS_MARKER = "**Progress comments (Captain, 2026-10-15).**"
PROGRESS_LINE_CAP = "At most five lines"
PROGRESS_TEMPLATE_LINES = 5  # the number PROGRESS_LINE_CAP states
PROGRESS_LOG_LINE = "Log: <size_mib> MiB, trim_due <true | false>"
OVERLAP_MARKER = "\n**Overlap waiting with read-only preparation (Captain, 2026-10-14).**"
OVERLAP_POINTER = "Prepare nothing while a log trim is due (**Session Log Trim**)."
_FENCE = "`" * 3  # the Markdown code fence around the progress template
_PROGRESS_TEMPLATE = re.compile(r"[^\n]*\n\n" + _FENCE + r"text\n(.*?)\n" + _FENCE + r"\n", re.DOTALL)


def _paragraph_after(text: str, marker: str) -> str | None:
    """The text after ``marker`` up to the next blank line, or None unless the marker occurs exactly once."""
    if text.count(marker) != 1:
        return None
    return text.split(marker, 1)[1].split("\n\n", 1)[0]


def _log_trim_problems(text: str) -> list[str]:
    """The labels of the log-trim rules an orchestrator profile ``text`` breaks, in a fixed order.

    Session Log Trim owns five rules: each occurs once in the profile, inside that section. The progress
    template carries the Log line within the cap its paragraph states, and the Overlap paragraph points to the owner.
    """
    problems: list[str] = []
    section = ""
    if text.count(TRIM_SECTION_HEADING) == 1:
        start = text.index(TRIM_SECTION_HEADING) + len(TRIM_SECTION_HEADING)
        end = text.find("\n## ", start)
        section = text[start:] if end == -1 else text[start:end]
    for label, rule in TRIM_RULES:
        if text.count(rule) != 1 or section.count(rule) != 1:
            problems.append(label)
    lines: list[str] | None = None
    if text.count(PROGRESS_MARKER) == 1:
        template = _PROGRESS_TEMPLATE.match(text.split(PROGRESS_MARKER, 1)[1])
        if template is not None:
            lines = template.group(1).split("\n")
    if lines is None or not any(line.startswith(PROGRESS_LOG_LINE) for line in lines):
        problems.append("template-log-line")
    paragraph = _paragraph_after(text, PROGRESS_MARKER)
    over_cap = lines is None or len(lines) > PROGRESS_TEMPLATE_LINES
    if over_cap or paragraph is None or PROGRESS_LINE_CAP not in paragraph:
        problems.append("five-lines")
    overlap = _paragraph_after(text, OVERLAP_MARKER)
    if overlap is None or OVERLAP_POINTER not in overlap:
        problems.append("overlap-pointer")
    return problems


# Each planted case is the live profile after its edits (each old text occurs once when its edit is made), and
# exactly one rule refuses it: a checker that refused nothing would pass a broken profile, and one that refused
# for two reasons would name the wrong rule.
TRIM_PLANTED: tuple[tuple[str, tuple[tuple[str, str], ...], str], ...] = (
    ("read-rule-reverted", ((TRIM_READ_RULE, "Read it at each safe point"),), "post-merge-read"),
    (
        "read-rule-copied-elsewhere",
        ((TRIM_SECTION_HEADING, "\n" + TRIM_READ_RULE + ".\n" + TRIM_SECTION_HEADING),),
        "post-merge-read",
    ),
    (
        "read-rule-moved-out",
        (
            (TRIM_READ_RULE, "Read it at each safe point"),
            (TRIM_SECTION_HEADING, "\n" + TRIM_READ_RULE + ".\n" + TRIM_SECTION_HEADING),
        ),
        "post-merge-read",
    ),
    ("progress-rule-dropped", ((TRIM_PROGRESS_RULE, "Each progress comment states the log"),), "progress-log-rule"),
    (
        "no-consult-rule-dropped",
        ((TRIM_NO_CONSULT_RULE, "While `trim_due` is `true`, prepare as usual"),),
        "no-new-consult",
    ),
    ("template-line-reworded", ((PROGRESS_LOG_LINE, "Status: <size_mib> MiB"),), "template-log-line"),
    (
        "template-sixth-line",
        (("\nBlocker: <none, or one line>\n", "\nBlocker: <none, or one line>\nNext: <one line>\n"),),
        "five-lines",
    ),
    ("five-lines-cap-raised", ((PROGRESS_LINE_CAP, "At most six lines"),), "five-lines"),
    ("overlap-pointer-dropped", ((" " + OVERLAP_POINTER, ""),), "overlap-pointer"),
    ("extra-rule-dropped", ((TRIM_EXTRA_RULE, "an `extra` entry is left alone"),), "extra-entries"),
    ("session-rule-reverted", ((TRIM_SESSION_RULE, "`session_id` (taken from the status file)"),), "main-session-id"),
)


def test_log_trim_rules_hold_in_the_profile() -> None:
    """BF-1031 (#1970): the trim check ran only at a safe point, which needs nothing running, and an overlapped
    consult was often still running at a merge, so the check stopped for days. The profile reads the status file
    after every merge, states it in each progress comment and starts no overlapped work while a trim is due."""
    assert all(rule in PROCEDURE for _, rule in TRIM_RULES), "premise: the constitution check covers the trim rules"
    assert _log_trim_problems(_text(ORCHESTRATOR)) == []


@pytest.mark.parametrize(
    ("label", "edits", "refused_by"), TRIM_PLANTED, ids=[label for label, _, _ in TRIM_PLANTED],
)
def test_log_trim_checker_refuses_each_planted_case_by_one_rule(
    label: str, edits: tuple[tuple[str, str], ...], refused_by: str,
) -> None:
    planted = _text(ORCHESTRATOR)
    assert _log_trim_problems(planted) == [], "premise: the live profile keeps every log-trim rule"
    for old, new in edits:
        assert planted.count(old) == 1, f"premise of {label}: {old[:60]!r} does not occur exactly once"
        planted = planted.replace(old, new, 1)
    assert _log_trim_problems(planted) == [refused_by], f"{label} must be refused by {refused_by} alone"


# ── pointers and the retired profiles ──────────────────────────────


def test_pointer_paths_exist() -> None:
    found = {
        (_rel(source), path)
        for source in (CONSTITUTION, ORCHESTRATOR)
        for path in _POINTER.findall(_text(source))
        if "*" not in path  # `.claude/agents/claude-*.md` in the constitution's table is a glob, not a path
    }
    assert len(found) >= 5, f"only {len(found)} pointer paths were found; the extraction is not seeing the files"
    missing = sorted(
        (source, path) for source, path in found
        if path not in UNTRACKED_LOCAL and not (_REPO_ROOT / path).is_file()
    )
    assert not missing, f"pointers to files that do not exist: {missing}"


def test_retired_supervised_worker_profiles_are_gone() -> None:
    visited, hits = _scan_for_retired_references()
    assert len(visited) >= 50, f"the scan visited only {len(visited)} files"
    assert ".claude/agents/claude-architect.md" in visited, "the scan never reached .claude/agents/claude-architect.md"

    present = [rel for rel in RETIRED_FILES if (_REPO_ROOT / rel).exists()]
    assert not present, f"retired files are still present: {present}"
    assert not hits, "references to the retired profiles:\n" + "\n".join(f"  {hit}" for hit in hits)


def test_retired_profile_pattern_is_bounded() -> None:
    assert RETIRED.search("probos-builder.agent.md")
    assert RETIRED.search('"probos-diff-reviewer"')
    assert RETIRED.search("ProbOS Supervised Architect")
    assert not RETIRED.search("/memories/probos-architect-learnings.md")
