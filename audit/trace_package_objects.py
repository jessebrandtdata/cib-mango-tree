"""Record, while code runs, where objects of the given packages are present.

The static finder (`find_package_use.py`) lists where a package is named. It
cannot list later method calls on that package's objects (`df.groupby(...)`
names nothing). This tracer covers that from the other side: it watches the
running program and records

- held   every project function that had an object of the package when it
         started, yielded or returned: as an argument, a local, a return value,
         or directly inside a list, tuple, set, dict or project object held by
         one of those;
- calls  every project line that called a Python function of the package;
- ran    which project functions ran at all, and which lines ran in the files
         named by TRACE_LINE_FILES.

It uses `sys.monitoring` (Python 3.12+), which covers every thread, including
ones a native library starts to call back into Python.

Enable it by importing it before the code under study:

    TRACE_ROOT=<repo> TRACE_OUT=<file.json> TRACE_PACKAGES=pandas,pyarrow \
        python -m pytest -p trace_package_objects

Limits: it sees only code that runs, in this process. An object that is
created and dropped inside a single statement is caught by `calls` only, and
only when the package function it reached is written in Python.
"""

import atexit
import json
import os
import sys

ROOT = os.path.realpath(os.environ["TRACE_ROOT"])
PROJECT = os.path.join(ROOT, "src", "cibmangotree") + os.sep
OUT = os.environ["TRACE_OUT"]
PACKAGES = tuple(p for p in os.environ.get("TRACE_PACKAGES", "pandas").split(",") if p)
LINE_FILES = {f for f in os.environ.get("TRACE_LINE_FILES", "").split(",") if f}
SITE = f"{os.sep}site-packages{os.sep}"

monitoring = sys.monitoring
events = monitoring.events
TOOL = monitoring.COVERAGE_ID
DISABLE = monitoring.DISABLE

held = {}  # (package, file, function, first line) -> {"name: type", ...}
calls = {}  # (package, file, function, line) -> {package function, ...}
ran_lines = {}  # file -> {line, ...}
ran_functions = set()  # (file, function, first line)
kinds = {}  # code object -> "project", a package name, or None


def _kind(code):
    """What a code object belongs to: the project, one of the packages, or neither."""
    try:
        return kinds[code]
    except KeyError:
        filename = code.co_filename
        kind = None
        if filename.startswith(PROJECT):
            kind = "project"
        else:
            at = filename.find(SITE)
            if at >= 0:
                package = filename[at + len(SITE) :].split(os.sep, 1)[0]
                kind = package if package in PACKAGES else None
        kinds[code] = kind
        return kind


def _package_of(value):
    root = (type(value).__module__ or "").split(".")[0]
    return root if root in PACKAGES else None


def _find(value):
    """(package, description) if `value` is, or directly holds, a package object."""
    package = _package_of(value)
    if package:
        return package, type(value).__name__
    kind = type(value)
    try:
        if kind in (list, tuple, set, frozenset):
            for item in list(value)[:20]:
                package = _package_of(item)
                if package:
                    return package, f"{kind.__name__} of {type(item).__name__}"
        elif kind is dict:
            for item in list(value.values())[:20]:
                package = _package_of(item)
                if package:
                    return package, f"dict of {type(item).__name__}"
        elif (kind.__module__ or "").startswith("cibmangotree"):
            for attr, item in list(getattr(value, "__dict__", {}).items())[:40]:
                package = _package_of(item)
                if package:
                    return package, f"{kind.__name__}.{attr} is {type(item).__name__}"
    except Exception:
        pass
    return None


def _scan(frame, extra=()):
    code = frame.f_code
    rel = code.co_filename[len(ROOT) + 1 :]
    for name, value in [*frame.f_locals.items(), *extra]:
        hit = _find(value)
        if hit:
            key = (hit[0], rel, code.co_name, code.co_firstlineno)
            held.setdefault(key, set()).add(f"{name}: {hit[1]}")


def _on_start(code, offset):
    kind = _kind(code)
    if kind is None:
        return DISABLE
    frame = sys._getframe(1)
    if kind == "project":
        rel = code.co_filename[len(ROOT) + 1 :]
        ran_functions.add((rel, code.co_name, code.co_firstlineno))
        _scan(frame)
        return None
    # A Python function of one of the packages: note the project line that called it.
    back = frame.f_back
    if back is not None and _kind(back.f_code) == "project":
        rel = back.f_code.co_filename[len(ROOT) + 1 :]
        key = (kind, rel, back.f_code.co_name, back.f_lineno)
        calls.setdefault(key, set()).add(code.co_qualname)
    return None


def _on_return(code, offset, value):
    if _kind(code) != "project":
        return DISABLE
    _scan(sys._getframe(1), [("<return value>", value)])
    return None


def _on_yield(code, offset, value):
    if _kind(code) != "project":
        return DISABLE
    _scan(sys._getframe(1), [("<yielded value>", value)])
    return None


def _on_line(code, line):
    if _kind(code) == "project":
        rel = code.co_filename[len(ROOT) + 1 :]
        if rel in LINE_FILES:
            ran_lines.setdefault(rel, set()).add(line)
    # Whether a line ran is all that is needed, so each line reports once.
    return DISABLE


def _write():
    monitoring.set_events(TOOL, 0)
    data = {
        "packages": list(PACKAGES),
        "held": [[*key, sorted(value)] for key, value in sorted(held.items())],
        "calls": [[*key, sorted(value)] for key, value in sorted(calls.items())],
        "ran_lines": {name: sorted(lines) for name, lines in sorted(ran_lines.items())},
        "ran_functions": sorted(ran_functions),
    }
    with open(OUT, "w", encoding="utf-8") as handle:
        json.dump(data, handle)
        handle.write("\n")


monitoring.use_tool_id(TOOL, "trace_package_objects")
monitoring.register_callback(TOOL, events.PY_START, _on_start)
monitoring.register_callback(TOOL, events.PY_RESUME, _on_start)
monitoring.register_callback(TOOL, events.PY_RETURN, _on_return)
monitoring.register_callback(TOOL, events.PY_YIELD, _on_yield)
monitoring.register_callback(TOOL, events.LINE, _on_line)
monitoring.set_events(TOOL, events.PY_START | events.PY_RESUME | events.PY_RETURN | events.PY_YIELD | events.LINE)
atexit.register(_write)
