"""Write STUDY.md from the data `run_study.sh` collected. Prints to stdout.

Every number in the document comes from a file under `audit/data/` or from the
two versions themselves; nothing is typed in by hand.
"""

import argparse
import datetime
import json
import re
import subprocess
import tempfile
import types
from pathlib import Path

from find_package_use import report, scan

PACKAGES = ("pandas", "pyarrow")
MB = 1024 * 1024


def git(repo, *args):
    return subprocess.run(["git", "-C", str(repo), *args], capture_output=True, text=True, check=True).stdout


def mb(size):
    return f"{size / MB:,.1f}"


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


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--repo", required=True, type=Path)
    parser.add_argument("--data", required=True, type=Path)
    parser.add_argument("--before", required=True)
    parser.add_argument("--after", required=True)
    parser.add_argument("--also", nargs="*", default=[])
    args = parser.parse_args()
    repo, data = args.repo, args.data

    run = {side: load(data, f"{side}-run.json") for side in ("before", "after")}
    for info in run.values():
        # Drop the wall-clock part ("in 66.38s (0:01:06)"): it measures the tracer, not the suite.
        info["tests_summary"] = re.sub(r" in [\d.]+s.*$", "", info["tests_summary"])
    traces = {side: [load(data, f"{side}-tests.json"), load(data, f"{side}-demo.json")] for side in ("before", "after")}
    out = []
    add = out.append

    add("# pandas and pyarrow in CIB Mango Tree: use, weight, and a version without them")
    add("")
    add(
        f"Generated {datetime.date.today().isoformat()} by `audit/run_study.sh`. Every number and listing below comes from the"
    )
    add("scripts in this folder; the last section says how to regenerate it.")
    add("")
    add("| | Ref | Commit | Python | Platform |")
    add("| --- | --- | --- | --- | --- |")
    for side in ("before", "after"):
        info = run[side]
        add(f"| {side.capitalize()} | `{info['ref']}` | `{info['commit']}` | {info['python']} | {info['platform']} |")
    add("")
    link = compare_link(repo, args.after)
    if link:
        add(f"The After version as a diff against upstream: {link}")
        add("")

    # ---------------------------------------------------------------- declared
    add("## 1. What the project declares")
    add("")
    diff = git(repo, "diff", "-U0", args.before, args.after, "--", "pyproject.toml")
    changed = [line for line in diff.splitlines() if line[:1] in "+-" and line[:3] not in ("+++", "---")]
    add("`pyproject.toml`, Before to After:")
    add("")
    add("```diff")
    out.extend(changed or ["(no change)"])
    add("```")
    add("")

    with tempfile.TemporaryDirectory() as scratch:
        refs = [args.before, *args.also, args.after]
        trees = {ref: checkout(repo, ref, scratch) for ref in refs}
        scans = {ref: {package: scan(trees[ref], package) for package in PACKAGES} for ref in refs}

        for package in PACKAGES:
            locked = scans[args.before][package]["locked"]
            if locked:
                names = ", ".join(f"`{name}`" for name, _ in locked[1]) or "none"
                add(f"- Locked packages in Before that require `{package}`: {names}")
        add("")

        # ------------------------------------------------------------ weight
        add("## 2. What they weigh")
        add("")
        add(
            '1 MB = 1,048,576 bytes. "Zipped" is the size after zip (deflate) compression, which is what a download costs.'
        )
        add("")
        installed = {side: load(data, f"{side}-installed.json") for side in ("before", "after")}
        gone = sorted(
            set(installed["before"]) - set(installed["after"]), key=lambda n: -installed["before"][n]["bytes"]
        )
        new = sorted(set(installed["after"]) - set(installed["before"]))
        add("### Installed in the environment")
        add("")
        add("Distributions installed for Before and not for After (`uv sync --locked` in each):")
        add("")
        add("| Distribution | Version | Installed MB | Zipped MB |")
        add("| --- | --- | ---: | ---: |")
        total = packed = 0
        for name in gone:
            item = installed["before"][name]
            total += item["bytes"]
            packed += item["deflated"]
            add(f"| {name} | {item['version']} | {mb(item['bytes'])} | {mb(item['deflated'])} |")
        add(f"| **Total** | | **{mb(total)}** | **{mb(packed)}** |")
        add("")
        add(f"Distributions installed for After and not for Before: {', '.join(new) or 'none'}.")
        add("")
        whole = {side: sum(item["bytes"] for item in installed[side].values()) for side in installed}
        add(f"All installed distributions: {mb(whole['before'])} MB before, {mb(whole['after'])} MB after.")
        add("")

        bundles = {side: load(data, f"{side}-bundle.json") for side in ("before", "after")}
        add("### In the packaged app")
        add("")
        if all(bundles.values()):
            add(
                f"`pyinstaller pyinstaller.spec` on each version ({run['before']['platform']}). Other platforms were not built."
            )
            add("")
            add("| | Before MB | After MB | Saved MB |")
            add("| --- | ---: | ---: | ---: |")
            rows = (
                ("Unpacked", "bytes"),
                ("Zipped with `zip -r` (how `build_gui.yml` zips the Linux app)", "deflated_following_links"),
                ("Zipped with `zip -r -y` (symlinks kept as links)", "deflated"),
            )
            for label, key in rows:
                b, a = bundles["before"][key], bundles["after"][key]
                add(f"| {label} | {mb(b)} | {mb(a)} | {mb(b - a)} |")
            add("")
            add(
                f"The app contains {bundles['before']['symlinks']} symlinks before and "
                f"{bundles['after']['symlinks']} after. `zip -r` without `-y` stores a full copy of each link's target,"
            )
            add("so that row counts those files twice; the other rows count them once.")
            add("")
            add("Entries of the app's `_internal` folder that shrank or disappeared (1 MB or more):")
            add("")
            add("| Entry | Before MB | After MB |")
            add("| --- | ---: | ---: |")
            before_entries, after_entries = bundles["before"]["entries"], bundles["after"]["entries"]
            rows = []
            for name, item in before_entries.items():
                left = after_entries.get(name, {"bytes": 0})["bytes"]
                if item["bytes"] - left >= MB:
                    rows.append((item["bytes"] - left, name, item["bytes"], left))
            for _, name, b, a in sorted(rows, reverse=True):
                add(f"| `{name}` | {mb(b)} | {mb(a) if a else 'absent'} |")
            add("")
        else:
            add("Not measured in this run (`STUDY_BUNDLE=1` builds and measures it).")
            add("")

        # ------------------------------------------------------------ static
        add("## 3. Where the code names them")
        add("")
        add("From `find_package_use.py`: imports, uses of imported names, and calls that load a package")
        add("without importing it (`to_pandas()`, `from_pandas()`, `to_arrow()`, `from_arrow()`, `use_pyarrow=`).")
        add("")
        add("| Version | Commit | pandas | pyarrow |")
        add("| --- | --- | --- | --- |")
        for ref in refs:
            cells = []
            for package in PACKAGES:
                found = scans[ref][package]
                count = found["code_lines"]
                cells.append(f"{count} lines in {len(found['code_files'])} files" if count else "0")
            commit = git(repo, "rev-parse", "--short", ref).strip()
            add(f"| `{ref}` | `{commit}` | {cells[0]} | {cells[1]} |")
        add("")
        for label, ref in (("Before", args.before), ("After", args.after)):
            add(f"<details><summary>Every line, {label} (<code>{ref}</code>)</summary>")
            add("")
            for package in PACKAGES:
                section, _ = report(trees[ref], package, heading="####")
                out.extend(section)
            add("</details>")
            add("")

    # ------------------------------------------------------------------ traced
    add("## 4. Where their objects go while the code runs")
    add("")
    add("`find_package_use.py` cannot list method calls on an object once it exists (`df.groupby(...)` names")
    add("no package). `trace_package_objects.py` covers that: it ran each version's test suite and `run_demo.py`")
    add("(the time-coordination analyzer on `assets/demo_data/demo_data.csv`) and recorded every project function")
    add("that had a pandas or pyarrow object as an argument, local or return value, and every project line that")
    add("called into either package.")
    add("")

    def merged(side):
        held, calls, functions, lines = {}, {}, set(), {}
        for trace in traces[side]:
            for package, path, function, first, kinds in trace["held"]:
                held.setdefault((package, path, function), set()).update(kinds)
            for package, path, function, line, _ in trace["calls"]:
                calls.setdefault((package, path, function), set()).add(line)
            functions.update((path, function) for path, function, _ in trace["ran_functions"])
            for path, numbers in trace["ran_lines"].items():
                lines.setdefault(path, set()).update(numbers)
        return held, calls, functions, lines

    before_held, before_calls, before_functions, _ = merged("before")
    after_held, after_calls, after_functions, after_lines = merged("after")
    changed_files = set(git(repo, "diff", "--name-only", args.before, args.after).split())
    after_files = set(git(repo, "ls-tree", "-r", "--name-only", args.after).split("\n"))

    add("| | Before | After |")
    add("| --- | --- | --- |")
    add(f"| Test suite | {run['before']['tests_summary']} | {run['after']['tests_summary']} |")
    add(
        f"| Project functions that ran | {len(before_functions)} in {len({p for p, _ in before_functions})} files "
        f"| {len(after_functions)} in {len({p for p, _ in after_functions})} files |"
    )
    for package in PACKAGES:
        cells = []
        for held, calls in ((before_held, before_calls), (after_held, after_calls)):
            keys = {key[1:] for key in list(held) + list(calls) if key[0] == package}
            cells.append(f"{len(keys)} in {len({path for path, _ in keys})} files" if keys else "0")
        add(f"| Functions that held or called into {package} | {cells[0]} | {cells[1]} |")
    add("")

    for package in PACKAGES:
        keys = sorted({key[1:] for key in list(before_held) + list(before_calls) if key[0] == package})
        code_keys = [key for key in keys if not is_test(key[0])]
        test_keys = [key for key in keys if is_test(key[0])]
        files = sorted({path for path, _ in code_keys})
        add(f"### {package}: {len(code_keys)} non-test functions in {len(files)} files (Before)")
        add("")
        if not code_keys:
            add("None.")
            add("")
            continue
        add("| File | Function | Objects present | Lines calling into it | In After |")
        add("| --- | --- | --- | --- | --- |")
        for path, function in code_keys:
            kinds = sorted(before_held.get((package, path, function), ()))
            shown = "; ".join(kinds[:3]) + (" ..." if len(kinds) > 3 else "")
            lines = ", ".join(str(n) for n in sorted(before_calls.get((package, path, function), ())))
            if path not in after_files:
                status = "file removed"
            elif (path, function) in after_functions:
                status = "ran"
            else:
                status = "did not run or was removed"
            short = path.replace("src/cibmangotree/", "")
            add(f"| `{short}` | `{function}` | {shown or '-'} | {lines or '-'} | {status} |")
        add("")
        untouched = [path for path in files if path not in changed_files]
        add(f"- Files above that After changes: {len(files) - len(untouched)} of {len(files)}.")
        if untouched:
            add(f"- **Not changed by After:** {', '.join(f'`{p}`' for p in untouched)}")
        add(f"- Test functions that held or called into {package}: {len(test_keys)}.")
        add("")

    # ------------------------------------------------------------------ checks
    add("## 5. Does After do the same work")
    add("")
    importable = run["after"]["importable"]
    add(
        "- Importable in After's environment: "
        + ", ".join(f"{name} {'yes' if importable[name] else 'no'}" for name in ("pandas", "pyarrow", "polars"))
        + "."
    )
    add(f"- Test suite, Before: {run['before']['tests_summary']} (exit {run['before']['tests_exit']}).")
    add(f"- Test suite, After: {run['after']['tests_summary']} (exit {run['after']['tests_exit']}).")
    add("")
    add("### Analyzer results on the demo data")
    add("")
    add('`run_demo.py` on each version. "Exact" compares rows as written; "normalized" compares them sorted,')
    add("with numbers rounded to 12 significant digits.")
    add("")
    tables = {side: load(data, f"{side}-demo-tables.json") for side in ("before", "after")}
    add("| Table | Rows before | Rows after | Exact | Normalized |")
    add("| --- | ---: | ---: | --- | --- |")
    for name in sorted(set(tables["before"]) | set(tables["after"])):
        b, a = tables["before"].get(name), tables["after"].get(name)
        if not (a and b):
            add(f"| {name} | {b['rows'] if b else 'missing'} | {a['rows'] if a else 'missing'} | - | - |")
            continue
        exact = "same" if a["exact"] == b["exact"] else "**differs**"
        normalized = "same" if a["normalized"] == b["normalized"] else "**differs**"
        add(f"| {name} | {b['rows']} | {a['rows']} | {exact} | {normalized} |")
    add("")

    add("### Lines After changes, and whether anything ran them")
    add("")
    add("Non-test Python files that differ between the two versions. A line counts as run if the test suite or")
    add("`run_demo.py` executed it on After.")
    add("")
    add("| File | Changed executable lines | Run | Not run |")
    add("| --- | ---: | ---: | ---: |")
    not_run = []
    names = git(repo, "diff", "--name-only", "--diff-filter=AM", args.before, args.after, "--", "src/*.py").split()
    for path in sorted(names):
        if is_test(path):
            continue
        diff = git(repo, "diff", "-U0", args.before, args.after, "--", path)
        changed_lines = set()
        for match in re.finditer(r"^@@ -\S+ \+(\d+)(?:,(\d+))? @@", diff, re.M):
            start, count = int(match.group(1)), int(match.group(2) or 1)
            changed_lines.update(range(start, start + count))
        source = git(repo, "show", f"{args.after}:{path}")
        todo = sorted(changed_lines & executable_lines(source, path))
        missed = [line for line in todo if line not in after_lines.get(path, set())]
        text = source.splitlines()
        not_run += [(path, line, text[line - 1].strip()) for line in missed]
        short = path.replace("src/cibmangotree/", "")
        add(f"| `{short}` | {len(todo)} | {len(todo) - len(missed)} | {len(missed)} |")
    add("")
    if not_run:
        add("Changed lines nothing ran:")
        add("")
        add("```")
        for path, line, text in not_run:
            add(f"{path.replace('src/cibmangotree/', '')}:{line}  {text[:100]}")
        add("```")
        add("")

    # ------------------------------------------------------------------ limits
    add("## 6. What these checks cannot see")
    add("")
    add("- Code outside this repository that calls these functions with pandas or pyarrow objects.")
    add("- Code paths that neither the test suite nor `run_demo.py` reaches. The tracer only sees what runs.")
    add("- The app driven by hand in its real window.")
    add("- Other operating systems: everything above ran on the platform named at the top.")
    add("- An import built from a computed string, and objects created and dropped within one statement by")
    add("  package code that is not written in Python.")
    add("")

    add("## 7. Regenerating this document")
    add("")
    add("```bash")
    refs_text = " ".join([args.before, args.after, *args.also])
    add(f"STUDY_BUNDLE=1 audit/run_study.sh {refs_text}")
    add("```")
    add("")
    add("| File | What it does |")
    add("| --- | --- |")
    add("| `find_package_use.py` | Lists where a version of the code names a package (section 3). |")
    add("| `trace_package_objects.py` | Records where a package's objects are present at run time (section 4). |")
    add("| `run_demo.py` | Runs the analyzer on the demo data and fingerprints the results (section 5). |")
    add("| `measure_sizes.py` | Measures installed distributions and the packaged app (section 2). |")
    add("| `run_study.sh` | Runs all of the above on both versions. |")
    add("| `render_study.py` | Writes this file from `data/`. |")
    print("\n".join(out).rstrip())


if __name__ == "__main__":
    main()
