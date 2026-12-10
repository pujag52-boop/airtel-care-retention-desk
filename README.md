<!-- README Update: Document completed Parts A, B and C -->

# Airtel Care and Retention Desk Capstone

## Project Status

- Part A — Ingest, Validate and Clean: Completed.
- Part B — SQL, Database and Engine Reconciliation: Completed.
- Part C — Statistical Evidence: Completed.
- Part D — Pending.
- Part E — Pending.

## Environment

- Python 3.12 or newer
- Install dependencies using:

```bash
pip install -r requirements.txt
```

## How to Run

Run these commands from the repository root:

```bash
python generate_data.py
python part_a_ingest.py
python part_a_clean.py
```

The project uses a simulated offline API.

Never commit real API tokens or `.env` files.

## Part A — Ingest, Validate and Clean

### A-1. Audit Findings

The raw contract field contains 13 distinct values, although the schema allows only three valid categories. The validation report records 1,136 contract allowed-value violations. These inconsistent categories could fragment the contract feature and distort churn model patterns.

There are 90 missing tenure values and 6 values outside the permitted 1–72 range. Tenure represents customer history, so leaving these values untreated could affect model reliability.

Monthly charges have 60 missing values and 8 non-positive values. Additionally, 90 records have billing-total mismatches. These issues could create misleading pricing signals in a churn model.

### A-2. Imputation Trade-off

I selected the plan-level median because it achieved the lowest MAE of INR 50.25.

The global median had an MAE of INR 187.15, which is INR 136.90 higher per imputed subscriber. The global mean had an MAE of INR 194.38, which is INR 144.13 higher.

A global median could be preferable if plan IDs were unavailable or unreliable, or if individual plan groups had too few observations.

| Strategy | MAE (INR) |
|---|---:|
| global_mean | 194.380189 |
| global_median | 187.150000 |
| plan_median | 50.250000 |

## Part B — SQL, Database and Engine Reconciliation

### B-1. Engine Choice and UNION vs UNION ALL

The measured execution results showed that pandas was fastest for query q07, while DuckDB was faster than SQLite and pandas for query q08.

| Engine | q07 time (seconds) | q08 time (seconds) |
|---|---:|---:|
| pandas | 0.007954 | 0.444400 |
| SQLite | 0.011217 | 0.044602 |
| DuckDB | Not fastest | 0.025001 |

For this dataset, pandas performed well on q07 and DuckDB performed best on q08. DuckDB is a useful engine to benchmark for larger analytical workloads, but these small-dataset measurements do not prove production performance at 100 million rows.

For q05, UNION ALL returned 1,501 rows, while UNION returned 1,261 rows. The difference of 240 rows represents duplicates removed by UNION.

### B-2. Why Database Constraints Matter

Five invalid insert tests were performed:

- `fk_unknown_plan`: rejected an unknown plan reference.
- `pk_duplicate`: rejected a duplicate primary key.
- `unique_phone`: rejected a duplicate phone number.
- `not_null_name`: rejected a missing required name.
- `fk_unknown_subscriber`: rejected an unknown subscriber reference.

All five invalid inserts were rejected successfully.

Database defaults were also verified:
- country = India
- support_calls_30d = 0

These constraints help protect data quality and maintain referential integrity.

## Part C — Statistical Evidence

### C-1. Hypothesis Tests and Business Decisions

Five hypothesis tests were conducted using a significance level of 0.05.

| Test | Null hypothesis (H0) | Alternative hypothesis (H1) | Result |
|---|---|---|---|
| T1: One-sample t-test | Mean resolution time is 24 hours. | Mean resolution time is different from 24 hours. | Reject H0 |
| T2: Independent two-sample t-test | Weekday and weekend mean resolution times are equal. | Their mean resolution times are different. | Fail to reject H0 |
| T3: Paired t-test | Mean before-and-after resolution-hour difference is zero. | Mean difference is not zero. | Reject H0 |
| T4: One-way ANOVA | Mean resolution times are equal across four metro cities. | At least one city mean is different. | Reject H0 |
| T5: Chi-square test | City and ticket channel are independent. | City and ticket channel are associated. | Reject H0 |

**Why these tests were selected**

