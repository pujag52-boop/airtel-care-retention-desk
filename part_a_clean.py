
import os
import json
import hashlib
import random
from pathlib import Path

import pandas as pd


# --------------------------------------------------
# 1. PROJECT PATHS
# --------------------------------------------------

ROOT = Path("/content/airtel-care-retention-desk")

if not ROOT.exists():
    raise FileNotFoundError(
        "Project folder not found: " + str(ROOT) +
        "\\nPlease mount Google Drive and confirm the project folder exists."
    )

os.chdir(ROOT)

DATA_DIR = ROOT / "data"
CLEAN_DIR = DATA_DIR / "clean"
OUTPUT_DIR = ROOT / "outputs"

CLEAN_DIR.mkdir(parents=True, exist_ok=True)
OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

MISSING = {"", "na", "null", "none"}

def is_missing(value):
    return str(value).strip().lower() in MISSING


# --------------------------------------------------
# 2. SHARED SCHEMA VALIDATION
# --------------------------------------------------

from schema_check import SCHEMA, validate_record


# --------------------------------------------------
# 5. READ RAW DATA
# --------------------------------------------------

def read_raw_subscribers():

    return pd.read_csv(
        DATA_DIR / "raw_subscribers.csv",
        dtype=str,
        keep_default_na=False
    )


def read_cleaning_subscribers():

    df = read_raw_subscribers()

    for col in df.columns:
        df[col] = (
            df[col]
            .astype(str)
            .str.strip()
            .str.replace(r"\s+", " ", regex=True)
        )

    return df


# --------------------------------------------------
# 6. AUDIT REPORT
# --------------------------------------------------

def create_audit_report():

    # IMPORTANT: Do not normalise raw values here.
    df = read_raw_subscribers()

    plans = pd.read_csv(
        DATA_DIR / "plans.csv",
        dtype=str,
        keep_default_na=False
    )

    def missing_mask(series):
        return series.astype(str).str.strip().str.lower().isin(MISSING)

    df_without_exact = df.drop_duplicates()

    tenure = pd.to_numeric(
        df["tenure_months"], errors="coerce"
    )

    charges = pd.to_numeric(
        df["monthly_charges_inr"], errors="coerce"
    )

    total = pd.to_numeric(
        df["total_billed_inr"], errors="coerce"
    )

    valid_tenure = tenure.between(1, 72)
    positive_charges = charges > 0

    billing_check = (
        valid_tenure
        & positive_charges
        & total.notna()
    )

    billing_mismatch = (
        billing_check
        & (total != tenure * charges)
    )

    known_plans = set(
        plans["plan_id"].str.strip()
    )

    plan_values = df["plan_id"].astype(str).str.strip()

    unknown_plan = (
        ~missing_mask(df["plan_id"])
        & ~plan_values.isin(known_plans)
    )

    parsed_dates = pd.to_datetime(
        df["signup_date"],
        errors="coerce"
    )

    audit = [
        ("rows", len(df)),

        ("exact_duplicate_rows",
         int(df.duplicated().sum())),

        ("key_duplicate_rows_after_exact",
         int(df_without_exact.duplicated(
             subset=["subscriber_id"]
         ).sum())),

        ("missing_tenure_months",
         int(missing_mask(df["tenure_months"]).sum())),

        ("missing_monthly_charges_inr",
         int(missing_mask(df["monthly_charges_inr"]).sum())),

        ("missing_support_calls_30d",
         int(missing_mask(df["support_calls_30d"]).sum())),

        ("missing_plan_id",
         int(missing_mask(df["plan_id"]).sum())),

        ("contract_distinct_raw",
         int(df["contract"].nunique(dropna=False))),

        ("city_distinct_raw",
         int(df["city"].nunique(dropna=False))),

        ("tenure_out_of_range",
         int((tenure.notna() & ~valid_tenure).sum())),

        ("monthly_charges_not_positive",
         int((charges.notna() & (charges <= 0)).sum())),

        ("billing_total_mismatch",
         int(billing_mismatch.sum())),

        ("unparseable_signup_date",
         int(parsed_dates.isna().sum())),

        ("unknown_plan_id",
         int(unknown_plan.sum()))
    ]

    pd.DataFrame(
        audit,
        columns=["check", "value"]
    ).to_csv(
        OUTPUT_DIR / "audit_report.csv",
        index=False
    )

    print("Audit report created.")


