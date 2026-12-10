# Part D — Churn Model, Leakage Check and Outreach Threshold (28 marks)
# Consolidated execution script for Tasks 1–6.
# Run from the project root or execute with: python part_d_model.py
# All random choices use random_state=42, except the PDF-specified
# Type I error/power simulation is not part of Part D.

from pathlib import Path
import json
import shutil
import time

import numpy as np
import pandas as pd

from sklearn.model_selection import (
    train_test_split,
    StratifiedKFold,
    cross_validate,
    cross_val_predict,
)
from sklearn.pipeline import make_pipeline
from sklearn.impute import SimpleImputer
from sklearn.preprocessing import StandardScaler
from sklearn.linear_model import LogisticRegression
from sklearn.neighbors import KNeighborsClassifier
from sklearn.tree import DecisionTreeClassifier
from sklearn.ensemble import RandomForestClassifier, GradientBoostingClassifier
from sklearn.metrics import (
    accuracy_score,
    precision_score,
    recall_score,
    f1_score,
    roc_auc_score,
)

from imblearn.over_sampling import SMOTE


# Project paths
ROOT = Path(__file__).resolve().parent
DRIVE_ROOT = Path("/content/drive/MyDrive/airtel-care-retention-desk")
OUTPUTS = ROOT / "outputs"
FEATURE_FILE = OUTPUTS / "subscriber_features.csv"
OUTPUTS.mkdir(parents=True, exist_ok=True)

if not FEATURE_FILE.exists():
    raise FileNotFoundError(
        f"Required feature file not found: {FEATURE_FILE}. "
        "Run the Part B feature-generation step first."
    )

# PDF-specified feature setup
NUMERIC_FEATURES = [
    "tenure_months",
    "monthly_charges_inr",
    "support_calls_30d",
    "autopay",
    "tickets_90d",
    "avg_resolution_hours",
    "high_priority_tickets",
    "usage_change_pct",
    "usage_3m_avg_gb",
]
CATEGORICAL_FEATURES = ["line", "contract"]
TARGET = "churned"


def load_features():
    """Load features in their existing file order and apply required zero fills."""
    frame = pd.read_csv(FEATURE_FILE)
    frame["tickets_90d"] = frame["tickets_90d"].fillna(0)
    frame["high_priority_tickets"] = frame["high_priority_tickets"].fillna(0)
    return frame


def make_clean_features(frame):
    """Create the specified 12-column encoded clean feature matrix."""
    return pd.get_dummies(
        frame[NUMERIC_FEATURES + CATEGORICAL_FEATURES],
        columns=CATEGORICAL_FEATURES,
        drop_first=True,
    ).astype(float)


def make_lr_pipeline(class_weight=None):
    return make_pipeline(
        SimpleImputer(strategy="median"),
        StandardScaler(),
        LogisticRegression(
            max_iter=1000,
            random_state=42,
            class_weight=class_weight,
        ),
    )


def split_data(X, y):
    return train_test_split(
        X,
        y,
        test_size=0.2,
        random_state=42,
        stratify=y,
    )


def save_json(data, path):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8") as file:
        json.dump(data, file, indent=4)


def backup_output(path):
    """Copy a completed output to the matching Drive project folder if mounted."""
    path = Path(path)
    if DRIVE_ROOT.exists():
        destination = DRIVE_ROOT / path.relative_to(ROOT)
        destination.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(path, destination)
        return destination.exists()
    return False


# ---------------------------------------------------------------------
# Task 1 — Split and Baseline
# Step 1.2 — Create Train-Test Split and Lazy Baseline
# ---------------------------------------------------------------------
def task_1_split_and_baseline(frame):
    X = make_clean_features(frame)
    y = frame[TARGET].astype(int)
    X_train, X_test, y_train, y_test = split_data(X, y)

    lazy_predictions = np.zeros(len(y_test), dtype=int)
    results = {
        "train_rows": int(len(X_train)),
        "test_rows": int(len(X_test)),
        "train_churners": int(y_train.sum()),
        "test_churners": int(y_test.sum()),
        "lazy_accuracy": round(float(accuracy_score(y_test, lazy_predictions)), 4),
        "lazy_recall": 0.0,
    }

    path = OUTPUTS / "split_and_baseline.json"
    save_json(results, path)
    backup_output(path)
    print("\nTASK 1 — SPLIT AND BASELINE")
    print(json.dumps(results, indent=4))
    return X, y, X_train, X_test, y_train, y_test


