"""The numbers and listings behind STUDY.qmd, from `audit/data/` and the versions themselves.

STUDY.qmd calls `collect()` once and lays out what it returns; nothing here writes
markdown except `find_package_use.report()`, whose listings the study includes as
they are.
"""

import json
import re
import subprocess
import tempfile
import types
from pathlib import Path

from find_package_use import report, scan

PACKAGES = ("pandas", "pyarrow")
MB = 1024 * 1024
SIDES = ("before", "after")


def git(repo, *args):
    return subprocess.run(["git", "-C", str(repo), *args], capture_output=True, text=True, check=True).stdout


def mb(size):
    return f"{size / MB:,.1f}"


def short(path):
    return path.replace("src/cibmangotree/", "")


def paths():
    """(repo, data): the git top level above this file, and `data/` next to it."""
    here = Path(__file__).resolve().parent
    return Path(git(here, "rev-parse", "--show-toplevel").strip()), here / "data"


def load(data, name):
    path = data / name
    return json.loads(path.read_text(encoding="utf-8")) if path.exists() else None


def checkout(repo, ref, into):
    """Unpack `ref` into a fresh directory and return it."""
    target = Path(into) / re.sub(r"[^\w.-]", "_", ref)
    target.mkdir()
    archive = subprocess.run(["git", "-C", str(repo), "archive", ref], capture_output=True, check=True)
    subprocess.run(["tar", "-x", "-C", str(target)], input=archive.stdout, check=True)
    return target


def executable_lines(source, name):
    lines, stack = set(), [compile(source, name, "exec")]
    while stack:
        code = stack.pop()
        lines.update(line for _, _, line in code.co_lines() if line)
        stack += [const for const in code.co_consts if isinstance(const, types.CodeType)]
    return lines


def compare_link(repo, ref):
    """GitHub compare URL from the upstream default branch to a fork branch, if both are on GitHub."""
    slugs = {}
    for remote in ("upstream", "origin"):
        try:
            url = git(repo, "remote", "get-url", remote).strip()
        except subprocess.CalledProcessError:
            return None
        match = re.search(r"github\.com[:/]([^/]+)/([^/.]+)", url)
        if not match:
            return None
        slugs[remote] = match.groups()
    if "/" in ref and ref.split("/")[0] in ("upstream", "origin"):
        return None
    (up_owner, up_name), (owner, name) = slugs["upstream"], slugs["origin"]
    return f"https://github.com/{up_owner}/{up_name}/compare/main...{owner}:{name}:{ref}"


def is_test(path):
    return Path(path).name.startswith("test_") or "/testing/" in path


def merge_traces(traces):
    """Combine the test-suite and demo traces of one side."""
    held, calls, functions, lines = {}, {}, set(), {}
    for trace in traces:
        for package, path, function, first, kinds in trace["held"]:
            held.setdefault((package, path, function), set()).update(kinds)
        for package, path, function, line, _ in trace["calls"]:
            calls.setdefault((package, path, function), set()).add(line)
        functions.update((path, function) for path, function, _ in trace["ran_functions"])
        for path, numbers in trace["ran_lines"].items():
            lines.setdefault(path, set()).update(numbers)
    return held, calls, functions, lines


def changed_lines(repo, before, after, path):
    """Line numbers in `after`'s version of path that the diff from `before` adds or changes."""
    diff = git(repo, "diff", "-U0", before, after, "--", path)
    numbers = set()
    for match in re.finditer(r"^@@ -\S+ \+(\d+)(?:,(\d+))? @@", diff, re.M):
        start, count = int(match.group(1)), int(match.group(2) or 1)
        numbers.update(range(start, start + count))
    return numbers


