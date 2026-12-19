"""Run the time-coordination analyzer on the repo's demo data and fingerprint the results.

Usage: python run_demo.py <repo-root> <out-dir>

It runs the same way against a tree that uses pandas and one that does not:
frames are only touched through operations pandas and polars share. Each
output table is fingerprinted twice in `<out-dir>/tables.json`:

- exact       the rows as written, in order;
- normalized  the rows sorted, with numbers rounded to 12 significant digits.

Two trees that agree on `normalized` but not on `exact` produce the same rows
in a different order, or differ only past the 12th digit.
"""

import hashlib
import json
import os
import sys

import polars as pl

repo, out_root = sys.argv[1], sys.argv[2]
sys.path.insert(0, os.path.join(repo, "src"))

from cibmangotree.analyzers.time_coordination.time_coordination_base import (  # noqa: E402
    analysis,
)
from cibmangotree.analyzers.time_coordination.time_coordination_base.interface import (  # noqa: E402
    OUTPUT_EDGES,
    OUTPUT_POSTS,
    PARAM_METHOD,
    PARAM_MIN_POSTS,
    PARAM_T_STEP,
    PARAM_WIN_SIZE,
)
from cibmangotree.analyzers.time_coordination.time_coordination_base.main import (  # noqa: E402
    main,
)
from cibmangotree.testing import context as testing_context  # noqa: E402

COLS = ["user_id", "timestamp", "message_text"]
# (method, win_size, t_step, min_posts). The last row is the analyzer's defaults.
RUNS = [
    ("sliding_window", 2, 300, 1),
    ("ado_window", 2, 300, 1),
    ("time_overlap", 2, 300, 1),
    ("time_overlap", 2, 300, 20),
]


def _plain(value):
    if isinstance(value, float):
        return float(f"{value:.12g}")
    if isinstance(value, (int, str, bool)) or value is None:
        return value
    return str(value)


def fingerprint(rows):
    """Row count and two digests of a list of rows (each a list of values)."""
    as_written = [[v if isinstance(v, (int, float, str, bool, type(None))) else str(v) for v in row] for row in rows]
    rounded = sorted(json.dumps([_plain(v) for v in row]) for row in rows)
    return {
        "rows": len(rows),
        "exact": hashlib.sha256(json.dumps(as_written).encode()).hexdigest()[:16],
        "normalized": hashlib.sha256(json.dumps(rounded).encode()).hexdigest()[:16],
    }


os.makedirs(out_root, exist_ok=True)
demo = pl.read_csv(os.path.join(repo, "assets/demo_data/demo_data.csv"))
demo.columns = COLS
tables = {}

# The analyzer as the app runs it: parquet in, posts and edges parquet out.
input_path = os.path.join(out_root, "input.parquet")
demo.write_parquet(input_path)
for method, win_size, t_step, min_posts in RUNS:
    tag = f"{method} win_size={win_size} t_step={t_step} min_posts={min_posts}"
    run_dir = os.path.join(out_root, tag.replace(" ", "_"))
    os.makedirs(os.path.join(run_dir, "tmp"), exist_ok=True)
    context = testing_context.TestPrimaryAnalyzerContext(
        temp_dir=os.path.join(run_dir, "tmp"),
        input_parquet_path=input_path,
        param_values={
            PARAM_METHOD: method,
            PARAM_WIN_SIZE: win_size,
            PARAM_T_STEP: t_step,
            PARAM_MIN_POSTS: min_posts,
        },
        output_parquet_root_path=run_dir,
    )
    main(context)
    for name in (OUTPUT_POSTS, OUTPUT_EDGES):
        table = pl.read_parquet(context.output_path(name))
        tables[f"{tag}: {name}"] = fingerprint([list(row) for row in table.rows()])

# The helper functions the Compare dashboard calls, through the CSV path.
csv_path = os.path.join(out_root, "demo.csv")
demo.write_csv(csv_path)
csv_df, abs_times = analysis.read_csv(csv_path, "timestamp", "user_id", "message_text")
users = sorted({str(u) for u in csv_df["user_id"]})
tables["read_csv: absolute and relative times"] = fingerprint(
    [[float(a), float(r)] for a, r in zip(abs_times, csv_df["rel_timestamp"])]
)
rows = []
for i in range(4):
    for j in range(i + 1, 6):
        for dt in (60, 600, 7200):
            items = analysis.overlapping_content_for_users(
                users[i], users[j], csv_df, "user_id", "message_text", "timestamp", dt
            )
            rows += [[users[i], users[j], dt, str(u), str(c), str(s)[:19]] for u, c, s in items]
tables["overlapping_content_for_users: 15 pairs x 3 windows"] = fingerprint(rows)
rows = []
for user in users[:5]:
    for t_step in (1, 60):
        tvec, n = analysis.get_tvec(user, csv_df, "user_id", t_step=t_step)
        rows.append([user, t_step, int(n), json.dumps([float(x) for x in tvec])])
tables["get_tvec: 5 users x 2 steps"] = fingerprint(rows)
rows = []
for user in users[:5]:
    content, times = analysis.content_for_user(user, csv_df, "user_id", "message_text", "timestamp")
    rows += [[user, str(c), str(t)[:19]] for c, t in zip(content, times)]
tables["content_for_user: 5 users"] = fingerprint(rows)

with open(os.path.join(out_root, "tables.json"), "w", encoding="utf-8") as handle:
    json.dump(tables, handle, sort_keys=True)
print("tables:", len(tables))
