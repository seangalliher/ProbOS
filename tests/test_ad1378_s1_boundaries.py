"""AD-1378 S1 (#1935), H5a and H5b: what the hearing faculty, the expressive faculty and the hearing tool may import (contract D4,
section 8 and revision 2i's D-H5-1), and the audio and DSP packages no module under ``src/probos`` may import. Every import
counts, nested and ``TYPE_CHECKING`` ones included: the scan reads the syntax tree, not what a run happens to load.
"""

from __future__ import annotations

import ast
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
SRC = REPO / "src" / "probos"
FACULTY_MUST_NOT_IMPORT = (
    "probos.audio.expressive", "probos.skills", "probos.voice", "probos.routers", "probos.threads", "probos.cognitive",
)
TOOL_MUST_NOT_IMPORT = ("probos.audio.expressive", "probos.skills.violin", "probos.tools.synth_phrase_tool")


def _imported(source: str) -> set[str]:
    """Every module a source text imports; ``from a import b`` names ``a`` and ``a.b`` (b may be a submodule)."""
    names: set[str] = set()
    for node in ast.walk(ast.parse(source)):
        if isinstance(node, ast.Import):
            names |= {alias.name for alias in node.names}
        elif isinstance(node, ast.ImportFrom):
            assert node.level == 0, "relative imports are not used here"
            module = node.module or ""
            names |= {module, *(f"{module}.{alias.name}" for alias in node.names)}
    return names


def _under(names: set[str], prefixes: tuple[str, ...]) -> list[str]:
    return sorted(name for name in names if any(name == prefix or name.startswith(prefix + ".") for prefix in prefixes))


def _package_imports(package: str) -> dict[str, set[str]]:
    files = sorted((SRC.joinpath(*package.split("/"))).glob("*.py"))
    assert files, package
    return {file.name: _imported(file.read_text(encoding="utf-8")) for file in files}


def test_hearing_faculty_imports_no_expressive_skill_voice_router_or_cognitive() -> None:
    assert _under(_imported("from probos.voice import speak\nimport probos.routers.hearing\n"), FACULTY_MUST_NOT_IMPORT) == [
        "probos.routers.hearing", "probos.voice", "probos.voice.speak",
    ]  # premise: the scan sees both forms of import
    assert _under(_imported("def f():\n    from probos.audio import expressive\n"), FACULTY_MUST_NOT_IMPORT) == ["probos.audio.expressive"]
    faculty = _package_imports("audio/hearing")
    assert {"control.py", "features.py", "listener.py", "compare.py", "protocol.py"} <= set(faculty)  # premise: the glob found it
    for name, imported in faculty.items():
        assert _under(imported, FACULTY_MUST_NOT_IMPORT) == [], name


def test_expressive_faculty_imports_no_hearing() -> None:
    assert _under(_imported("from probos.audio.hearing import features\n"), ("probos.audio.hearing",)) == [
        "probos.audio.hearing", "probos.audio.hearing.features",
    ]
    expressive = _package_imports("audio/expressive")
    assert "host_client.py" in expressive
    for name, imported in expressive.items():
        assert _under(imported, ("probos.audio.hearing",)) == [], name


DSP_PACKAGES = ("librosa", "numba", "llvmlite", "scipy.signal", "soundfile", "soxr", "sounddevice", "aubio", "essentia", "pedalboard")


def _dsp_imports(source: str) -> list[str]:
    """The audio or DSP packages a source text imports, by any spelling: ``import``, ``from``, ``from scipy import signal`` and
    a string handed to ``importlib.import_module`` or ``__import__``. Relative imports name no package."""
    names: set[str] = set()
    for node in ast.walk(ast.parse(source)):
        if isinstance(node, ast.Import):
            names |= {alias.name for alias in node.names}
        elif isinstance(node, ast.ImportFrom) and node.level == 0 and node.module:
            names |= {node.module, *(f"{node.module}.{alias.name}" for alias in node.names)}
        elif (
            isinstance(node, ast.Call)
            and ast.unparse(node.func) in ("importlib.import_module", "__import__")
            and node.args
            and isinstance(node.args[0], ast.Constant)
            and isinstance(node.args[0].value, str)
        ):
            names.add(node.args[0].value)
    return _under(names, DSP_PACKAGES)


def test_no_src_module_imports_audio_or_dsp_packages() -> None:
    sample = (
        "import librosa\nfrom numba import jit\nimport llvmlite.binding\nfrom scipy import signal\nimport scipy.signal.windows\n"
        "from soundfile import read\nimport soxr\nimport sounddevice as sd\nimport aubio\nfrom essentia import standard\n"
        "import importlib\nimportlib.import_module('pedalboard')\nimport scipy\nfrom . import librosa\nimport numpy\n"
    )
    assert _dsp_imports(sample) == [
        "aubio", "essentia", "essentia.standard", "librosa", "llvmlite.binding", "numba", "numba.jit", "pedalboard", "scipy.signal",
        "scipy.signal.windows", "sounddevice", "soundfile", "soundfile.read", "soxr",
    ]  # premise: the scan sees every form, and not scipy or numpy themselves, which the vessel may import
    files = sorted(SRC.rglob("*.py"))
    assert len(files) > 500  # premise: the scan reads the real tree
    offenders = {str(path.relative_to(REPO)): hits for path in files if (hits := _dsp_imports(path.read_text(encoding="utf-8")))}
    assert offenders == {}  # the worker's packages live in the operator's venv, which cannot import probos (section 3)


def test_hearing_tool_imports_no_s0_module() -> None:
    assert _under(_imported("from probos.tools.synth_phrase_tool import in_conversation_thread\n"), TOOL_MUST_NOT_IMPORT) == [
        "probos.tools.synth_phrase_tool", "probos.tools.synth_phrase_tool.in_conversation_thread",
    ]  # premise: the scan flags the import D-H5-1 replaces
    assert _under(_imported("def f():\n    import probos.skills.violin.intent\n"), TOOL_MUST_NOT_IMPORT) == ["probos.skills.violin.intent"]
    imported = _imported((SRC / "tools" / "hearing_tool.py").read_text(encoding="utf-8"))
    assert "probos.tools.conversation_scope.in_conversation_thread" in imported  # premise: it is the right file, and it reuses S0's check
    assert _under(imported, TOOL_MUST_NOT_IMPORT) == []


def test_in_conversation_thread_is_one_function_moved_out_of_s0_and_re_exported() -> None:
    from probos.tools import conversation_scope, hearing_tool, synth_phrase_tool

    check = conversation_scope.in_conversation_thread
    assert check.__module__ == "probos.tools.conversation_scope"
    assert synth_phrase_tool.in_conversation_thread is check  # S0's tests still reach it under its old home
    assert hearing_tool.in_conversation_thread is check  # reused, not copied
    s0_tree = ast.parse((SRC / "tools" / "synth_phrase_tool.py").read_text(encoding="utf-8"))
    assert not [
        node for node in s0_tree.body if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)) and node.name == "in_conversation_thread"
    ]
    assert "probos.tools.conversation_scope.in_conversation_thread" in _imported(ast.unparse(s0_tree))