# --------------------------------------------------
# 7. RAW AND CLEAN VALIDATION REPORT
# --------------------------------------------------

def create_validation_report(clean):

    raw = read_raw_subscribers()

    clean_for_validation = clean.copy()

    # Validation must receive string records.
    raw = raw.fillna("").astype(str)
    clean_for_validation = (
        clean_for_validation.fillna("").astype(str)
    )

    results = []
    raw_bad_rows = 0
    clean_bad_rows = 0

    for stage, frame in [
        ("raw", raw),
        ("clean", clean_for_validation)
    ]:

        bad_rows = 0

        for _, row in frame.iterrows():

            violations = validate_record(
                row.to_dict(),
                SCHEMA
            )

            if violations:
                bad_rows += 1

            for field, rule in violations:
                results.append({
                    "stage": stage,
                    "field": field,
                    "rule": rule,
                    "violations": 1
                })

        if stage == "raw":
            raw_bad_rows = bad_rows
        else:
            clean_bad_rows = bad_rows

    results.append({
        "stage": "raw",
        "field": "ALL",
        "rule": "rows_with_any_violation",
        "violations": raw_bad_rows
    })

    results.append({
        "stage": "clean",
        "field": "ALL",
        "rule": "rows_with_any_violation",
        "violations": clean_bad_rows
    })

    report = pd.DataFrame(
        results,
        columns=[
            "stage",
            "field",
            "rule",
            "violations"
        ]
    )

    # Aggregate repeated field-rule pairs.
    detail = report[
        report["field"] != "ALL"
    ]

    if not detail.empty:
        detail = (
            detail.groupby(
                ["stage", "field", "rule"],
                as_index=False
            )["violations"]
            .sum()
        )

    totals = report[
        report["field"] == "ALL"
    ]

    final_report = pd.concat(
        [detail, totals],
        ignore_index=True
    )

    final_report.to_csv(
        OUTPUT_DIR / "validation_report.csv",
        index=False
    )

    print("Validation report created.")
    print("Raw rows with violations:", raw_bad_rows)
    print("Clean rows with violations:", clean_bad_rows)

    if clean_bad_rows != 0:
        raise ValueError(
            "Clean schema validation failed. "
            "Check outputs/validation_report.csv"
        )


# --------------------------------------------------
# 8. CLEAN SUBSCRIBERS
# --------------------------------------------------