# ---------------------------------------------------------------------
# Task 2 — Leakage Scan
# Step 2.1/2.2 — Scan 9 numeric candidates and 2 leakage-risk indicators
# ---------------------------------------------------------------------
def task_2_leakage_scan(frame):
    scan_frame = frame.copy()
    scan_frame["avg_resolution_hours"] = scan_frame[
        "avg_resolution_hours"
    ].fillna(scan_frame["avg_resolution_hours"].median())

    scan_frame["retention_offer_declined_flag"] = (
        scan_frame["retention_offer_declined"].fillna(0).astype(int)
    )
    scan_frame["cancellation_reason_flag"] = (
        scan_frame["cancellation_reason"].notna()
        & scan_frame["cancellation_reason"].astype(str).str.strip().ne("")
    ).astype(int)

    y = scan_frame[TARGET].astype(int)
    features = NUMERIC_FEATURES + [
        "retention_offer_declined_flag",
        "cancellation_reason_flag",
    ]

    rows = []
    for feature in features:
        values = pd.to_numeric(scan_frame[feature], errors="coerce")
        values = values.fillna(values.median())
        auc = roc_auc_score(y, values)
        auc = max(auc, 1 - auc)
        rows.append({
            "feature": feature.replace("_flag", ""),
            "single_feature_auc": round(float(auc), 4),
            "flagged": bool(auc >= 0.90),
        })

    result = pd.DataFrame(rows)
    path = OUTPUTS / "leakage_scan.csv"
    result.to_csv(path, index=False)
    backup_output(path)
    print("\nTASK 2.1/2.2 — LEAKAGE SCAN")
    print(result.to_string(index=False))


# ---------------------------------------------------------------------
# Task 2 — Leakage Scan
# Step 2.3 — Compare clean model with model containing leakage features
# ---------------------------------------------------------------------
def task_2_leakage_model_comparison(frame):
    X_clean = make_clean_features(frame)
    X_with_leaks = X_clean.copy()
    X_with_leaks["retention_offer_declined"] = (
        frame["retention_offer_declined"].fillna(0).astype(int)
    )
    X_with_leaks["cancellation_reason"] = (
        frame["cancellation_reason"].notna()
        & frame["cancellation_reason"].astype(str).str.strip().ne("")
    ).astype(int)

    y = frame[TARGET].astype(int)
    X_clean_train, X_clean_test, y_train, y_test = split_data(X_clean)
    X_leak_train, X_leak_test, _, _ = split_data(X_with_leaks)

    rows = []
    for variant, Xtr, Xte in [
        ("clean", X_clean_train, X_clean_test),
        ("with_leaks", X_leak_train, X_leak_test),
    ]:
        model = make_lr_pipeline()
        model.fit(Xtr, y_train)
        probabilities = model.predict_proba(Xte)[:, 1]
        coefficients = np.abs(
            model.named_steps["logisticregression"].coef_[0]
        )
        largest_index = int(coefficients.argmax())
        rows.append({
            "variant": variant,
            "test_auc": round(float(roc_auc_score(y_test, probabilities)), 4),
            "largest_abs_coefficient": round(float(coefficients.max()), 4),
            "median_abs_other_coefficients": round(
                float(np.median(np.delete(coefficients, largest_index))), 4
            ),
        })

    result = pd.DataFrame(rows)
    path = OUTPUTS / "leakage_model_comparison.csv"
    result.to_csv(path, index=False)
    backup_output(path)
    print("\nTASK 2.3 — LEAKAGE MODEL COMPARISON")
    print(result.to_string(index=False))


