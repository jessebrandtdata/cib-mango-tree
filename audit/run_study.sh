#!/usr/bin/env bash
# Regenerate audit/STUDY.md: how the "before" tree uses pandas and pyarrow, what
# they weigh, and whether the "after" tree does the same work without them.
#
#   audit/run_study.sh [before-ref] [after-ref] [more refs for the static table...]
#
# Defaults: upstream/main, build/drop-pyarrow. Needs git and uv. Each of the two
# trees gets its own checkout and environment under $STUDY_WORK (default: a new
# temp directory, removed at the end), so the working tree is left alone.
#
# STUDY_BUNDLE=1 also builds the packaged app from both trees with PyInstaller
# and measures it. That is the download-size number; it needs about 4 GB of
# free disk and whatever the build needs on this OS.
set -euo pipefail

before_ref=${1:-upstream/main}
after_ref=${2:-build/drop-pyarrow}
shift $(( $# > 2 ? 2 : $# ))
extra_refs=("$@")

here=$(cd "$(dirname "$0")" && pwd)
repo=$(git -C "$here" rev-parse --show-toplevel)
work=${STUDY_WORK:-$(mktemp -d)}
data="$here/data"
packages=pandas,pyarrow
mkdir -p "$work" "$data"

# Non-test Python files the two trees differ in: line coverage is recorded there.
changed=$(git -C "$repo" diff --name-only --diff-filter=AM "$before_ref" "$after_ref" -- 'src/*.py' \
  | grep -v '/test_' | paste -sd, -)

for side in before after; do
  ref_var="${side}_ref"
  ref=${!ref_var}
  tree="$work/$side"
  echo "== $side: $ref"
  git -C "$repo" worktree add --quiet --detach "$tree" "$ref"
  (cd "$tree" && uv sync --locked --no-install-project --quiet)
  python="$tree/.venv/bin/python"

  "$python" "$here/measure_sizes.py" installed > "$data/$side-installed.json"

  trace=(env TRACE_ROOT="$tree" TRACE_PACKAGES="$packages" TRACE_LINE_FILES="$changed"
         PYTHONPATH="$here" QT_QPA_PLATFORM=offscreen)

  set +e
  (cd "$tree" && "${trace[@]}" TRACE_OUT="$data/$side-tests.json" \
     "$python" -m pytest -q -p trace_package_objects -p no:cacheprovider) > "$work/$side-tests.log" 2>&1
  tests_exit=$?
  set -e
  tests_summary=$(tail -1 "$work/$side-tests.log")
  echo "   tests: $tests_summary"

  (cd "$tree" && "${trace[@]}" TRACE_OUT="$data/$side-demo.json" "$python" -c "
import trace_package_objects, runpy, sys
sys.argv = ['run_demo.py', '$tree', '$work/$side-demo']
runpy.run_path('$here/run_demo.py', run_name='__main__')") > "$work/$side-demo.log" 2>&1
  cp "$work/$side-demo/tables.json" "$data/$side-demo-tables.json"

  if [ "${STUDY_BUNDLE:-0}" = 1 ]; then
    (cd "$tree" && "$tree/.venv/bin/pyinstaller" --noconfirm --distpath "$work/$side-dist" \
       --workpath "$work/$side-build" pyinstaller.spec) > "$work/$side-bundle.log" 2>&1
    "$python" "$here/measure_sizes.py" bundle "$work/$side-dist/CIBMangoTree" > "$data/$side-bundle.json"
    rm -r "$work/$side-dist" "$work/$side-build"
  fi

  "$python" - "$data/$side-run.json" "$ref" "$(git -C "$repo" rev-parse --short "$ref")" \
      "$tests_exit" "$tests_summary" <<'EOF'
import importlib.util, json, platform, sys
out, ref, commit, tests_exit, tests_summary = sys.argv[1:6]
json.dump(
    {
        "ref": ref,
        "commit": commit,
        "tests_exit": int(tests_exit),
        "tests_summary": tests_summary,
        "importable": {p: importlib.util.find_spec(p) is not None for p in ("pandas", "pyarrow", "polars")},
        "python": platform.python_version(),
        "platform": f"{platform.system()} {platform.machine()}",
    },
    open(out, "w"),
)
EOF
  git -C "$repo" worktree remove --force "$tree"
done

# -P values are YAML scalars: quote each ref so one like the short SHA 12e4567 stays a string.
yaml_quote() { local value=${1//\'/\'\'}; printf "'%s'" "$value"; }
also_refs="${extra_refs[*]+${extra_refs[*]}}"
python3 "$here/vendor/miniqmd.py" render "$here/STUDY.qmd" -o "$here/STUDY.md" --strict \
  -P "before:$(yaml_quote "$before_ref")" -P "after:$(yaml_quote "$after_ref")" \
  ${also_refs:+-P "also:$(yaml_quote "$also_refs")"}
[ -n "${STUDY_WORK:-}" ] || rm -r "$work"
echo "wrote $here/STUDY.md"
