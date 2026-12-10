# Part C – Task 5, Step 5.1: Create Three Chart Functions

import matplotlib
matplotlib.use("Agg")

import matplotlib.pyplot as plt
import pandas as pd


def chart_city_bar(tickets):
    closed = tickets.loc[tickets["resolution_hours"].notna()].copy()

    cities = ["Bengaluru", "Delhi", "Hyderabad", "Mumbai"]

    city_means = (
        closed[closed["city"].isin(cities)]
        .groupby("city")["resolution_hours"]
        .mean()
        .reindex(cities)
    )

    fig, ax = plt.subplots(figsize=(9, 5))
    city_means.plot(kind="bar", ax=ax)

    ax.set_title("Mean Resolution Hours Across 4 Metro Cities")
    ax.set_xlabel("City")
    ax.set_ylabel("Mean Resolution Hours")
    ax.set_ylim(bottom=0)

    return fig


def chart_resolution_hist(tickets):
    closed = tickets.loc[tickets["resolution_hours"].notna()]

    fig, ax = plt.subplots(figsize=(9, 5))
    ax.hist(closed["resolution_hours"], bins=20)

    ax.set_title(
        f"Distribution of Resolution Hours (n={len(closed)})"
    )
    ax.set_xlabel("Resolution Hours")
    ax.set_ylabel("Number of Tickets")

    return fig


def chart_corr_heatmap(features):
    numeric_features = features.select_dtypes(include="number")
    correlation = numeric_features.corr()

    fig, ax = plt.subplots(figsize=(11, 8))
    image = ax.imshow(correlation, cmap="coolwarm", vmin=-1, vmax=1)

    ax.set_xticks(range(len(correlation.columns)))
    ax.set_yticks(range(len(correlation.columns)))

    ax.set_xticklabels(correlation.columns, rotation=90)
    ax.set_yticklabels(correlation.columns)

    ax.set_title(
        f"Subscriber Feature Correlations ({len(correlation.columns)} Features)"
    )

    fig.colorbar(image, ax=ax, label="Correlation")
    fig.tight_layout()

    return fig