# ---------------------------------------------------------------------
# Task 3 — Model Comparison
# Step 3.1 — Compare 16 Models Using 5-Fold Cross-Validation
# ---------------------------------------------------------------------
def task_3_model_comparison(X_train, y_train):
    cv = StratifiedKFold(n_splits=5, shuffle=True, random_state=42)
    models = {
        "lr": LogisticRegression(max_iter=1000, random_state=42),
        "knn_k3": KNeighborsClassifier(n_neighbors=3, metric="euclidean"),
        "knn_k5": KNeighborsClassifier(n_neighbors=5, metric="euclidean"),
        "knn_k7": KNeighborsClassifier(n_neighbors=7, metric="euclidean"),
        "knn_k9": KNeighborsClassifier(n_neighbors=9, metric="euclidean"),
        "knn_k11": KNeighborsClassifier(n_neighbors=11, metric="euclidean"),
        "knn_k7_manhattan": KNeighborsClassifier(n_neighbors=7, p=1),
        "dt_entropy": DecisionTreeClassifier(criterion="entropy", random_state=42),
        "dt_gini": DecisionTreeClassifier(criterion="gini", random_state=42),
        "dt_entropy_d4": DecisionTreeClassifier(
            criterion="entropy", max_depth=4, random_state=42
        ),
        "rf_10": RandomForestClassifier(n_estimators=10, random_state=42),
        "rf_20": RandomForestClassifier(n_estimators=20, random_state=42),
        "rf_50": RandomForestClassifier(n_estimators=50, random_state=42),
        "rf_100": RandomForestClassifier(n_estimators=100, random_state=42),
        "gb_lr0.1": GradientBoostingClassifier(
            learning_rate=0.1, max_depth=3, n_estimators=100, random_state=42
        ),
        "gb_lr0.5": GradientBoostingClassifier(
            learning_rate=0.5, max_depth=3, n_estimators=100, random_state=42
        ),
    }
    scoring = {"f1": "f1", "auc": "roc_auc", "accuracy": "accuracy"}
    rows = []

    for name, model in models.items():
        pipeline = make_pipeline(
            SimpleImputer(strategy="median"),
            StandardScaler(),
            model,
        )
        start = time.time()
        scores = cross_validate(
            pipeline,
            X_train,
            y_train,
            cv=cv,
            scoring=scoring,
            return_train_score=True,
        )
        elapsed = (time.time() - start) / 5
        auc_mean = scores["test_auc"].mean()
        auc_std = scores["test_auc"].std(ddof=1)
        rows.append({
            "model": name,
            "cv_f1_mean": scores["test_f1"].mean(),
            "cv_f1_std": scores["test_f1"].std(ddof=1),
            "cv_auc_mean": auc_mean,
            "cv_auc_std": auc_std,
            "cv_auc_low": auc_mean - 2 * auc_std,
            "cv_auc_high": auc_mean + 2 * auc_std,
            "cv_accuracy_mean": scores["test_accuracy"].mean(),
            "train_accuracy_mean": scores["train_accuracy"].mean(),
            "fit_seconds_mean": elapsed,
        })

    result = pd.DataFrame(rows)
    path = OUTPUTS / "model_comparison.csv"
    result.to_csv(path, index=False)
    backup_output(path)
    print("\nTASK 3.1 — MODEL COMPARISON")
    print(result.round(4).to_string(index=False))


