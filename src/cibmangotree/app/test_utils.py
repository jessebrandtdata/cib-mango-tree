import polars as pl

from cibmangotree.app.utils import parquet_row_count


def test_parquet_row_count_counts_rows_across_row_groups(tmp_path):
    path = tmp_path / "rows.parquet"
    pl.DataFrame({"n": list(range(2500))}).write_parquet(path, row_group_size=1000)
    assert parquet_row_count(str(path)) == 2500


def test_parquet_row_count_of_empty_file(tmp_path):
    path = tmp_path / "empty.parquet"
    pl.DataFrame({"n": []}, schema={"n": pl.Int64}).write_parquet(path)
    assert parquet_row_count(str(path)) == 0
