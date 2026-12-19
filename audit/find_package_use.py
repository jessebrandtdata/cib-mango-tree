"""List every place a source tree uses the given Python packages.

Written to answer "can this dependency be removed?". For each package it reports:

1. Declared     where pyproject.toml names it, and which locked packages
                (uv.lock) depend on it.
2. Python code  every import of it, and every later line that uses a name
                that import bound (`pd.DataFrame(...)` after `import pandas as pd`).
3. Bridges      calls that reach the package without importing it: polars
                `to_pandas()` / `from_pandas()` / `to_arrow()` / `from_arrow()`
                and the `use_pyarrow=` keyword all load pandas or pyarrow at
                run time.
4. Other files  any other tracked text file that mentions the package by
                name (build specs, workflows, docs).

Standard library only. Run from anywhere:

    python audit/find_package_use.py --root . pandas pyarrow

Limits: it finds where a package is named or bridged into, which is every way
its objects can come into being. It does not list each later method call on
such an object (`df.groupby(...)` on a pandas frame names nothing). Names are
matched per file, not per scope, so a local variable that reuses an import's
name is reported too. An import built from a computed string is not found.
"""

import argparse
import ast
import os
import re
import sys
import tomllib
from pathlib import Path

SKIP_DIRS = {
    ".git",
    ".venv",
    "venv",
    "node_modules",
    "build",
    "dist",
    "__pycache__",
    "site",
    "audit",
}
SKIP_FILES = {"uv.lock", "pylock.toml"}
TEXT_SUFFIXES = {
    ".md",
    ".toml",
    ".yml",
    ".yaml",
    ".spec",
    ".txt",
    ".cfg",
    ".ini",
    ".json",
    ".sh",
    ".ps1",
}

# Calls that load a package at run time without an import statement in this code.
BRIDGE_METHODS = {
    "pandas": {"to_pandas", "from_pandas"},
    "pyarrow": {"to_pandas", "from_pandas", "to_arrow", "from_arrow"},
}
BRIDGE_KEYWORDS = {"pyarrow": {"use_pyarrow"}}


def tracked_files(root):
    for directory, subdirs, files in os.walk(root):
        subdirs[:] = sorted(d for d in subdirs if d not in SKIP_DIRS)
        for name in sorted(files):
            if name not in SKIP_FILES:
                yield Path(directory) / name


def python_uses(source, package):
    """(line number, kind) pairs for one Python source text."""
    tree = ast.parse(source)
    found = set()
    bound_names = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                if alias.name.split(".")[0] == package:
                    found.add((node.lineno, "import"))
                    bound_names.add(alias.asname or alias.name.split(".")[0])
        elif isinstance(node, ast.ImportFrom):
            if node.level == 0 and (node.module or "").split(".")[0] == package:
                found.add((node.lineno, "import"))
                bound_names.update(alias.asname or alias.name for alias in node.names)
        elif isinstance(node, ast.Constant) and node.value == package:
            # importlib.import_module("pandas"), hidden-import lists, and the like.
            found.add((node.lineno, "name in a string"))
    for node in ast.walk(tree):
        if isinstance(node, ast.Name) and node.id in bound_names:
            found.add((node.lineno, "use"))
        elif isinstance(node, ast.Attribute) and node.attr in BRIDGE_METHODS.get(package, ()):
            found.add((node.lineno, "bridge"))
        elif isinstance(node, ast.keyword) and node.arg in BRIDGE_KEYWORDS.get(package, ()):
            found.add((node.lineno, "bridge"))
    imports = {line for line, kind in found if kind == "import"}
    return sorted((line, kind) for line, kind in found if kind == "import" or line not in imports)


def declared_in_pyproject(root, package):
    path = root / "pyproject.toml"
    if not path.exists():
        return []
    pattern = re.compile(rf"""["']{re.escape(package)}(?![\w-])""", re.IGNORECASE)
    lines = path.read_text(encoding="utf-8").splitlines()
    return [(number, line.strip()) for number, line in enumerate(lines, 1) if pattern.search(line)]


