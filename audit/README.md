# pandas and pyarrow use

Evidence for removing the `pandas` and `pyarrow` dependencies. This branch is
not meant to be merged; it holds the script and its output.

    python audit/find_package_use.py --root <tree> --label <name> pandas pyarrow

`find_package_use.py` is standard library only. Its docstring says what it
finds and what it cannot.

Python lines that import, use or bridge into each package:

| Tree | pandas | pyarrow | Report |
| --- | --- | --- | --- |
| upstream `main` at 105459c | 16 lines, 5 files | 19 lines, 6 files | [1-upstream-main.md](1-upstream-main.md) |
| `refactor/time-coordination-polars` at 5a793c9 | 0 | 15 lines, 3 files | [2-refactor-time-coordination-polars.md](2-refactor-time-coordination-polars.md) |
| `refactor/parquet-io-polars` at 5e4885b | 16 lines, 5 files | 4 lines, 3 files | [3-refactor-parquet-io-polars.md](3-refactor-parquet-io-polars.md) |
| `build/drop-pyarrow` at cf3c9c8 (both, plus the dependency removal) | 0 | 0 | [4-build-drop-pyarrow.md](4-build-drop-pyarrow.md) |

The 4 pyarrow lines left by `refactor/parquet-io-polars` are the
`to_pandas()` / `from_pandas()` calls in the time-coordination analyzer and
dashboards: polars needs pyarrow to convert to and from pandas. That is why
pyarrow can only be dropped once both refactors are in.

No locked package other than the project itself (and `pyarrow-stubs`) requires
either one.

One mention remains after the removal: `docs/guides/design-philosophy/core-domain.md`
line 61, inside a pasted listing of the storage module that was already out of
date on `main`.
