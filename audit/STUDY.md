# pandas and pyarrow in CIB Mango Tree: use, weight, and a version without them

Generated 2026-12-19 by `audit/run_study.sh`. Every number and listing below comes from the
scripts in this folder; the last section says how to regenerate it.

| | Ref | Commit | Python | Platform |
| --- | --- | --- | --- | --- |
| Before | `upstream/main` | `105459c` | 3.12.10 | Linux x86_64 |
| After | `build/drop-pyarrow` | `0b43c8c` | 3.12.10 | Linux x86_64 |

The After version as a diff against upstream: https://github.com/civictechdc/cib-mango-tree/compare/main...jessebrandtdata:cib-mango-tree:build/drop-pyarrow

## 1. What the project declares

`pyproject.toml`, Before to After:

```diff
-    "pyarrow>=17.0.0",
-    "pandas>=2.2",
-    "pyarrow-stubs>=17.13",
```

- Locked packages in Before that require `pandas`: `cibmangotree`
- Locked packages in Before that require `pyarrow`: `cibmangotree`, `pyarrow-stubs`

## 2. What they weigh

1 MB = 1,048,576 bytes. "Zipped" is the size after zip (deflate) compression, which is what a download costs.

### Installed in the environment

Distributions installed for Before and not for After (`uv sync --locked` in each):

| Distribution | Version | Installed MB | Zipped MB |
| --- | --- | ---: | ---: |
| pyarrow | 25.0.0 | 149.8 | 47.7 |
| pandas | 3.1.0 | 41.4 | 11.2 |
| pyarrow-stubs | 20.0.0.20260625 | 1.2 | 0.2 |
| **Total** | | **192.5** | **59.1** |

Distributions installed for After and not for Before: none.

All installed distributions: 1,165.8 MB before, 973.3 MB after.

### In the packaged app

`pyinstaller pyinstaller.spec` on each version (Linux x86_64). Other platforms were not built.

| | Before MB | After MB | Saved MB |
| --- | ---: | ---: | ---: |
| Unpacked | 1,166.3 | 998.1 | 168.2 |
| Zipped with `zip -r` (how `build_gui.yml` zips the Linux app) | 611.9 | 515.2 | 96.6 |
| Zipped with `zip -r -y` (symlinks kept as links) | 415.0 | 358.4 | 56.6 |

The app contains 117 symlinks before and 107 after. `zip -r` without `-y` stores a full copy of each link's target,
so that row counts those files twice; the other rows count them once.

Entries of the app's `_internal` folder that shrank or disappeared (1 MB or more):

| Entry | Before MB | After MB |
| --- | ---: | ---: |
| `pyarrow` | 147.0 | absent |
| `pandas` | 17.7 | absent |

## 3. Where the code names them

From `find_package_use.py`: imports, uses of imported names, and calls that load a package
without importing it (`to_pandas()`, `from_pandas()`, `to_arrow()`, `from_arrow()`, `use_pyarrow=`).

| Version | Commit | pandas | pyarrow |
| --- | --- | --- | --- |
| `upstream/main` | `105459c` | 16 lines in 5 files | 19 lines in 6 files |
| `refactor/time-coordination-polars` | `26eeef1` | 0 | 15 lines in 3 files |
| `refactor/parquet-io-polars` | `a92b80e` | 16 lines in 5 files | 4 lines in 3 files |
| `build/drop-pyarrow` | `0b43c8c` | 0 | 0 |

<details><summary>Every line, Before (<code>upstream/main</code>)</summary>

#### pandas

##### Declared

- `pyproject.toml:25`  `"pandas>=2.2",`
- in `uv.lock`: yes
- required by locked package `cibmangotree` (dependency)

##### Python code: 16 lines in 5 files

**src/cibmangotree/analyzers/time_coordination/test_analysis.py** (4)

```
    6  import            import pandas as pd
   72  use               df = pd.DataFrame(
  138  use               df = pd.DataFrame(
  141  use               "timestamp": pd.to_datetime(["2024-01-01 00:00:00", "2024-01-01 00:01:00"]),
```

