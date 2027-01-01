"""AD-1346 M3e4c3a (#1604): the census of #1604 property 1's store-write class, its file writes.

``tests/fixtures/ad1346_file_write_census.py`` holds the census: ``file_write_points`` scans ``src``;
``FILE_WRITE_FILES`` gives each file that holds a point a coverage; ``FILE_AGENT_ATTRIBUTED_SCOPES`` and
``FILE_AGENT_ATTRIBUTED_STATE_SCOPES`` give scopes and an author name for the files whose rows are pending for AD-1346
M3e4d.

- WF1  every file the scan finds is a row of ``FILE_WRITE_FILES`` and every row is one: 74 files (3 pending for
       AD-1346 M3e4d, 69 the ship's and 2 command-line), and 219 points counted by name.
- WF2  the scan on a synthetic module: the seven methods of ``FILE_WRITE_METHODS``, the seven functions of
       ``MODULE_WRITES``, ``os.open`` with a write flag, ``open`` and ``fdopen`` with a mode that writes (by position
       and by keyword), a ``Path`` replace and rename with one argument, the three methods of ``PINNED_WRITES``, a
       method handed to an executor and to ``asyncio.to_thread``, ``remove_file`` handed to an executor, a write in a
       lambda, one in a nested function and one at module level are points; ``str.replace`` with two arguments or
       with a keyword, ``open`` with no mode, a read mode or a mode in a variable, a file name that starts with a
       mode's letter, ``os.open`` with a read flag or with flags in a variable, a handle's ``write``, ``json.dump``,
       ``make_directory``, ``remove_directory``, a method reached through ``getattr`` and a string that holds a
       write's text are not.
- WF3  the rows pending for AD-1346 M3e4d are the keys of the two tables, the Ship's Records' file is the one key of
       ``FILE_AGENT_ATTRIBUTED_SCOPES`` and its value is pinned; its scope holds a point the scan finds, its author
       name is a parameter (positional-only, positional or keyword-only) of the one function of that qualified name,
       and a dict display in that function maps the ``str`` constant of that name to that name.
- WF4  the command-line rows are ``__main__.py`` and the doctor's data-directory check, each under
       ``OUTSIDE_RUNTIME``, and no other row lies under it.
- WF5  in ``src`` the scan finds two methods handed to an executor (``cognitive/session_manager.py``), a ``Path``
       rename with one argument (``cognitive/dreaming.py``), and in ``task_sessions/browser.py`` one point, the file
       its rendered script is written to.
- WF6  every row is ``System`` under ``SHIP`` with a reason but the rows pending for AD-1346 M3e4d and the
       ``OutsideRuntime`` rows.
- WF7  outside ``cognitive/ready_room/idea_store.py`` no ``src`` call passes a ``captured_by`` keyword, and no
       ``src`` call's function is named ``AgentVersion``.
- WF8  ``FILE_AGENT_ATTRIBUTED_STATE_SCOPES`` is pinned. For each row, its writing scope holds a point the scan finds;
       an assignment at module level binds its module-level name, and the one function of the writing scope's
       qualified name holds that name as a ``Name`` node. The author's parameter is a parameter (positional-only,
       positional or keyword-only) of the one function of the first scope's qualified name; when the author names a
       field, that parameter's annotation is a ``Name`` of a class at module level whose body annotates the field.
       That function passes the parameter as a positional argument to a method called on the module-level name, and
       calls a function by a ``Name`` equal to the writing scope.
- WF9  ``PINNED_WRITES`` is pinned, and it is the set of methods of ``PinnedDirectory`` in ``security/file_access.py``
       that hold a point the scan finds. In ``execution/workspace_result_store.py`` the scan finds ``remove_file`` in
       ``GenerationReaper._reap_entry`` and ``ArtifactIO._drop_staged``, and ``write_new`` and ``publish_file`` in
       ``ArtifactIO._publish_in``, and nothing else.
"""

from __future__ import annotations

import ast
from collections import Counter

