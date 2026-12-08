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