def prepare_subscribers():

    sub = read_cleaning_subscribers()

    plans = pd.read_csv(
        DATA_DIR / "plans.csv",
        dtype=str,
        keep_default_na=False
    )

    # Replace missing placeholders except cancellation_reason.
    for col in sub.columns:

        if col != "cancellation_reason":
            sub[col] = sub[col].apply(
                lambda value: "" if is_missing(value) else value
            )

    # Standardise names.
    sub["name"] = sub["name"].str.title()

    # Standardise phone numbers.
    sub["phone"] = (
        sub["phone"]
        .str.replace(r"\D", "", regex=True)
        .str[-10:]
    )

    # Standardise contract.
    sub["contract"] = (
        sub["contract"]
        .str.lower()
        .str.strip()
        .str.replace(r"[ _]+", "-", regex=True)
        .replace({
            "mnth-to-month": "month-to-month",
            "month2month": "month-to-month",
            "monthly": "month-to-month",
            "1-year": "one-year",
            "one-year-contract": "one-year",
            "2-year": "two-year",
            "two-year-contract": "two-year"
        })
    )

    # Standardise city.
    sub["city"] = sub["city"].str.title()

    # Drop exact duplicate rows.
    before_exact = len(sub)

    sub = sub.drop_duplicates().copy()

    exact_duplicates_dropped = (
        before_exact - len(sub)
    )

    # Keep latest record for each subscriber.
    sub["_file_order"] = range(len(sub))

    sub["_last_updated_parsed"] = pd.to_datetime(
        sub["last_updated"],
        errors="coerce"
    )

    before_key = len(sub)

    sub = sub.sort_values(
        [
            "subscriber_id",
            "_last_updated_parsed",
            "_file_order"
        ],
        kind="mergesort"
    )

    sub = sub.drop_duplicates(
        subset=["subscriber_id"],
        keep="last"
    ).copy()

    stale_key_duplicates_dropped = (
        before_key - len(sub)
    )

    # Reject missing and unknown plan IDs.
    known_plan_ids = set(
        plans["plan_id"].str.strip()
    )

    sub["plan_id"] = sub["plan_id"].str.strip()

    missing_plan = sub["plan_id"].eq("")

    unknown_plan = (
        ~missing_plan
        & ~sub["plan_id"].isin(known_plan_ids)
    )

    rejections = []

    for _, row in sub[missing_plan].iterrows():

        rejections.append({
            "entity": "subscriber",
            "record_id": row["subscriber_id"],
            "reason": "missing_plan_id"
        })

    for _, row in sub[unknown_plan].iterrows():

        rejections.append({
            "entity": "subscriber",
            "record_id": row["subscriber_id"],
            "reason": "unknown_plan_id"
        })

    rejected_subscribers = int(
        missing_plan.sum() + unknown_plan.sum()
    )

    sub = sub[
        ~(missing_plan | unknown_plan)
    ].copy()

    # Preserve valid original charges for the experiment.
    raw_charges = pd.to_numeric(
        sub["monthly_charges_inr"],
        errors="coerce"
    )

    valid_raw_charges = (
        raw_charges.notna()
        & (raw_charges > 0)
    )

    experiment_source = sub.loc[
        valid_raw_charges,
        [
            "subscriber_id",
            "plan_id",
            "monthly_charges_inr"
        ]
    ].copy()

    experiment_source["monthly_charges_inr"] = (
        pd.to_numeric(
            experiment_source["monthly_charges_inr"]
        )
    )

    # Numeric conversion.
    numeric_columns = [
        "tenure_months",
        "monthly_charges_inr",
        "support_calls_30d",
        "total_billed_inr"
    ]

    for col in numeric_columns:

        sub[col] = pd.to_numeric(
            sub[col],
            errors="coerce"
        )

    # Invalid values become missing.
    sub.loc[
        ~sub["tenure_months"].between(1, 72),
        "tenure_months"
    ] = float("nan")

    sub.loc[
        sub["monthly_charges_inr"] <= 0,
        "monthly_charges_inr"
    ] = float("nan")

    # Imputation flags.
    sub["tenure_months_imputed"] = (
        sub["tenure_months"].isna()
    )

    sub["monthly_charges_inr_imputed"] = (
        sub["monthly_charges_inr"].isna()
    )

    sub["support_calls_30d_imputed"] = (
        sub["support_calls_30d"].isna()
    )

    # Tenure median imputation.
    tenure_median = sub["tenure_months"].median()

    if pd.isna(tenure_median):
        raise ValueError("No valid tenure values available.")

    sub["tenure_months"] = (
        sub["tenure_months"].fillna(tenure_median)
    )

    # Monthly charges: median within plan.
    plan_medians = sub.groupby("plan_id")[
        "monthly_charges_inr"
    ].transform("median")

    global_charge_median = (
        sub["monthly_charges_inr"].median()
    )

    sub["monthly_charges_inr"] = (
        sub["monthly_charges_inr"]
        .fillna(plan_medians)
        .fillna(global_charge_median)
    )

    # Support calls median.
    support_median = sub["support_calls_30d"].median()

    if pd.isna(support_median):
        raise ValueError("No valid support-call values available.")

    sub["support_calls_30d"] = (
        sub["support_calls_30d"].fillna(support_median)
    )

    # Signup date.
    parsed_signup = pd.to_datetime(
        sub["signup_date"],
        errors="coerce"
    )

    sub["signup_date_invalid"] = (
        parsed_signup.isna()
    )

    sub["signup_date"] = (
        parsed_signup.dt.strftime("%Y-%m-%d")
        .fillna("")
    )

    # Billing mismatch.
    valid_billing = (
        ~sub["tenure_months_imputed"]
        & ~sub["monthly_charges_inr_imputed"]
        & sub["total_billed_inr"].notna()
    )

    sub["billing_mismatch"] = False

    sub.loc[valid_billing, "billing_mismatch"] = (
        sub.loc[valid_billing, "total_billed_inr"]
        != (
            sub.loc[valid_billing, "tenure_months"]
            * sub.loc[valid_billing, "monthly_charges_inr"]
        )
    )

    # Integer columns.
    integer_columns = [
        "tenure_months",
        "support_calls_30d",
        "retention_offer_declined",
        "churned"
    ]

    for col in integer_columns:

        sub[col] = pd.to_numeric(
            sub[col],
            errors="raise"
        ).astype(int)

    # Final 19 columns.
    clean_columns = [
        "subscriber_id",
        "name",
        "phone",
        "city",
        "plan_id",
        "contract",
        "tenure_months",
        "monthly_charges_inr",
        "support_calls_30d",
        "autopay",
        "signup_date",
        "cancellation_reason",
        "retention_offer_declined",
        "churned",
        "tenure_months_imputed",
        "monthly_charges_inr_imputed",
        "support_calls_30d_imputed",
        "billing_mismatch",
        "signup_date_invalid"
    ]

    sub = sub.sort_values(
        "subscriber_id"
    ).reset_index(drop=True)

    clean = sub[clean_columns].copy()

    # Additional quality checks.
    if clean["subscriber_id"].duplicated().any():
        raise ValueError("Duplicate subscriber_id remains.")

    if clean["phone"].duplicated().any():
        raise ValueError("Duplicate phone number remains.")

    if not clean["phone"].str.fullmatch(r"\d{10}").all():
        raise ValueError("Invalid phone number remains.")

    return (
        clean,
        rejections,
        experiment_source,
        {
            "exact_duplicates_dropped":
                exact_duplicates_dropped,

            "stale_key_duplicates_dropped":
                stale_key_duplicates_dropped,

            "rejected_subscribers":
                rejected_subscribers
        }
    )


