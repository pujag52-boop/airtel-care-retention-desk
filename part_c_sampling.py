# Part C – Task 2: Sampling Methods and Central Limit Theorem

from pathlib import Path
import pandas as pd
import numpy as np

ROOT = Path("/content/airtel-care-retention-desk")
OUTPUTS = ROOT / "outputs"
OUTPUTS.mkdir(exist_ok=True)

tickets = pd.read_csv(ROOT / "data" / "clean" / "tickets.csv")
df = tickets.loc[tickets["resolution_hours"].notna()].copy()

values = df["resolution_hours"].astype(float)
population_mean = values.mean()

# Three sampling methods
srs = df.sample(400, random_state=7)

stratified = df.groupby(
    "city", group_keys=False
).sample(frac=400 / len(df), random_state=7)

convenience = df.sort_values(
    ["city", "ticket_id"]
).head(400)

def sampling_metrics(sample):
    mean_error = abs(sample["resolution_hours"].mean() - population_mean)

    population_share = df["city"].value_counts(normalize=True)
    sample_share = sample["city"].value_counts(normalize=True)

    city_tvd = 0.5 * sum(
        abs(sample_share.get(city, 0) - population_share.get(city, 0))
        for city in population_share.index
    )

    return mean_error, city_tvd

sampling_rows = []

for method, sample in [
    ("srs", srs),
    ("stratified", stratified),
    ("convenience", convenience)
]:
    mean_error, city_tvd = sampling_metrics(sample)

    sampling_rows.append({
        "method": method,
        "n": len(sample),
        "mean_error": mean_error,
        "city_tvd": city_tvd
    })

sampling = pd.DataFrame(
    sampling_rows,
    columns=["method", "n", "mean_error", "city_tvd"]
)

sampling.to_csv(OUTPUTS / "sampling.csv", index=False)

# Central Limit Theorem: 500 samples of 50 with replacement
rng = np.random.default_rng(42)

sample_means = [
    rng.choice(values.to_numpy(), size=50, replace=True).mean()
    for _ in range(500)
]

empirical_sd = float(np.std(sample_means, ddof=1))
theoretical_se = float(values.std(ddof=0) / np.sqrt(50))

clt = {
    "empirical_sd_of_means": empirical_sd,
    "theoretical_se": theoretical_se,
    "ratio": empirical_sd / theoretical_se,
    "skew_of_means": float(pd.Series(sample_means).skew()),
    "skew_of_population": float(values.skew())
}

import json

with open(OUTPUTS / "clt.json", "w") as file:
    json.dump(clt, file, indent=4)

print("PART C - TASK 2 COMPLETED")
print("\nSAMPLING RESULTS:")
print(sampling.to_string(index=False))
print("\nCLT RESULTS:")
print(json.dumps(clt, indent=4))
print("\nOUTPUT FILES:")
print("sampling.csv:", (OUTPUTS / "sampling.csv").exists())
print("clt.json:", (OUTPUTS / "clt.json").exists())