from tests.fixtures.ad1346_effect_census import OUTSIDE_RUNTIME, SHIP, OutsideRuntime, Pending, System, src_sources
from tests.fixtures.ad1346_file_write_census import (
    FILE_AGENT_ATTRIBUTED_SCOPES,
    FILE_AGENT_ATTRIBUTED_STATE_SCOPES,
    FILE_WRITE_FILES,
    PINNED_WRITES,
    file_write_files,
    file_write_points,
    file_write_scan,
)

_RECORDS = "src/probos/knowledge/records_store.py"
_IDEAS = "src/probos/cognitive/ready_room/idea_store.py"
_FILE_ACCESS = "src/probos/security/file_access.py"
_RESULT_STORE = "src/probos/execution/workspace_result_store.py"

_SYNTHETIC = '''\
import asyncio
import json
import os
import shutil


class Store:
    def write(self, path, tmp, loop, fd, data, kw, text, mode, handle):
        path.write_text(data)
        path.write_bytes(data)
        path.unlink(missing_ok=True)
        shutil.rmtree(path)
        shutil.copy2(tmp, path)
        shutil.copyfile(tmp, path)
        shutil.copytree(tmp, path)
        shutil.copy(tmp, path)
        shutil.move(tmp, path)
        os.replace(tmp, path)
        os.rename(tmp, path)
        os.remove(path)
        os.link(tmp, path)
        os.write(fd, data)
        os.open(path, os.O_WRONLY | os.O_CREAT)
        open(path, "w")
        path.open("a")
        os.fdopen(fd, "wb")
        open(path, mode="r+")
        tmp.replace(path)
        tmp.rename(path)
        loop.run_in_executor(None, path.unlink)
        asyncio.to_thread(os.replace, tmp, path)
        path.write_new("a", data)
        path.publish_file("a", "b")
        path.remove_file("a")
        loop.run_in_executor(None, path.remove_file, "a")
        path.make_directory("a")
        path.remove_directory("a")
        text.replace("a", "b")
        text.replace(old="a")
        open(path)
        open(path, "rb")
        path.open(mode="r")
        os.open(path, os.O_RDONLY)
        os.open(path, kw)
        open(path, mode)
        open("w.log")
        handle.write(data)
        json.dump(data, handle)
        getattr(path, "unlink")()
        script = "path.write_text(data)"
        later = lambda: os.replace(tmp, path)

        def inner():
            return path.write_text(data)

        return later, inner, script


shutil.rmtree("p")
'''


def _kind(cover: Pending | OutsideRuntime | System) -> str:
    return f"Pending {cover.owner}" if isinstance(cover, Pending) else type(cover).__name__


def _found(path: str) -> set[tuple[str, str]]:
    """(scope, name) of each point the scan finds in ``path``."""
    return {(scope, name) for rel, scope, _line, name in file_write_points() if rel == path}


def _function(path: str, qualified: str) -> ast.FunctionDef | ast.AsyncFunctionDef:
    """The one function of ``path``, reached through class and function bodies, whose dotted name is ``qualified``."""
    found: list[ast.FunctionDef | ast.AsyncFunctionDef] = []

    def visit(body: list[ast.stmt], scope: list[str]) -> None:
        for node in body:
            if isinstance(node, (ast.ClassDef, ast.FunctionDef, ast.AsyncFunctionDef)):
                name = [*scope, node.name]
                if not isinstance(node, ast.ClassDef) and ".".join(name) == qualified:
                    found.append(node)
                visit(node.body, name)

    visit(ast.parse(src_sources()[path], filename=path).body, [])
    assert len(found) == 1, (path, qualified, len(found))
    return found[0]


def _called(node: ast.Call) -> str:
    """The name of the function ``node`` calls, a name or an attribute, else the empty string."""
    func = node.func
    return func.id if isinstance(func, ast.Name) else func.attr if isinstance(func, ast.Attribute) else ""