# --------------------------------------------------
# 9. CLEAN TICKETS
# --------------------------------------------------

def clean_tickets(clean_subscribers, rejections):

    # This file is produced by part_a_ingest.py,
    # which fetches records using MockTicketAPI.

    ticket_file = DATA_DIR / "tickets_fetched.json"

    if not ticket_file.exists():
        raise FileNotFoundError(
            "data/tickets_fetched.json is missing.\n"
            "Run python part_a_ingest.py first."
        )

    with open(ticket_file, encoding="utf-8") as f:
        tickets = json.load(f)

    tickets_df = pd.DataFrame(tickets)

    if tickets_df.empty:
        raise ValueError("No tickets were fetched.")

    valid_subscribers = set(
        clean_subscribers["subscriber_id"]
    )

    orphan_mask = ~tickets_df["subscriber_id"].isin(
        valid_subscribers
    )

    rejected_tickets = int(orphan_mask.sum())

    for _, row in tickets_df[orphan_mask].iterrows():

        rejections.append({
            "entity": "ticket",
            "record_id": row["ticket_id"],
            "reason": "orphan_subscriber"
        })

    tickets_df = tickets_df[
        ~orphan_mask
    ].copy()

    # Parse created_at.
    parsed_created = pd.to_datetime(
        tickets_df["created_at"],
        errors="coerce"
    )

    tickets_df["created_at"] = (
        parsed_created.dt.strftime(
            "%Y-%m-%dT%H:%M:%S"
        ).fillna("")
    )

    # Open tickets keep empty resolution_hours.
    tickets_df["resolution_hours"] = (
        tickets_df["resolution_hours"]
        .where(
            tickets_df["resolution_hours"].notna(),
            ""
        )
    )

    tickets_df = tickets_df.sort_values(
        "ticket_id"
    ).reset_index(drop=True)

    tickets_df.to_csv(
        CLEAN_DIR / "tickets.csv",
        index=False
    )

    return len(tickets_df), rejected_tickets


