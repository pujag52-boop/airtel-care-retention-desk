
from pathlib import Path
import pandas as pd
import numpy as np

ROOT = Path(__file__).resolve().parent
OUTPUTS = ROOT / "outputs"
OUTPUTS.mkdir(exist_ok=True)

# Load Part A clean tickets
tickets = pd.read_csv(ROOT / "data" / "clean" / "tickets.csv")

# Keep closed tickets only
df = tickets.loc[tickets["resolution_hours"].notna()].copy()
values = df["resolution_hours"].astype(float)

# Descriptive statistics
mean_value = values.mean()
median_value = values.median()
std_sample = values.std(ddof=1)
std_population = values.std(ddof=0)
q1 = values.quantile(0.25)
q3 = values.quantile(0.75)
skew_value = values.skew()

descriptives = pd.DataFrame([
    ("n", len(values)),
    ("mean", mean_value),
    ("median", median_value),
    ("std_sample", std_sample),
    ("std_population", std_population),
    ("skew", skew_value),
    ("q1", q1),
    ("q3", q3)
], columns=["metric", "value"])

descriptives.to_csv(
    OUTPUTS / "descriptives.csv", index=False
)

# IQR outlier counts
iqr = q3 - q1
outlier_results = []

for k in [1.0, 1.5, 3.0]:
    upper_fence = q3 + k * iqr
    count = int((values > upper_fence).sum())

    outlier_results.append({
        "method": "IQR",
        "parameter": k,
        "count": count
    })

# Z-score using population standard deviation
z_scores = (values - mean_value) / std_population
z_count = int((z_scores.abs() > 3).sum())

outlier_results.append({
    "method": "z_score",
    "parameter": 3,
    "count": z_count
})

outliers = pd.DataFrame(
    outlier_results,
    columns=["method", "parameter", "count"]
)

outliers.to_csv(
    OUTPUTS / "outliers.csv", index=False
)

# Display results
print("PART C - TASK 1 COMPLETED")
print("\nCLOSED TICKETS:", len(df))

print("\nDESCRIPTIVE STATISTICS:")
print(descriptives.to_string(index=False))

print("\nOUTLIER COUNTS:")
print(outliers.to_string(index=False))

print("\nOUTPUT FILES:")
print("descriptives.csv:", (OUTPUTS / "descriptives.csv").exists())
print("outliers.csv:", (OUTPUTS / "outliers.csv").exists())