**src/cibmangotree/analyzers/time_coordination/time_coordination_base/analysis.py** (8)

```
   17  import            import pandas as pd
   43  use               df: pd.DataFrame
   50  use               df: pd.DataFrame,
   62  use               if pd.api.types.is_datetime64_any_dtype(series):
   65  use               pd.to_datetime(series, utc=True)
  103  use               raw = pd.read_csv(csv_name)
  108  use               if pd.api.types.is_datetime64_any_dtype(series):
  110  use               pd.to_datetime(series, utc=True)
```

**src/cibmangotree/analyzers/time_coordination/time_coordination_base/main.py** (2)

```
   82  bridge            pdf = df_in.select([COL_USER_ID, COL_TIMESTAMP, COL_MESSAGE_TEXT]).to_pandas()
   94  bridge            posts = pl.from_pandas(
```

**src/cibmangotree/gui/dashboards/time_coordination/compare_page.py** (1)

```
   81  bridge            posts = pl.read_parquet(posts_path).to_pandas()
```

**src/cibmangotree/gui/dashboards/time_coordination/dashboard.py** (1)

```
  143  bridge            posts_df = posts.to_pandas()
```

##### Other files: 0 mentions in 0 files


#### pyarrow

##### Declared

- `pyproject.toml:17`  `"pyarrow>=17.0.0",`
- in `uv.lock`: yes
- required by locked package `cibmangotree` (dependency)
- required by locked package `pyarrow-stubs` (dependency)

##### Python code: 19 lines in 6 files

**src/cibmangotree/analyzers/ngrams/ngrams_stats/main.py** (9)

```
    2  import            import pyarrow as pa
    3  import            import pyarrow.parquet as pq
  203  bridge            df_messages_schema = df_messages.to_arrow().schema
  204  bridge            df_message_ngrams_schema = df_message_ngrams.to_arrow().schema
  205  bridge            df_ngram_summary_schema = df_ngram_summary.to_arrow().schema
  210  use               with pq.ParquetWriter(
  212  use               schema=pa.schema(
  220  use               pa.field(COL_NGRAM_REPS_PER_USER, pa.int32()),
  248  bridge            writer.write_table(df_output.to_arrow())
```

**src/cibmangotree/analyzers/time_coordination/time_coordination_base/main.py** (2)

```
   82  bridge            pdf = df_in.select([COL_USER_ID, COL_TIMESTAMP, COL_MESSAGE_TEXT]).to_pandas()
   94  bridge            posts = pl.from_pandas(
```

**src/cibmangotree/app/utils.py** (2)

```
    1  import            import pyarrow.parquet as pq
    5  use               with pq.ParquetFile(filename) as pf:
```

**src/cibmangotree/gui/dashboards/time_coordination/compare_page.py** (1)

```
   81  bridge            posts = pl.read_parquet(posts_path).to_pandas()
```

**src/cibmangotree/gui/dashboards/time_coordination/dashboard.py** (1)

```
  143  bridge            posts_df = posts.to_pandas()
```

**src/cibmangotree/storage/__init__.py** (4)

```
   10  import            import pyarrow.parquet as pq
  305  use               with pq.ParquetFile(input_path) as reader:
  319  use               with pq.ParquetFile(input_path) as reader:
  323  bridge            if (df := pl.from_arrow(batch)) is not None
```

##### Other files: 4 mentions in 3 files

- `docs/guides/design-philosophy/core-domain.md` lines 61
- `docs/guides/get-started/installation.md` lines 157, 159
- `docs/guides/get-started/overview.md` lines 19

</details>

<details><summary>Every line, After (<code>build/drop-pyarrow</code>)</summary>

#### pandas

##### Declared

- not named in `pyproject.toml`
- in `uv.lock`: no

##### Python code: 0 lines in 0 files

##### Other files: 0 mentions in 0 files


#### pyarrow

##### Declared

- not named in `pyproject.toml`
- in `uv.lock`: no

##### Python code: 0 lines in 0 files

##### Other files: 1 mentions in 1 files

- `docs/guides/design-philosophy/core-domain.md` lines 61

</details>

## 4. Where their objects go while the code runs