def test_every_file_with_a_file_write_is_a_row_and_every_row_is_one() -> None:
    """WF1 (D253, D254, D259, D264, D269, D275, D280; kills EF-12, EZ-3, EZ-4): a file that gains its first file write
    fails here."""
    found = file_write_files()
    assert sorted(found - FILE_WRITE_FILES.keys()) == []
    assert sorted(FILE_WRITE_FILES.keys() - found) == []
    # AD-1445 (#2359): ward_room/erase.py is one more file, the ship's (79 -> 80, System 74 -> 75).
    # AD-1449 (#1949): identity_instances.py is one more file, the ship's (80 -> 81, System 75 -> 76).
    assert len(found) == 81, len(found)  # AD-1378: 74 on main after S0; S1's hearing listener, S2's recording store and S2b L6b1's skill nature ledger each add one file; BF-1017 S4 (#1909) adds bridge_alert_state.py; AD-1332 S1 (#1535) adds swe_harness/apply_patch.py
    kinds = Counter(_kind(cover) for cover in FILE_WRITE_FILES.values())
    assert kinds == {"Pending M3e4d": 3, "System": 76, "OutsideRuntime": 2}, kinds  # AD-1378 S1 (#1935), S2 L2 and S2b L6b1: System 69 -> 72; BF-1017 S4: 72 -> 73; AD-1332 S1: 73 -> 74
    assert Counter(name for _path, _scope, _line, name in file_write_points()) == {
        # #1805: commit_write's one-step write: write_text -1; unlink, replace and open (its "x" create) +1 each.
        # AD-1378 S0 M3 (music/host_client.py): rmtree +2, open +1.
        # AD-1378 S1 (#1935) (hearing/listener.py): rmtree +1 (_remove_directory), open +1 (the stderr file).
        # AD-1378 S2 L2 (audio/recordings.py): unlink +4, replace +1, open +2 (the discard marker is created in place).
        # AD-1378 S2b L6b1 (skills/nature.py): open +1 (SkillNatureLedger.append's one append handle, mode "ab"; its read opens are "rb").
        "write_text": 58,
        "write_bytes": 7,
        # BF-1017 S4 (#1909) (bridge_alert_state.py): unlink +1 (the temporary file), replace +2 (save, _set_aside), fdopen +1.
        # #2089 D1 and D2 (bridge_alert_state.py): open +2 (_set_aside's exclusive create, save's open by name), unlink +1
        # (_set_aside deletes a reservation whose rename failed), fdopen -1 (save opens its temporary file by name).
        # AD-1332 S1 (#1535) (swe_harness/apply_patch.py): unlink +1 (remove_file), replace +1 and open +1 (write_atomic's
        # "xb" temporary file).
        # BF-1018 S2 (#1927) (__main__.py): unlink +1 (the record-stasis command removes its pidfile).
        # AD-1340 S1b (#1568) (knowledge/store.py): unlink +1 (KnowledgeStore.erase_episode deletes an erased episode's copy).
        # AD-1445 (#2359) (ward_room/erase.py): unlink, replace and open +1 each (rewrite_archive's draft).
        "unlink": 77,
        "rmtree": 16,
        "copy2": 2,
        "copyfile": 1,
        "copytree": 1,
        # AD-1449 (#1949) (identity_instances.py): replace and open +1 each (DepartureWitness.write's draft).
        "replace": 31,
        "rename": 2,
        "open": 27,
        "fdopen": 10,
        "write": 2,
        "link": 4,
        "write_new": 3,
        "publish_file": 1,
        "remove_file": 3,
    }


def test_the_file_write_scan_on_a_synthetic_module() -> None:
    """WF2 (D253, D278; kills EF-1, EF-2, EF-3, EF-4, EF-6, EF-9, EF-13, EF-14, EF-15, EZ-2)."""
    assert file_write_scan(_SYNTHETIC) == [
        ("Store.write", 9, "write_text"),
        ("Store.write", 10, "write_bytes"),
        ("Store.write", 11, "unlink"),
        ("Store.write", 12, "rmtree"),
        ("Store.write", 13, "copy2"),
        ("Store.write", 14, "copyfile"),
        ("Store.write", 15, "copytree"),
        ("Store.write", 16, "copy"),
        ("Store.write", 17, "move"),
        ("Store.write", 18, "replace"),
        ("Store.write", 19, "rename"),
        ("Store.write", 20, "remove"),
        ("Store.write", 21, "link"),
        ("Store.write", 22, "write"),
        ("Store.write", 23, "open"),
        ("Store.write", 24, "open"),
        ("Store.write", 25, "open"),
        ("Store.write", 26, "fdopen"),
        ("Store.write", 27, "open"),
        ("Store.write", 28, "replace"),
        ("Store.write", 29, "rename"),
        ("Store.write", 30, "unlink"),
        ("Store.write", 31, "replace"),
        ("Store.write", 32, "write_new"),
        ("Store.write", 33, "publish_file"),
        ("Store.write", 34, "remove_file"),
        ("Store.write", 35, "remove_file"),
        ("Store.write", 51, "replace"),
        ("Store.write.inner", 54, "write_text"),
        ("<module>", 59, "rmtree"),
    ]