# --------------------------------------------------
# 10. CLEAN MONTHLY USAGE
# --------------------------------------------------

def clean_monthly_usage(clean_subscribers, rejections):

    usage = pd.read_csv(
        DATA_DIR / "monthly_usage.csv",
        dtype=str,
        keep_default_na=False
    )

    valid_subscribers = set(
        clean_subscribers["subscriber_id"]
    )

    orphan_mask = ~usage["subscriber_id"].isin(
        valid_subscribers
    )

    rejected_usage_rows = int(orphan_mask.sum())

    for _, row in usage[orphan_mask].iterrows():

        rejections.append({
            "entity": "monthly_usage",
            "record_id": (
                str(row["subscriber_id"])
                + "|"
                + str(row["month"])
            ),
            "reason": "orphan_subscriber"
        })

    usage = usage[
        ~orphan_mask
    ].copy()

    usage = usage.sort_values(
        ["subscriber_id", "month"]
    ).reset_index(drop=True)

    usage.to_csv(
        CLEAN_DIR / "monthly_usage.csv",
        index=False
    )

    return len(usage), rejected_usage_rows


# --------------------------------------------------
# 11. IMPUTATION EXPERIMENT
# --------------------------------------------------

def run_imputation_experiment(experiment_source):

    data = experiment_source.sort_values(
        "subscriber_id"
    ).reset_index(drop=True)

    n = len(data)

    if n < 200:
        raise ValueError(
            f"Need at least 200 valid charges. Found {n}."
        )

    rng = random.Random(7)

    hidden_indices = rng.sample(
        range(n),
        200
    )

    hidden = data.iloc[hidden_indices].copy()

    training = data.drop(
        index=hidden_indices
    ).copy()

    actual = hidden[
        "monthly_charges_inr"
    ].to_numpy()

    # Strategy 1: Global mean.
    global_mean = (
        training["monthly_charges_inr"].mean()
    )

    pred_mean = [global_mean] * len(hidden)

    # Strategy 2: Global median.
    global_median = (
        training["monthly_charges_inr"].median()
    )

    pred_median = [global_median] * len(hidden)

    # Strategy 3: Median within plan.
    plan_medians = training.groupby("plan_id")[
        "monthly_charges_inr"
    ].median()

    pred_plan = hidden["plan_id"].map(
        plan_medians
    )

    pred_plan = pred_plan.fillna(
        global_median
    )

    results = [
        {
            "strategy": "global_mean",
            "mae_inr": abs(
                actual - pred_mean
            ).mean()
        },
        {
            "strategy": "global_median",
            "mae_inr": abs(
                actual - pred_median
            ).mean()
        },
        {
            "strategy": "plan_median",
            "mae_inr": abs(
                actual - pred_plan.to_numpy()
            ).mean()
        }
    ]

    pd.DataFrame(results).to_csv(
        OUTPUT_DIR / "imputation_experiment.csv",
        index=False
    )


# --------------------------------------------------
# 12. FULL CLEANING RUN
# --------------------------------------------------

