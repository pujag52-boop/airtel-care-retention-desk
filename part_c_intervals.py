# Part C – Task 4: Confidence Intervals and Error Rates
# Part C – Task 4, Step 4.1: Create Confidence Intervals and Error Rates Script

from pathlib import Path
import pandas as pd
import numpy as np
from scipy import stats

ROOT = Path("/content/airtel-care-retention-desk")
OUTPUTS = ROOT / "outputs"
OUTPUTS.mkdir(exist_ok=True)

tickets = pd.read_csv(ROOT / "data" / "clean" / "tickets.csv")

closed = tickets.loc[tickets["resolution_hours"].notna()].copy()
closed["resolution_hours"] = closed["resolution_hours"].astype(float)

metro_cities = ["Bengaluru", "Delhi", "Hyderabad", "Mumbai"]

# 95% confidence intervals for metro city means
ci_rows = []

for city in metro_cities:
    values = closed.loc[
        closed["city"] == city, "resolution_hours"
    ].to_numpy()

    n = len(values)
    mean = values.mean()
    sample_sd = values.std(ddof=1)
    critical_value = stats.t.ppf(0.975, df=n - 1)
    margin = critical_value * sample_sd / np.sqrt(n)

    ci_rows.append({
        "city": city,
        "n": n,
        "mean": mean,
        "ci_low": mean - margin,
        "ci_high": mean + margin
    })

confidence_intervals = pd.DataFrame(
    ci_rows,
    columns=["city", "n", "mean", "ci_low", "ci_high"]
)

confidence_intervals.to_csv(
    OUTPUTS / "confidence_intervals.csv",
    index=False
)

# Simulate Type I error and statistical power
population = closed["resolution_hours"].to_numpy()
population = population - population.mean()

scenarios = [
    (24, 40),
    (28, 40),
    (24, 160),
    (28, 160)
]

error_rows = []

for true_mean, sample_size in scenarios:
    rng = np.random.default_rng(11)
    shifted_population = population + true_mean

    critical_value = stats.t.ppf(
        0.975, df=sample_size - 1
    )

    rejected = 0

    for _ in range(2000):
        sample = rng.choice(
            shifted_population,
            size=sample_size,
            replace=True
        )

        statistic = (
            sample.mean() - 24
        ) / (
            sample.std(ddof=1) / np.sqrt(sample_size)
        )

        if abs(statistic) > critical_value:
            rejected += 1

    error_rows.append({
        "true_mean": true_mean,
        "sample_size": sample_size,
        "rejection_rate": rejected / 2000
    })

error_rates = pd.DataFrame(
    error_rows,
    columns=["true_mean", "sample_size", "rejection_rate"]
)

error_rates.to_csv(
    OUTPUTS / "error_rates.csv",
    index=False
)

print("PART C - TASK 4 COMPLETED")
print("\nCONFIDENCE INTERVALS:")
print(confidence_intervals.to_string(index=False))
print("\nERROR RATES:")
print(error_rates.to_string(index=False))
print("\nOUTPUT FILES:")
print("confidence_intervals.csv:", (OUTPUTS / "confidence_intervals.csv").exists())
print("error_rates.csv:", (OUTPUTS / "error_rates.csv").exists())
