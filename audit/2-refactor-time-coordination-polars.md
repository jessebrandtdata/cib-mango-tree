# Package use: refactor/time-coordination-polars at 5a793c9

## pandas

### Declared

- not named in `pyproject.toml`
- in `uv.lock`: no

### Python code: 0 lines in 0 files

### Other files: 0 mentions in 0 files


## pyarrow

### Declared

- `pyproject.toml:17`  `"pyarrow>=17.0.0",`
- in `uv.lock`: yes
- required by locked package `cibmangotree` (dependency)
- required by locked package `pyarrow-stubs` (dependency)

### Python code: 15 lines in 3 files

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

**src/cibmangotree/app/utils.py** (2)

```
    1  import            import pyarrow.parquet as pq
    5  use               with pq.ParquetFile(filename) as pf:
```

**src/cibmangotree/storage/__init__.py** (4)

```
   10  import            import pyarrow.parquet as pq
  305  use               with pq.ParquetFile(input_path) as reader:
  319  use               with pq.ParquetFile(input_path) as reader:
  323  bridge            if (df := pl.from_arrow(batch)) is not None
```

### Other files: 4 mentions in 3 files

- `docs/guides/design-philosophy/core-domain.md` lines 61
- `docs/guides/get-started/installation.md` lines 157, 159
- `docs/guides/get-started/overview.md` lines 19