# ---------------------------------------------------------------------
# Task 4 — Imbalance Handling
# Step 4.1 — Compare No Balancing, Class Weight and SMOTE
# ---------------------------------------------------------------------
def task_4_imbalance(X_train, X_test, y_train, y_test):
    rows = []
    strategies = {
        "none": LogisticRegression(max_iter=1000, random_state=42),
        "class_weight_balanced": LogisticRegression(
            max_iter=1000, class_weight="balanced", random_state=42
        ),
    }

    for strategy, model in strategies.items():
        pipeline = make_pipeline(
            SimpleImputer(strategy="median"),
            StandardScaler(),
            model,
        )
        pipeline.fit(X_train, y_train)
        probabilities = pipeline.predict_proba(X_test)[:, 1]
        predictions = (probabilities >= 0.5).astype(int)
        rows.append({
            "strategy": strategy,
            "accuracy": accuracy_score(y_test, predictions),
            "precision": precision_score(y_test, predictions, zero_division=0),
            "recall": recall_score(y_test, predictions, zero_division=0),
            "f1": f1_score(y_test, predictions, zero_division=0),
            "roc_auc": roc_auc_score(y_test, probabilities),
        })

    imputer = SimpleImputer(strategy="median")
    scaler = StandardScaler()
    X_train_imputed = imputer.fit_transform(X_train)
    X_test_imputed = imputer.transform(X_test)
    X_train_scaled = scaler.fit_transform(X_train_imputed)
    X_test_scaled = scaler.transform(X_test_imputed)

    X_smote, y_smote = SMOTE(random_state=42).fit_resample(
        X_train_scaled, y_train
    )
    smote_model = LogisticRegression(max_iter=1000, random_state=42)
    smote_model.fit(X_smote, y_smote)
    probabilities = smote_model.predict_proba(X_test_scaled)[:, 1]
    predictions = (probabilities >= 0.5).astype(int)
    rows.append({
        "strategy": "smote",
        "accuracy": accuracy_score(y_test, predictions),
        "precision": precision_score(y_test, predictions, zero_division=0),
        "recall": recall_score(y_test, predictions, zero_division=0),
        "f1": f1_score(y_test, predictions, zero_division=0),
        "roc_auc": roc_auc_score(y_test, probabilities),
    })

    result = pd.DataFrame(rows)
    path = OUTPUTS / "imbalance_comparison.csv"
    result.to_csv(path, index=False)
    backup_output(path)

    baseline_path = OUTPUTS / "split_and_baseline.json"
    with baseline_path.open("r", encoding="utf-8") as file:
        baseline = json.load(file)
    baseline["smote_train_rows"] = int(len(X_smote))
    baseline["smote_train_churners"] = int(y_smote.sum())
    save_json(baseline, baseline_path)
    backup_output(baseline_path)

    print("\nTASK 4.1 — IMBALANCE COMPARISON")
    print(result.round(4).to_string(index=False))
    print("SMOTE TRAINING ROWS:", len(X_smote))
    print("SMOTE TRAINING CHURNERS:", int(y_smote.sum()))


# ---------------------------------------------------------------------
# Task 5 — Outreach Threshold by Money
# Step 5.1 — Calculate Net Value at Different Thresholds
# Step 5.2 — Select and Save Optimal Thresholds
# ---------------------------------------------------------------------
def task_5_threshold(frame, X_train, X_test, y_train, y_test):
    pipeline = make_lr_pipeline()
    pipeline.fit(X_train, y_train)
    probabilities = pipeline.predict_proba(X_test)[:, 1]
    thresholds = np.round(np.arange(0.10, 0.701, 0.05), 2)

    rows = []
    for threshold in thresholds:
        predictions = (probabilities >= threshold).astype(int)
        tp = int(((predictions == 1) & (y_test == 1)).sum())
        fp = int(((predictions == 1) & (y_test == 0)).sum())
        fn = int(((predictions == 0) & (y_test == 1)).sum())
        precision = precision_score(y_test, predictions, zero_division=0)
        recall = recall_score(y_test, predictions, zero_division=0)
        f1 = f1_score(y_test, predictions, zero_division=0)
        net_value = tp * 0.35 * 4800 - (tp + fp) * 500
        rows.append({
            "threshold": float(threshold),
            "tp": tp,
            "fp": fp,
            "fn": fn,
            "precision": precision,
            "recall": recall,
            "f1": f1,
            "net_value_inr": net_value,
        })

    threshold_df = pd.DataFrame(rows)
    table_path = OUTPUTS / "threshold_table.csv"
    threshold_df.to_csv(table_path, index=False)
    backup_output(table_path)

    best_net_row = threshold_df.loc[threshold_df["net_value_inr"].idxmax()]
    best_f1_row = threshold_df.loc[threshold_df["f1"].idxmax()]
    chosen = {
        "threshold": float(best_net_row["threshold"]),
        "net_value_inr": float(best_net_row["net_value_inr"]),
        "f1_optimal_threshold": float(best_f1_row["threshold"]),
        "net_value_at_f1_optimal_inr": float(
            best_f1_row["net_value_inr"]
        ),
    }
    chosen_path = OUTPUTS / "chosen_threshold.json"
    save_json(chosen, chosen_path)
    backup_output(chosen_path)

    double_cost_values = (
        threshold_df["tp"] * 0.35 * 4800
        - (threshold_df["tp"] + threshold_df["fp"]) * 1000
    )
    best_double_cost_index = double_cost_values.idxmax()

    print("\nTASK 5.1 — THRESHOLD TABLE")
    print(threshold_df.round(4).to_string(index=False))
    print("\nTASK 5.2 — CHOSEN THRESHOLDS")
    print(json.dumps(chosen, indent=4))
    print("DOUBLE CONTACT COST — BEST TESTED THRESHOLD:",
          threshold_df.loc[best_double_cost_index, "threshold"])
    print("DOUBLE CONTACT COST — MAXIMUM NET VALUE:",
          double_cost_values.loc[best_double_cost_index])


