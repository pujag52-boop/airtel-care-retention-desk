# Part E — E5: Priority Queue and Queue Evaluation

import json
from pathlib import Path

import pandas as pd


PROJECT = Path(__file__).resolve().parent

# Load project inputs
extractions = pd.read_csv(
    PROJECT / "outputs" / "extraction_results.csv"
)

tickets = pd.read_csv(
    PROJECT / "data" / "clean" / "tickets.csv"
)

churn_scores = pd.read_csv(
    PROJECT / "outputs" / "churn_scores.csv"
)

features = pd.read_csv(
    PROJECT / "outputs" / "subscriber_features.csv"
)

# Keep only accepted extractions
accepted = extractions.loc[
    extractions["status"] == "accepted",
    ["ticket_id", "issue_type", "urgency"]
].copy()

# Attach ticket and subscriber information
queue_data = accepted.merge(
    tickets[["ticket_id", "subscriber_id", "created_at"]],
    on="ticket_id",
    how="inner",
    validate="one_to_one"
)

# Attach churn risk information
queue_data = queue_data.merge(
    churn_scores[
        ["subscriber_id", "risk_band", "churn_probability"]
    ],
    on="subscriber_id",
    how="left",
    validate="many_to_one"
)

# Attach actual churn outcome
queue_data = queue_data.merge(
    features[["subscriber_id", "churned"]].drop_duplicates(
        "subscriber_id"
    ),
    on="subscriber_id",
    how="left",
    validate="many_to_one"
)

# Check that all required records are available
assert len(accepted) == 293
assert len(queue_data) == 293
assert queue_data["risk_band"].notna().all()
assert queue_data["churned"].notna().all()

# Sort by urgency: urgent, normal, low
urgency_order = {
    "urgent": 0,
    "normal": 1,
    "low": 2
}

queue_data["urgency_order"] = (
    queue_data["urgency"].map(urgency_order)
)

assert queue_data["urgency_order"].notna().all()

# Queue 1: urgency only
urgency_only = queue_data.sort_values(
    ["urgency_order", "created_at", "ticket_id"],
    kind="stable"
).head(25).copy()

# Queue 2: urgency followed by risk band
risk_order = {
    "High": 0,
    "Medium": 1,
    "Low": 2
}

queue_data["risk_order"] = queue_data["risk_band"].map(
    risk_order
)

assert queue_data["risk_order"].notna().all()

risk_aware = queue_data.sort_values(
    [
        "urgency_order",
        "risk_order",
        "created_at",
        "ticket_id"
    ],
    kind="stable"
).head(25).copy()

# Save the risk-aware priority queue
priority_columns = [
    "ticket_id",
    "subscriber_id",
    "urgency",
    "issue_type",
    "risk_band",
    "churn_probability"
]

output_dir = PROJECT / "outputs"
output_dir.mkdir(parents=True, exist_ok=True)

priority_path = output_dir / "priority_queue.csv"

risk_aware[priority_columns].to_csv(
    priority_path,
    index=False
)

# Calculate churn rate using distinct subscribers
def subscriber_churn_rate(df):
    unique_subscribers = df.drop_duplicates("subscriber_id")
    return float(unique_subscribers["churned"].mean())


base_churn_rate = float(
    features.drop_duplicates("subscriber_id")["churned"].mean()
)

urgency_only_distinct = urgency_only[
    "subscriber_id"
].nunique()

risk_aware_distinct = risk_aware[
    "subscriber_id"
].nunique()

urgency_only_churn_rate = subscriber_churn_rate(
    urgency_only
)

risk_aware_churn_rate = subscriber_churn_rate(
    risk_aware
)

risk_aware_lift = (
    risk_aware_churn_rate / base_churn_rate
)

urgency_only_low_band_tickets = int(
    (urgency_only["risk_band"] == "Low").sum()
)

# Evaluation summary
evaluation = {
    "base_churn_rate": base_churn_rate,
    "urgency_only_distinct_subscribers": int(
        urgency_only_distinct
    ),
    "urgency_only_churn_rate": urgency_only_churn_rate,
    "risk_aware_distinct_subscribers": int(
        risk_aware_distinct
    ),
    "risk_aware_churn_rate": risk_aware_churn_rate,
    "risk_aware_lift": float(risk_aware_lift),
    "urgency_only_low_band_tickets": (
        urgency_only_low_band_tickets
    )
}

evaluation_path = output_dir / "queue_evaluation.json"

with open(evaluation_path, "w", encoding="utf-8") as file:
    json.dump(evaluation, file, indent=2)

print("PRIORITY QUEUE CREATED")
print("Accepted extractions:", len(accepted))
print("Urgency-only queue:", len(urgency_only))
print("Risk-aware queue:", len(risk_aware))

print("\nRISK-AWARE PRIORITY QUEUE:")
print(risk_aware[priority_columns].to_string(index=False))

print("\nQUEUE EVALUATION:")
print(json.dumps(evaluation, indent=2))

print("\nOUTPUT FILES:")
print("priority_queue.csv:", priority_path.exists())
print("queue_evaluation.json:", evaluation_path.exists())