`find_package_use.py` cannot list method calls on an object once it exists (`df.groupby(...)` names
no package). `trace_package_objects.py` covers that: it ran each version's test suite and `run_demo.py`
(the time-coordination analyzer on `assets/demo_data/demo_data.csv`) and recorded every project function
that had a pandas or pyarrow object as an argument, local or return value, and every project line that
called into either package.

| | Before | After |
| --- | --- | --- |
| Test suite | 318 passed, 6 skipped | 334 passed, 6 skipped |
| Project functions that ran | 1081 in 172 files | 1095 in 173 files |
| Functions that held or called into pandas | 20 in 5 files | 0 |
| Functions that held or called into pyarrow | 3 in 3 files | 0 |

### pandas: 15 non-test functions in 4 files (Before)

| File | Function | Objects present | Lines calling into it | In After |
| --- | --- | --- | --- | --- |
| `analyzers/time_coordination/time_coordination_base/analysis.py` | `<lambda>` | t: Timestamp | - | ran |
| `analyzers/time_coordination/time_coordination_base/analysis.py` | `_activity_matrix` | counts: Series; df: DataFrame; grouped: SeriesGroupBy ... | 373, 376, 378, 379, 380, 384, 385 | ran |
| `analyzers/time_coordination/time_coordination_base/analysis.py` | `_load_dataset` | <return value>: tuple of DataFrame; csv_df: DataFrame | - | ran |
| `analyzers/time_coordination/time_coordination_base/analysis.py` | `ado_window` | csv_df: DataFrame | 172, 173 | ran |
| `analyzers/time_coordination/time_coordination_base/analysis.py` | `content_for_user` | df: DataFrame; user_rows: DataFrame | 255, 257, 258 | ran |
| `analyzers/time_coordination/time_coordination_base/analysis.py` | `get_tvec` | df: DataFrame | 342, 344 | ran |
| `analyzers/time_coordination/time_coordination_base/analysis.py` | `overlapping_content_for_users` | df: DataFrame; rows0: DataFrame; rows1: DataFrame | 295, 296, 297, 298, 305, 306, 314, 315 | ran |
| `analyzers/time_coordination/time_coordination_base/analysis.py` | `prepare_dataframe` | csv_df: DataFrame; df: DataFrame; series: Series | 57, 58, 59, 62, 65, 66, 67, 78, 92, 93 | ran |
| `analyzers/time_coordination/time_coordination_base/analysis.py` | `read_csv` | <return value>: tuple of DataFrame; raw: DataFrame; series: Series | 103, 107, 108, 122 | ran |
| `analyzers/time_coordination/time_coordination_base/analysis.py` | `sliding_window` | csv_df: DataFrame; data: DataFrame | 217, 225, 226, 228, 229 | ran |
| `analyzers/time_coordination/time_coordination_base/analysis.py` | `time_overlap` | csv_df: DataFrame | - | ran |
| `analyzers/time_coordination/time_coordination_base/main.py` | `main` | pdf: DataFrame | 95 | ran |
| `gui/dashboards/time_coordination/compare_page.py` | `_load` | posts: DataFrame | - | ran |
| `gui/dashboards/time_coordination/compare_page.py` | `render_content` | posts: DataFrame | 82, 85 | ran |
| `gui/dashboards/time_coordination/dashboard.py` | `render_content` | posts_df: DataFrame | 144, 148 | ran |

- Files above that After changes: 4 of 4.
- Test functions that held or called into pandas: 5.

### pyarrow: 2 non-test functions in 2 files (Before)

| File | Function | Objects present | Lines calling into it | In After |
| --- | --- | --- | --- | --- |
| `analyzers/ngrams/ngrams_stats/main.py` | `main` | df_message_ngrams_schema: Schema; df_messages_schema: Schema; df_ngram_summary_schema: Schema ... | 210, 248 | ran |
| `storage/__init__.py` | `_export_output` | reader: ParquetFile | 305 | ran |

- Files above that After changes: 2 of 2.
- Test functions that held or called into pyarrow: 1.

## 5. Does After do the same work

