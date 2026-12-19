# Package use: refactor/parquet-io-polars at 5e4885b

## pandas

### Declared

- `pyproject.toml:25`  `"pandas>=2.2",`
- in `uv.lock`: yes
- required by locked package `cibmangotree` (dependency)

### Python code: 16 lines in 5 files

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

### Other files: 0 mentions in 0 files


## pyarrow

### Declared

- `pyproject.toml:17`  `"pyarrow>=17.0.0",`
- in `uv.lock`: yes
- required by locked package `cibmangotree` (dependency)
- required by locked package `pyarrow-stubs` (dependency)

### Python code: 4 lines in 3 files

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

### Other files: 4 mentions in 3 files

- `docs/guides/design-philosophy/core-domain.md` lines 61
- `docs/guides/get-started/installation.md` lines 157, 159
- `docs/guides/get-started/overview.md` lines 19