- T1 uses a one-sample t-test because one sample mean is compared with a fixed reference value of 24 hours.
- T2 uses an independent two-sample t-test because weekday and weekend tickets are separate groups.
- T3 uses a paired t-test because before-and-after observations are paired for the same agents.
- T4 uses one-way ANOVA because the mean resolution time is compared across more than two city groups.
- T5 uses a chi-square test because it checks the association between two categorical variables using a count table.

**Results for the care manager**

- T1: The average ticket resolution time is significantly different from the 24-hour reference.
- T2: There is insufficient statistical evidence of a difference between weekday and weekend average resolution times.
- T3: The paired before-and-after agent measurements show a statistically significant difference.
- T4: Average resolution times differ significantly across the four metro cities.
- T5: Ticket channel mix is associated with the city; the two variables are not independent.

### C-2. Type I Error, Power and Review Cost

The simulation used 2,000 studies for each scenario.

| True mean | Sample size | Rejection rate |
|---:|---:|---:|
| 24 hours | 40 | 0.0685 |
| 28 hours | 40 | 0.2600 |
| 24 hours | 160 | 0.0555 |
| 28 hours | 160 | 0.8915 |

**Type I error**

When the true mean is 24 hours, the rejection rate estimates the Type I error rate:

- Sample size 40: 0.0685 (6.85%).
- Sample size 160: 0.0555 (5.55%).

Both estimates are reasonably close to the 5% significance level.

**Power**

When the true mean is 28 hours, power is the rejection rate:

- Sample size 40: 0.2600 (26%).
- Sample size 160: 0.8915 (89.15%).

Increasing the sample size from 40 to 160 substantially improves the ability to detect a real four-hour difference.

**Review cost**

Increasing the sample size from 40 to 160 requires reviewing 120 additional tickets per study. This additional review effort increases the chance of detecting a real difference.

### C-3. Chart Communication

Three charts were created to communicate the statistical findings.

**1. City-wise mean resolution bar chart**

- Audience: Care managers comparing city performance.
- Message: Hyderabad has the highest mean resolution time at 30.12 hours, compared with Bengaluru at 23.55 hours.
- Why this chart: A bar chart makes comparisons between city averages easy to understand.

**2. Resolution-hours histogram**

- Audience: Operations managers reviewing ticket resolution patterns.
- Message: The analysis covers 3,492 closed tickets, with a mean resolution time of 26.07 hours and a median of 21.9 hours.
- Why this chart: A histogram shows the distribution and spread of resolution times.

**3. Subscriber correlation heatmap**

- Audience: Data analysts and retention managers.
- Message: The heatmap covers 11 numeric features. The strongest absolute correlation is 0.819 between `churned` and `retention_offer_declined`.
- Why this chart: A heatmap makes relationships between multiple numeric features easier to identify. Correlation does not establish causation.

### C-4. Outlier Review Rule

The analysis compared four outlier rules:

| Method | Parameter | Outlier count |
|---|---:|---:|
| IQR | k = 1.0 | 254 |
| IQR | k = 1.5 | 160 |
| IQR | k = 3.0 | 34 |
| Z-score | 3.0 | 64 |

I recommend the IQR 1.5 rule as a practical manual-review rule. It flags 160 closed tickets for further investigation.

The upper threshold is 59.9 resolution hours, calculated as Q3 + 1.5 × IQR.

A stricter IQR 3.0 rule flags only 34 tickets, reducing manual-review workload but potentially missing unusual cases. A looser IQR 1.0 rule flags 254 tickets, increasing review workload.

Outliers should be investigated rather than automatically deleted because unusually long resolution times may indicate genuine service issues.

## Remaining Project Work

Parts D and E are pending implementation and verification.

## Trade-off Ledger

The trade-offs documented so far include:

- Part A: Plan-level median imputation achieved the lowest measured MAE.
- Part B: Engine performance varied by query; the best engine should be selected based on workload measurements.
- Part C: Larger samples improve statistical power but require reviewing more tickets.
- Part C: The IQR 1.5 rule balances manual-review workload and detection of unusual resolution times.

Further trade-offs will be added after Parts D and E are completed.

## Decision Memo

The final decision memo will be completed after Parts D and E. The current statistical evidence identifies differences in resolution performance across cities and an association between city and ticket channel. These findings can guide further operational investigation.
