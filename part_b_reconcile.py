# Numeric comparisons use absolute tolerance 0.01 + 1e-9 and rtol=0.
# The small epsilon handles floating-point representation differences near the 0.01 rounding boundary.

from pathlib import Path
import re
import time
import sqlite3

import pandas as pd
import numpy as np
import duckdb

ROOT = Path(__file__).resolve().parent
DATA = ROOT / "data" / "clean"
OUTPUTS = ROOT / "outputs"
OUTPUTS.mkdir(exist_ok=True)

# Load clean project data
subscribers = pd.read_csv(DATA / "subscribers.csv")
plans = pd.read_csv(ROOT / "data" / "plans.csv")
tickets = pd.read_csv(DATA / "tickets.csv")
usage = pd.read_csv(DATA / "monthly_usage.csv")

# Read all named SQL queries
sql_text = (ROOT / "queries.sql").read_text(encoding="utf-8")
parts = re.split(r"^-- name: (\w+)\s*$", sql_text, flags=re.MULTILINE)
queries = {
    parts[i]: parts[i + 1].strip().rstrip(";")
    for i in range(1, len(parts), 2)
}

DB_PATH = ROOT / "data" / "care.db"

def sqlite_result(query):
    with sqlite3.connect(DB_PATH) as conn:
        return pd.read_sql_query(query, conn)

def pandas_q02():
    merged = subscribers.merge(plans[["plan_id"]], on="plan_id")
    result = merged.groupby("plan_id").agg(
        subscribers=("subscriber_id", "count"),
        avg_charges_inr=("monthly_charges_inr", "mean"),
        churn_rate_pct=("churned", "mean")
    ).reset_index()
    result["avg_charges_inr"] = result["avg_charges_inr"].round(2)
    result["churn_rate_pct"] = (result["churn_rate_pct"] * 100).round(2)
    return result.sort_values("plan_id").reset_index(drop=True)

def pandas_q03():
    merged = plans.merge(subscribers, on="plan_id", how="left")
    result = merged.groupby(["plan_id", "plan_name"], as_index=False).agg(
        subscribers=("subscriber_id", "count")
    )
    return result.sort_values("plan_id").reset_index(drop=True)

def pandas_q05():
    billing = set(tickets.loc[tickets["category"] == "billing", "subscriber_id"].dropna().unique())
    router = set(tickets.loc[tickets["category"] == "router", "subscriber_id"].dropna().unique())
    return pd.DataFrame([{
        "n_union_all": len(billing) + len(router),
        "n_union": len(billing | router),
        "n_intersect": len(billing & router),
        "n_billing_only": len(billing - router)
    }])

def pandas_q07():
    df = subscribers[["city", "subscriber_id", "monthly_charges_inr"]].copy()
    df["row_num"] = df.groupby("city")["monthly_charges_inr"].rank(
        method="first", ascending=False
    )
    df["rnk"] = df.groupby("city")["monthly_charges_inr"].rank(
        method="min", ascending=False
    )
    df["dense_rnk"] = df.groupby("city")["monthly_charges_inr"].rank(
        method="dense", ascending=False
    )
    df["city_avg_charges_inr"] = df.groupby("city")["monthly_charges_inr"].transform("mean")

    df = df[df["row_num"] <= 3].copy()
    df["row_num"] = df["row_num"].astype(int)
    df["rnk"] = df["rnk"].astype(int)
    df["dense_rnk"] = df["dense_rnk"].astype(int)
    df["city_avg_charges_inr"] = df["city_avg_charges_inr"].round(2)

    return df.sort_values(["city", "row_num"]).reset_index(drop=True)

def pandas_q08():
    df = usage.sort_values(["subscriber_id", "month"]).copy()
    grouped = df.groupby("subscriber_id")["data_gb"]
    df["previous_month_gb"] = grouped.shift(1)
    df["usage_3m_avg_gb"] = grouped.transform(
        lambda s: s.rolling(3, min_periods=1).mean()
    )

    result = df[df["month"] == "2026-10"].copy()
    result["usage_change_pct"] = (
        (result["data_gb"] - result["previous_month_gb"])
        * 100.0 / result["previous_month_gb"].replace(0, np.nan)
    )

    result = result.rename(columns={
        "data_gb": "usage_oct_gb",
        "previous_month_gb": "usage_sep_gb"
    })

    cols = [
        "subscriber_id", "usage_oct_gb", "usage_sep_gb",
        "usage_change_pct", "usage_3m_avg_gb"
    ]
    result = result[cols]
    numeric = cols[1:]
    result[numeric] = result[numeric].round(2)
    return result.sort_values("subscriber_id").reset_index(drop=True)