def test_the_agent_attributed_row_writes_and_records_its_author() -> None:
    """WF3 (D239, D255, D274; kills EF-7, EF-8, EJ-3, EL-4, EM-7, EN-1)."""
    pending = {path for path, cover in FILE_WRITE_FILES.items() if isinstance(cover, Pending) and cover.owner == "M3e4d"}
    assert pending == FILE_AGENT_ATTRIBUTED_SCOPES.keys() | FILE_AGENT_ATTRIBUTED_STATE_SCOPES.keys(), pending
    assert FILE_AGENT_ATTRIBUTED_SCOPES.keys() == {_RECORDS}, FILE_AGENT_ATTRIBUTED_SCOPES.keys()
    assert FILE_AGENT_ATTRIBUTED_SCOPES[_RECORDS] == ("RecordsStore.write_entry", "author")
    points = {(path, scope) for path, scope, _line, _name in file_write_points()}
    for path, (scope, author) in FILE_AGENT_ATTRIBUTED_SCOPES.items():
        assert (path, scope) in points, (path, scope)
        function = _function(path, scope)
        arguments = function.args
        parameters = {arg.arg for arg in (*arguments.posonlyargs, *arguments.args, *arguments.kwonlyargs)}
        assert author in parameters, (path, scope, author)
        assert any(
            isinstance(key, ast.Constant) and key.value == author and isinstance(value, ast.Name) and value.id == author
            for node in ast.walk(function)
            if isinstance(node, ast.Dict)
            for key, value in zip(node.keys, node.values)
        ), (path, scope, author)


def test_the_command_line_rows() -> None:
    """WF4 (D167; kills EF-11, EJ-7, EM-8)."""
    outside = sorted(path for path, cover in FILE_WRITE_FILES.items() if isinstance(cover, OutsideRuntime))
    assert outside == ["src/probos/__main__.py", "src/probos/doctor/checks/data_dir_check.py"], outside
    assert all(path.startswith(OUTSIDE_RUNTIME) for path in outside), outside
    inside = sorted(path for path, cover in FILE_WRITE_FILES.items() if not isinstance(cover, OutsideRuntime))
    assert [path for path in inside if path.startswith(OUTSIDE_RUNTIME)] == []


def test_three_shapes_the_scan_finds_in_src() -> None:
    """WF5 (D253; kills EF-5)."""
    # Methods handed to an executor, not called.
    assert _found("src/probos/cognitive/session_manager.py") == {
        ("SessionManager.close_session", "rename"),
        ("SessionManager._write", "write_text"),
    }
    # A Path rename with one argument.
    assert _found("src/probos/cognitive/dreaming.py") == {("DreamingEngine.dream_cycle", "rename")}
    # The rendered script's writes are text in an f-string; the one point is the file the script is written to.
    assert _found("src/probos/task_sessions/browser.py") == {("write_script", "write_text")}


def test_the_ships_rows() -> None:
    """WF6 (D260, D265, D270, D275; kills EM-4, EM-5, EN-2): every row is ``System`` under ``SHIP`` with a reason but
    the rows pending for AD-1346 M3e4d and the ``OutsideRuntime`` rows."""
    rest = sorted(
        path
        for path, cover in FILE_WRITE_FILES.items()
        if not (isinstance(cover, Pending) and cover.owner == "M3e4d") and not isinstance(cover, OutsideRuntime)
    )
    system = sorted(path for path, cover in FILE_WRITE_FILES.items() if isinstance(cover, System))
    assert system == rest, system
    assert all(cover.principal == SHIP and cover.reason for cover in FILE_WRITE_FILES.values() if isinstance(cover, System))


