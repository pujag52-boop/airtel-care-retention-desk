# Part C – Task 3: Run Five Hypothesis Tests

from pathlib import Path
import pandas as pd
import numpy as np
from scipy import stats

ROOT = Path("/content/airtel-care-retention-desk")
OUTPUTS = ROOT / "outputs"
OUTPUTS.mkdir(exist_ok=True)

tickets = pd.read_csv(ROOT / "data" / "clean" / "tickets.csv")
agents = pd.read_csv(ROOT / "data" / "agents.csv")

# Closed tickets only
closed = tickets.loc[tickets["resolution_hours"].notna()].copy()
closed["resolution_hours"] = closed["resolution_hours"].astype(float)

results = []

# T1: One-sample t-test against 24 hours
x = closed["resolution_hours"].to_numpy()
n = len(x)
t_stat = (x.mean() - 24) / (x.std(ddof=1) / np.sqrt(n))
p_value = 2 * stats.t.sf(abs(t_stat), df=n - 1)

results.append({
    "test_id": "T1",
    "description": "One-sample t-test: mean resolution hours vs 24",
    "statistic": t_stat,
    "df": n - 1,
    "p_value": p_value
})

# T2: Independent two-sample t-test: weekday vs weekend
closed["created_at"] = pd.to_datetime(closed["created_at"])
weekday = closed.loc[closed["created_at"].dt.dayofweek < 5, "resolution_hours"]
weekend = closed.loc[closed["created_at"].dt.dayofweek >= 5, "resolution_hours"]

n1, n2 = len(weekday), len(weekend)
t_stat = (
    weekday.mean() - weekend.mean()
) / np.sqrt(
    weekday.var(ddof=1) / n1 + weekend.var(ddof=1) / n2
)
df_t2 = n1 + n2 - 2
p_value = 2 * stats.t.sf(abs(t_stat), df=df_t2)

results.append({
    "test_id": "T2",
    "description": "Independent two-sample t-test: weekday vs weekend",
    "statistic": t_stat,
    "df": df_t2,
    "p_value": p_value
})

# T3: Paired t-test: agent hours before vs after
before = agents["hours_before"].astype(float).to_numpy()
after = agents["hours_after"].astype(float).to_numpy()
differences = before - after

n = len(differences)
t_stat = differences.mean() / (
    differences.std(ddof=1) / np.sqrt(n)
)
p_value = 2 * stats.t.sf(abs(t_stat), df=n - 1)

results.append({
    "test_id": "T3",
    "description": "Paired t-test: agent hours before vs after",
    "statistic": t_stat,
    "df": n - 1,
    "p_value": p_value
})

# T4: One-way ANOVA across four metro cities
metro_cities = ["Bengaluru", "Delhi", "Hyderabad", "Mumbai"]

groups = [
    closed.loc[
        closed["city"] == city, "resolution_hours"
    ].to_numpy()
    for city in metro_cities
]

f_stat, p_value = stats.f_oneway(*groups)

results.append({
    "test_id": "T4",
    "description": "One-way ANOVA: resolution hours across four metro cities",
    "statistic": f_stat,
    "df": 3,
    "p_value": p_value
})

# T5: Chi-square test of independence: city vs channel
metro = closed.loc[closed["city"].isin(metro_cities)]

contingency = pd.crosstab(metro["city"], metro["channel"])
chi2_stat, p_value, _, _ = stats.chi2_contingency(contingency)

results.append({
    "test_id": "T5",
    "description": "Chi-square test: city vs channel independence",
    "statistic": chi2_stat,
    "df": 6,
    "p_value": p_value
})

# Decisions at alpha = 0.05
for row in results:
    row["decision"] = (
        "reject_H0" if row["p_value"] < 0.05
        else "fail_to_reject_H0"
    )

hypothesis_tests = pd.DataFrame(
    results,
    columns=["test_id", "description", "statistic", "df", "p_value", "decision"]
)

hypothesis_tests.to_csv(
    OUTPUTS / "hypothesis_tests.csv",
    index=False
)

print("PART C - TASK 3 COMPLETED")
print("\nHYPOTHESIS TEST RESULTS:")
print(hypothesis_tests.to_string(index=False))
print("\nOUTPUT FILE:")
print("hypothesis_tests.csv:", (OUTPUTS / "hypothesis_tests.csv").exists())
