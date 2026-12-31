import polars as pl


def parquet_row_count(filename: str) -> int:
    return pl.scan_parquet(filename).select(pl.len()).collect().item()
