# Airtel Care and Retention Desk Capstone

## Project Status
Part A — Ingest, Validate and Clean: Completed.
Parts B–E: Pending.

## Environment
- Python 3.12 or newer
- Install dependencies using:

pip install -r requirements.txt

## How to Run

Run these commands from the repository root:

python generate_data.py
python part_a_ingest.py
python part_a_clean.py

The project uses a simulated offline API.
Never commit real API tokens or .env files.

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

## Remaining Project Work

Parts B, C, D and E will be documented after implementation and verification.

## Trade-off Ledger

The required trade-off ledger will be completed using measured results from the remaining project parts.

## Decision Memo

Pending completion of Parts B–E.

## Part B — SQL, Database and Engine Reconciliation

### B-1. Engine choice and UNION vs UNION ALL

For the measured dataset, pandas was fastest for q07 (0.007954 seconds), while DuckDB was fastest for q08 (0.025001 seconds). SQLite took 0.011217 seconds for q07 and 0.044602 seconds for q08.

For a nightly analytical workload involving approximately 100 million rows, I would choose DuckDB as the first engine to benchmark because it is designed for analytical SQL workloads and performed best on q08 in this experiment. However, these measurements were taken on a much smaller dataset, so they do not prove performance at 100 million rows. A representative large-scale benchmark would be needed before making a production decision.

In q05, UNION ALL returned 1501 because it preserves subscribers appearing in both billing and router results. UNION returned 1261 because it removes duplicates. The intersection contains 240 subscribers, and 1501 = 1261 + 240. UNION is appropriate when a unique combined list is required; UNION ALL is appropriate when duplicate occurrences must be preserved or when combining independent records.

### B-2. Why the database constraints matter

1. **fk_unknown_plan:** The insert referenced a plan ID that does not exist. The foreign key prevents subscribers from being linked to an invalid plan. Without it, plan-level reports and customer-plan details could become inconsistent.

2. **pk_duplicate:** The insert reused an existing subscriber ID. The primary key prevents two subscriber records from sharing the same identifier. Without it, tickets, usage records and reports could refer to an ambiguous subscriber.

3. **unique_phone:** The insert reused a phone number already assigned to another subscriber. The UNIQUE constraint prevents duplicate phone identities. Without it, customer contact and account lookup could identify the wrong account.

4. **not_null_name:** The insert attempted to create a subscriber without a name. The NOT NULL constraint ensures that a required customer field is present. Without it, support agents and customer-facing reports could contain incomplete subscriber records.

5. **fk_unknown_subscriber:** The ticket referenced a subscriber ID that does not exist. The foreign key prevents orphan tickets. Without it, ticket counts, support history and retention analysis could include tickets that cannot be linked to a real subscriber.

The five invalid inserts were rejected successfully. The defaults test also confirmed that an omitted country becomes India and an omitted support_calls_30d value becomes 0.