- Importable in After's environment: pandas no, pyarrow no, polars yes.
- Test suite, Before: 318 passed, 6 skipped (exit 0).
- Test suite, After: 334 passed, 6 skipped (exit 0).

### Analyzer results on the demo data

`run_demo.py` on each version. "Exact" compares rows as written; "normalized" compares them sorted,
with numbers rounded to 12 significant digits.

| Table | Rows before | Rows after | Exact | Normalized |
| --- | ---: | ---: | --- | --- |
| ado_window win_size=2 t_step=300 min_posts=1: edges | 13 | 13 | same | same |
| ado_window win_size=2 t_step=300 min_posts=1: posts | 143 | 143 | same | same |
| content_for_user: 5 users | 98 | 98 | same | same |
| get_tvec: 5 users x 2 steps | 10 | 10 | same | same |
| overlapping_content_for_users: 15 pairs x 3 windows | 123 | 123 | same | same |
| read_csv: absolute and relative times | 143 | 143 | same | same |
| sliding_window win_size=2 t_step=300 min_posts=1: edges | 12 | 12 | same | same |
| sliding_window win_size=2 t_step=300 min_posts=1: posts | 143 | 143 | same | same |
| time_overlap win_size=2 t_step=300 min_posts=1: edges | 94 | 94 | same | same |
| time_overlap win_size=2 t_step=300 min_posts=1: posts | 143 | 143 | same | same |
| time_overlap win_size=2 t_step=300 min_posts=20: edges | 1 | 1 | same | same |
| time_overlap win_size=2 t_step=300 min_posts=20: posts | 143 | 143 | same | same |

### Lines After changes, and whether anything ran them

Non-test Python files that differ between the two versions. A line counts as run if the test suite or
`run_demo.py` executed it on After.

| File | Changed executable lines | Run | Not run |
| --- | ---: | ---: | ---: |
| `analyzers/ngrams/ngrams_stats/main.py` | 21 | 19 | 2 |
| `analyzers/time_coordination/time_coordination_base/analysis.py` | 49 | 48 | 1 |
| `analyzers/time_coordination/time_coordination_base/main.py` | 4 | 4 | 0 |
| `app/utils.py` | 3 | 3 | 0 |
| `gui/dashboards/time_coordination/compare_page.py` | 2 | 2 | 0 |
| `gui/dashboards/time_coordination/dashboard.py` | 1 | 1 | 0 |
| `storage/__init__.py` | 15 | 15 | 0 |

Changed lines nothing ran:

```
analyzers/ngrams/ngrams_stats/main.py:242  df_output = df_output.filter(predicate)
analyzers/ngrams/ngrams_stats/main.py:244  df_output = df_output.select(with_columns)
analyzers/time_coordination/time_coordination_base/analysis.py:114  abs_times = _unix_seconds(series)
```

## 6. What these checks cannot see

- Code outside this repository that calls these functions with pandas or pyarrow objects.
- Code paths that neither the test suite nor `run_demo.py` reaches. The tracer only sees what runs.
- The app driven by hand in its real window.
- Other operating systems: everything above ran on the platform named at the top.
- An import built from a computed string, and objects created and dropped within one statement by
  package code that is not written in Python.

## 7. Regenerating this document

```bash
STUDY_BUNDLE=1 audit/run_study.sh upstream/main build/drop-pyarrow refactor/time-coordination-polars refactor/parquet-io-polars
```

| File | What it does |
| --- | --- |
| `find_package_use.py` | Lists where a version of the code names a package (section 3). |
| `trace_package_objects.py` | Records where a package's objects are present at run time (section 4). |
| `run_demo.py` | Runs the analyzer on the demo data and fingerprints the results (section 5). |
| `measure_sizes.py` | Measures installed distributions and the packaged app (section 2). |
| `run_study.sh` | Runs all of the above on both versions. |
| `STUDY.qmd` | This document's source: the prose, and where each number goes. |
| `study_data.py` | Computes those numbers and listings from `data/` and the versions themselves. |
| `vendor/miniqmd.py` | Renders `STUDY.qmd` to this file without Jupyter. `quarto render STUDY.qmd --to gfm` also works. |