def test_no_src_call_sets_captured_by_or_builds_an_agent_version() -> None:
    """WF7 (D239, D264, D265; kills EL-6, EL-7, EL-8): outside ``cognitive/ready_room/idea_store.py`` no ``src`` call
    passes a ``captured_by`` keyword, and no ``src`` call's function is named ``AgentVersion``."""
    found = sorted(
        (rel, node.lineno)
        for rel, source in src_sources().items()
        for node in ast.walk(ast.parse(source, filename=rel))
        if isinstance(node, ast.Call)
        and (
            (rel != _IDEAS and any(keyword.arg == "captured_by" for keyword in node.keywords))
            or _called(node) == "AgentVersion"
        )
    )
    assert found == [], found


def test_the_agent_attributed_rows_that_hold_their_author_in_module_state() -> None:
    """WF8 (D239, D274; kills EN-3, EN-4, EN-5, EN-6, EN-7, EN-8, EN-9, EN-10)."""
    assert FILE_AGENT_ATTRIBUTED_STATE_SCOPES == {
        "src/probos/avatars/proposal_history.py": ("append", "agent_id", "_history", "_persist_locked"),
        "src/probos/avatars/vision_proposal_history.py": ("append", "entry.agent_id", "_entries", "_persist_locked"),
    }, FILE_AGENT_ATTRIBUTED_STATE_SCOPES
    points = {(path, scope) for path, scope, _line, _name in file_write_points()}
    for path, (scope, author, state, writer) in FILE_AGENT_ATTRIBUTED_STATE_SCOPES.items():
        assert (path, writer) in points, (path, writer)
        module = ast.parse(src_sources()[path], filename=path).body
        assert any(
            isinstance(target, ast.Name) and target.id == state
            for node in module
            if isinstance(node, (ast.Assign, ast.AnnAssign))
            for target in (node.targets if isinstance(node, ast.Assign) else [node.target])
        ), (path, state)
        assert any(isinstance(node, ast.Name) and node.id == state for node in ast.walk(_function(path, writer))), (path, writer)
        function = _function(path, scope)
        arguments = function.args
        annotations = {arg.arg: arg.annotation for arg in (*arguments.posonlyargs, *arguments.args, *arguments.kwonlyargs)}
        parameter, _dot, field = author.partition(".")
        assert parameter in annotations, (path, scope, parameter)
        if field:
            annotation = annotations[parameter]
            assert isinstance(annotation, ast.Name), (path, scope, parameter)
            assert any(
                isinstance(node, ast.ClassDef)
                and node.name == annotation.id
                and any(isinstance(item, ast.AnnAssign) and isinstance(item.target, ast.Name) and item.target.id == field for item in node.body)
                for node in module
            ), (path, author)
        calls = [node for node in ast.walk(function) if isinstance(node, ast.Call)]
        assert any(
            isinstance(call.func, ast.Attribute)
            and isinstance(call.func.value, ast.Name)
            and call.func.value.id == state
            and any(isinstance(argument, ast.Name) and argument.id == parameter for argument in call.args)
            for call in calls
        ), (path, scope, state)
        assert any(isinstance(call.func, ast.Name) and call.func.id == writer for call in calls), (path, scope, writer)


def test_the_pinned_directory_writes_and_the_workspace_result_store() -> None:
    """WF9 (D278, D279, D280; kills EZ-1, EZ-5, EZ-6, EZ-7, EZ-8)."""
    assert PINNED_WRITES == {"write_new", "publish_file", "remove_file"}, PINNED_WRITES
    methods = {scope.split(".")[1] for scope, _name in _found(_FILE_ACCESS) if scope.startswith("PinnedDirectory.")}
    assert methods == PINNED_WRITES, methods
    assert _found(_RESULT_STORE) == {
        ("GenerationReaper._reap_entry", "remove_file"),
        ("ArtifactIO._publish_in", "write_new"),
        ("ArtifactIO._publish_in", "publish_file"),
        ("ArtifactIO._drop_staged", "remove_file"),
    }, _found(_RESULT_STORE)