pandas_functions = {
    "q02_plan_summary": pandas_q02,
    "q03_plan_leftjoin": pandas_q03,
    "q05_set_operations": pandas_q05,
    "q07_top_per_city": pandas_q07,
    "q08_usage_trend": pandas_q08
}

def frames_match(left, right):
    if list(left.columns) != list(right.columns):
        return False
    if len(left) != len(right):
        return False

    left = left.reset_index(drop=True)
    right = right.reset_index(drop=True)

    for col in left.columns:
        if (
            pd.api.types.is_numeric_dtype(left[col])
            and pd.api.types.is_numeric_dtype(right[col])
        ):
            if not np.allclose(
                left[col].to_numpy(dtype=float),
                right[col].to_numpy(dtype=float),
                atol=0.01 + 1e-9,
                rtol=0,
                equal_nan=True
            ):
                return False
        else:
            a = left[col].fillna("<NULL>").astype(str)
            b = right[col].fillna("<NULL>").astype(str)
            if not a.equals(b):
                return False
    return True

# SQLite connection and DuckDB table registration
duck = duckdb.connect()
duck.register("subscribers", subscribers)
duck.register("monthly_usage", usage)

# Reconciliation: five pandas comparisons
reconciliation = []

for name, pandas_function in pandas_functions.items():
    sql_df = pd.read_csv(OUTPUTS / f"sql_{name}.csv")
    other_df = pandas_function()

    reconciliation.append({
        "query": name,
        "engine": "pandas",
        "rows_sql": len(sql_df),
        "rows_other": len(other_df),
        "match": frames_match(sql_df, other_df)
    })

# Sixth comparison: q07 with DuckDB
duck_q07 = duck.execute(queries["q07_top_per_city"]).df()
sql_q07 = pd.read_csv(OUTPUTS / "sql_q07_top_per_city.csv")

reconciliation.append({
    "query": "q07_top_per_city",
    "engine": "duckdb",
    "rows_sql": len(sql_q07),
    "rows_other": len(duck_q07),
    "match": frames_match(sql_q07, duck_q07)
})

reconciliation_df = pd.DataFrame(
    reconciliation,
    columns=["query", "engine", "rows_sql", "rows_other", "match"]
)
reconciliation_df.to_csv(
    OUTPUTS / "sql_pandas_reconciliation.csv", index=False
)

# q01 without LIMIT/OFFSET: count all matching rows
q01_unpaged = re.sub(
    r"\s+LIMIT\s+\d+\s+OFFSET\s+\d+\s*;?\s*$",
    "",
    queries["q01_filter"],
    flags=re.IGNORECASE
)
with sqlite3.connect(DB_PATH) as conn:
    unpaged_count = conn.execute(
        f"SELECT COUNT(*) FROM ({q01_unpaged})"
    ).fetchone()[0]

(OUTPUTS / "q01_unpaged_rows.txt").write_text(
    f"{unpaged_count}\n", encoding="utf-8"
)

# Execution-time comparison for q07 and q08
engine_times = []

for query_name in ["q07_top_per_city", "q08_usage_trend"]:

    # SQLite timing
    start = time.perf_counter()
    with sqlite3.connect(DB_PATH) as conn:
        conn.execute(queries[query_name]).fetchall()
    elapsed = time.perf_counter() - start

    engine_times.append({
        "engine": "sqlite",
        "query": query_name,
        "seconds": elapsed
    })

    # Pandas timing
    start = time.perf_counter()
    pandas_functions[query_name]()
    elapsed = time.perf_counter() - start

    engine_times.append({
        "engine": "pandas",
        "query": query_name,
        "seconds": elapsed
    })

    # DuckDB timing
    start = time.perf_counter()
    duck.execute(queries[query_name]).fetchall()
    elapsed = time.perf_counter() - start

    engine_times.append({
        "engine": "duckdb",
        "query": query_name,
        "seconds": elapsed
    })

engine_df = pd.DataFrame(
    engine_times, columns=["engine", "query", "seconds"]
)
engine_df.to_csv(OUTPUTS / "engine_comparison.csv", index=False)

duck.close()

print("PART B RECONCILIATION COMPLETED")
print("\nRECONCILIATION RESULTS:")
print(reconciliation_df.to_string(index=False))
print("\nQ01 UNPAGED ROW COUNT:", unpaged_count)
print("\nENGINE COMPARISON:")
print(engine_df.to_string(index=False))
print("\nOUTPUT FILES:")
for name in [
    "sql_pandas_reconciliation.csv",
    "q01_unpaged_rows.txt",
    "engine_comparison.csv"
]:
    print(name, ":", (OUTPUTS / name).exists())