def run_full_cleaning():

    clean, rejections, experiment_source, counts = (
        prepare_subscribers()
    )

    # Save clean subscribers.
    clean.to_csv(
        CLEAN_DIR / "subscribers.csv",
        index=False
    )

    # Validate cleaned subscribers.
    create_validation_report(clean)

    # Clean tickets.
    tickets_out, rejected_tickets = clean_tickets(
        clean,
        rejections
    )

    # Clean monthly usage.
    usage_out, rejected_usage_rows = clean_monthly_usage(
        clean,
        rejections
    )

    # Rejected rows report.
    rejected_df = pd.DataFrame(
        rejections,
        columns=[
            "entity",
            "record_id",
            "reason"
        ]
    )

    rejected_df.to_csv(
        OUTPUT_DIR / "rejected_rows.csv",
        index=False
    )

    # Imputation experiment.
    run_imputation_experiment(
        experiment_source
    )

    log = {
        **counts,

        "imputed_tenure_months":
            int(clean["tenure_months_imputed"].sum()),

        "imputed_monthly_charges_inr":
            int(clean["monthly_charges_inr_imputed"].sum()),

        "imputed_support_calls_30d":
            int(clean["support_calls_30d_imputed"].sum()),

        "billing_mismatch_flagged":
            int(clean["billing_mismatch"].sum()),

        "signup_date_invalid_flagged":
            int(clean["signup_date_invalid"].sum()),

        "subscribers_out":
            len(clean),

        "tickets_out":
            tickets_out,

        "usage_rows_out":
            usage_out,

        "rejected_tickets":
            rejected_tickets,

        "rejected_usage_rows":
            rejected_usage_rows
    }

    return log


# --------------------------------------------------
# 13. SHA-256
# --------------------------------------------------

def sha256_file(path):

    digest = hashlib.sha256()

    with open(path, "rb") as f:

        for chunk in iter(
            lambda: f.read(65536),
            b""
        ):
            digest.update(chunk)

    return digest.hexdigest()


# --------------------------------------------------
# 14. MAIN
# --------------------------------------------------

def main():

    print("\nSTARTING PART A CLEANING")

    # Step 1: Audit raw data.
    create_audit_report()

    # Step 2: First complete cleaning run.
    print("\nFIRST CLEANING RUN")

    log = run_full_cleaning()

    subscribers_path = (
        CLEAN_DIR / "subscribers.csv"
    )

    sha256_run1 = sha256_file(
        subscribers_path
    )

    # Step 3: Second independent complete run.
    print("\nSECOND CLEANING RUN")

    log = run_full_cleaning()

    sha256_run2 = sha256_file(
        subscribers_path
    )

    # Step 4: Hash comparison.
    log["sha256_run1"] = sha256_run1
    log["sha256_run2"] = sha256_run2

    log["sha256_match"] = (
        sha256_run1 == sha256_run2
    )

    if sha256_run1 != sha256_run2:
        raise ValueError(
            "SHA-256 mismatch. Cleaning is not reproducible."
        )

    # Step 5: Record SHA-256 hashes for all main cleaning outputs.
    hashed_files = [
        CLEAN_DIR / "subscribers.csv",
        CLEAN_DIR / "tickets.csv",
        CLEAN_DIR / "monthly_usage.csv",
        OUTPUT_DIR / "audit_report.csv",
        OUTPUT_DIR / "validation_report.csv",
        OUTPUT_DIR / "rejected_rows.csv",
        OUTPUT_DIR / "imputation_experiment.csv"
    ]
    log["sha256_outputs"] = {
        str(path.relative_to(ROOT)): sha256_file(path)
        for path in hashed_files
    }

    # Step 6: Save clean log.
    with open(
        OUTPUT_DIR / "clean_log.json",
        "w",
        encoding="utf-8"
    ) as f:

        json.dump(
            log,
            f,
            indent=2
        )

    print("\nPART A CLEANING COMPLETED")

    print(json.dumps(
        log,
        indent=2
    ))

    print("\nCREATED FILES:")

    files = [
        DATA_DIR / "clean" / "subscribers.csv",
        DATA_DIR / "clean" / "tickets.csv",
        DATA_DIR / "clean" / "monthly_usage.csv",
        OUTPUT_DIR / "audit_report.csv",
        OUTPUT_DIR / "validation_report.csv",
        OUTPUT_DIR / "rejected_rows.csv",
        OUTPUT_DIR / "clean_log.json",
        OUTPUT_DIR / "imputation_experiment.csv"
    ]

    for file in files:

        status = "OK" if file.exists() else "MISSING"

        print(f"{file.relative_to(ROOT)} : {status}")


if __name__ == "__main__":
    main()