def locked_dependents(root, package):
    """Locked packages that list `package` as a dependency, with the reason."""
    path = root / "uv.lock"
    if not path.exists():
        return None
    lock = tomllib.loads(path.read_text(encoding="utf-8"))
    dependents = []
    for entry in lock.get("package", []):
        groups = {"dependency": entry.get("dependencies", [])}
        for extra, items in entry.get("optional-dependencies", {}).items():
            groups[f"extra '{extra}'"] = items
        for group, items in entry.get("dev-dependencies", {}).items():
            groups[f"group '{group}'"] = items
        for reason, items in groups.items():
            if any(item.get("name") == package for item in items):
                dependents.append((entry["name"], reason))
    locked = any(entry["name"] == package for entry in lock.get("package", []))
    return locked, sorted(dependents)


def scan(root, package):
    """Everything found for one package, as plain data."""
    root = Path(root)
    code_files = []
    other_files = []
    mention = re.compile(rf"(?<![\w-]){re.escape(package)}(?![\w-])", re.IGNORECASE)
    for path in tracked_files(root):
        relative = path.relative_to(root).as_posix()
        if path.suffix == ".py":
            source = path.read_text(encoding="utf-8")
            uses = python_uses(source, package)
            if uses:
                lines = source.splitlines()
                code_files.append((relative, [(n, kind, lines[n - 1].strip()) for n, kind in uses]))
        elif path.suffix in TEXT_SUFFIXES and path.name != "pyproject.toml":
            try:
                text = path.read_text(encoding="utf-8")
            except UnicodeDecodeError:
                continue
            hits = [(n, line.strip()) for n, line in enumerate(text.splitlines(), 1) if mention.search(line)]
            if hits:
                other_files.append((relative, hits))
    return {
        "declared": declared_in_pyproject(root, package),
        "locked": locked_dependents(root, package),
        "code_files": code_files,
        "code_lines": sum(len(uses) for _, uses in code_files),
        "other_files": other_files,
    }


def report(root, package, heading="##"):
    found = scan(root, package)
    out = [f"{heading} {package}", ""]

    out += [f"{heading}# Declared", ""]
    for number, line in found["declared"]:
        out.append(f"- `pyproject.toml:{number}`  `{line}`")
    if not found["declared"]:
        out.append("- not named in `pyproject.toml`")
    if found["locked"] is None:
        out.append("- no `uv.lock` found")
    else:
        in_lock, dependents = found["locked"]
        out.append(f"- in `uv.lock`: {'yes' if in_lock else 'no'}")
        for name, reason in dependents:
            out.append(f"- required by locked package `{name}` ({reason})")
        if in_lock and not dependents:
            out.append("- no locked package requires it")
    out.append("")

    out += [f"{heading}# Python code: {found['code_lines']} lines in {len(found['code_files'])} files", ""]
    for relative, uses in found["code_files"]:
        out.append(f"**{relative}** ({len(uses)})")
        out.append("")
        out.append("```")
        for number, kind, text in uses:
            out.append(f"{number:>5}  {kind:<16}  {text[:110]}")
        out.append("```")
        out.append("")

    total_mentions = sum(len(hits) for _, hits in found["other_files"])
    out += [f"{heading}# Other files: {total_mentions} mentions in {len(found['other_files'])} files", ""]
    for relative, hits in found["other_files"]:
        numbers = ", ".join(str(n) for n, _ in hits[:12]) + (", ..." if len(hits) > 12 else "")
        out.append(f"- `{relative}` lines {numbers}")
    out.append("")
    return out, found


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("packages", nargs="+", help="import names, e.g. pandas pyarrow")
    parser.add_argument("--root", default=".", type=Path, help="source tree to read")
    parser.add_argument("--label", default="", help="text for the report title, e.g. a commit")
    args = parser.parse_args()

    root = args.root.resolve()
    title = "# Package use" + (f": {args.label}" if args.label else "")
    out = [title, ""]
    for package in args.packages:
        section, _ = report(root, package)
        out += section
    sys.stdout.write("\n".join(out).rstrip() + "\n")


if __name__ == "__main__":
    main()