# ---------------------------------------------------------------------
# Task 6 — Coefficients and Churn Scores
# Step 6.1 — Save Logistic Regression Coefficients
# Step 6.2 — Generate Out-of-Fold Churn Scores
# ---------------------------------------------------------------------
def task_6_coefficients_and_oof(frame, X, y, X_train, y_train):
    coefficient_model = make_lr_pipeline()
    coefficient_model.fit(X_train, y_train)
    coefficients = coefficient_model.named_steps[
        "logisticregression"
    ].coef_[0]

    coefficient_df = pd.DataFrame({
        "feature": X.columns,
        "coefficient": coefficients,
    })
    coefficient_path = OUTPUTS / "lr_coefficients.csv"
    coefficient_df.to_csv(coefficient_path, index=False)
    backup_output(coefficient_path)

    cv = StratifiedKFold(n_splits=5, shuffle=True, random_state=42)
    oof_pipeline = make_lr_pipeline()
    oof_probabilities = cross_val_predict(
        oof_pipeline,
        X,
        y,
        cv=cv,
        method="predict_proba",
    )[:, 1]

    chosen_path = OUTPUTS / "chosen_threshold.json"
    with chosen_path.open("r", encoding="utf-8") as file:
        chosen_threshold = json.load(file)["threshold"]

    risk_bands = np.where(
        oof_probabilities >= chosen_threshold,
        "High",
        np.where(oof_probabilities >= chosen_threshold / 2, "Medium", "Low"),
    )
    scores_df = pd.DataFrame({
        "subscriber_id": frame["subscriber_id"],
        "churn_probability": np.round(oof_probabilities, 4),
        "risk_band": risk_bands,
    })

    scores_path = OUTPUTS / "churn_scores.csv"
    scores_df.to_csv(scores_path, index=False)
    backup_output(scores_path)

    summary = {
        "oof_roc_auc": round(float(roc_auc_score(y, oof_probabilities)), 4),
        "threshold": float(chosen_threshold),
        "rows_per_band": {},
        "churn_rate_per_band": {},
    }
    for band in ["High", "Medium", "Low"]:
        mask = scores_df["risk_band"] == band
        summary["rows_per_band"][band] = int(mask.sum())
        summary["churn_rate_per_band"][band] = round(float(y[mask].mean()), 4)

    summary_path = OUTPUTS / "churn_scores_summary.json"
    save_json(summary, summary_path)
    backup_output(summary_path)

    print("\nTASK 6.1 — LOGISTIC REGRESSION COEFFICIENTS")
    print(coefficient_df.round(4).to_string(index=False))
    print("\nTASK 6.2 — OUT-OF-FOLD CHURN SCORES")
    print(json.dumps(summary, indent=4))
    print("TOTAL SCORED SUBSCRIBERS:", len(scores_df))


def main():
    frame = load_features()
    X, y, X_train, X_test, y_train, y_test = task_1_split_and_baseline(frame)
    task_2_leakage_scan(frame)
    task_2_leakage_model_comparison(frame)
    task_3_model_comparison(X_train, y_train)
    task_4_imbalance(X_train, X_test, y_train, y_test)
    task_5_threshold(frame, X_train, X_test, y_train, y_test)
    task_6_coefficients_and_oof(frame, X, y, X_train, y_train)

    print("\nPART D SCRIPT EXECUTION FINISHED.")
    print("Outputs are saved under:", OUTPUTS)
    if DRIVE_ROOT.exists():
        print("Google Drive backup folder detected:", DRIVE_ROOT)
    else:
        print("Google Drive is not mounted; copy outputs after mounting Drive.")


if __name__ == "__main__":
    main()