def collect(before, after, also=""):
    """Everything STUDY.qmd shows, for the versions `before` and `after` (and `also`, space-separated)."""
    before, after = str(before), str(after)
    also = str(also or "").split()
    repo, data = paths()
    s = types.SimpleNamespace(before=before, after=after, also=also, repo=repo)

    s.run = {side: load(data, f"{side}-run.json") for side in SIDES}
    for info in s.run.values():
        # Drop the wall-clock part ("in 66.38s (0:01:06)"): it measures the tracer, not the suite.
        info["tests_summary"] = re.sub(r" in [\d.]+s.*$", "", info["tests_summary"])
    s.link = compare_link(repo, after)

    # 1. declared
    diff = git(repo, "diff", "-U0", before, after, "--", "pyproject.toml")
    s.pyproject_changes = [line for line in diff.splitlines() if line[:1] in "+-" and line[:3] not in ("+++", "---")]

    # 2. weight
    s.installed = {side: load(data, f"{side}-installed.json") for side in SIDES}
    s.gone = sorted(
        set(s.installed["before"]) - set(s.installed["after"]), key=lambda n: -s.installed["before"][n]["bytes"]
    )
    s.new = sorted(set(s.installed["after"]) - set(s.installed["before"]))
    s.whole = {side: sum(item["bytes"] for item in s.installed[side].values()) for side in SIDES}
    s.bundles = {side: load(data, f"{side}-bundle.json") for side in SIDES}
    s.shrunk = []
    if all(s.bundles.values()):
        after_entries = s.bundles["after"]["entries"]
        rows = []
        for name, item in s.bundles["before"]["entries"].items():
            left = after_entries.get(name, {"bytes": 0})["bytes"]
            if item["bytes"] - left >= MB:
                rows.append((item["bytes"] - left, name, item["bytes"], left))
        s.shrunk = [(name, b, a) for _, name, b, a in sorted(rows, reverse=True)]

    # 3. static scan, on unpacked copies of every version
    s.refs = [before, *also, after]
    with tempfile.TemporaryDirectory() as scratch:
        trees = {ref: checkout(repo, ref, scratch) for ref in s.refs}
        scans = {ref: {package: scan(trees[ref], package) for package in PACKAGES} for ref in s.refs}
        s.locked = {package: scans[before][package]["locked"] for package in PACKAGES}
        s.scans = scans
        s.commits = {ref: git(repo, "rev-parse", "--short", ref).strip() for ref in s.refs}
        s.listings = {
            ref: [line for package in PACKAGES for line in report(trees[ref], package, heading="####")[0]]
            for ref in (before, after)
        }

    # 4. traced
    traces = {side: [load(data, f"{side}-tests.json"), load(data, f"{side}-demo.json")] for side in SIDES}
    s.held, s.calls, s.functions, s.lines = {}, {}, {}, {}
    for side in SIDES:
        s.held[side], s.calls[side], s.functions[side], s.lines[side] = merge_traces(traces[side])
    s.changed_files = set(git(repo, "diff", "--name-only", before, after).split())
    s.after_files = set(git(repo, "ls-tree", "-r", "--name-only", after).split("\n"))

    # 5. checks
    s.tables = {side: load(data, f"{side}-demo-tables.json") for side in SIDES}
    s.coverage, s.not_run = [], []
    names = git(repo, "diff", "--name-only", "--diff-filter=AM", before, after, "--", "src/*.py").split()
    for path in sorted(names):
        if is_test(path):
            continue
        source = git(repo, "show", f"{after}:{path}")
        todo = sorted(changed_lines(repo, before, after, path) & executable_lines(source, path))
        missed = [line for line in todo if line not in s.lines["after"].get(path, set())]
        text = source.splitlines()
        s.not_run += [(path, line, text[line - 1].strip()) for line in missed]
        s.coverage.append((path, len(todo), len(missed)))
    return s


def package_functions(s, package, side="before"):
    """(path, function) pairs that held or called into package on one side, sorted."""
    return sorted({key[1:] for key in list(s.held[side]) + list(s.calls[side]) if key[0] == package})


def counted(keys):
    """'N in M files', or '0'."""
    return f"{len(keys)} in {len({path for path, _ in keys})} files" if keys else "0"
