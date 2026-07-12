"""
Thin demo interface.

Usage:
    python3 demo.py                  # generates a chart for every creator
    python3 demo.py --creator creator_007   # chart + printed table for one creator
    python3 demo.py --table-only --creator creator_004   # just the printed table, no chart

For each creator, produces a two-panel chart (follower count + engagement rate
over time) in results/charts/{creatorId}.png, with any detected anomaly
clearly marked with a red marker and label.
"""

import argparse
import os

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import pandas as pd

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
DATA_DIR = os.path.join(SCRIPT_DIR, "..", "data")
RESULTS_DIR = os.path.join(SCRIPT_DIR, "..", "results")
CHARTS_DIR = os.path.join(RESULTS_DIR, "charts")
os.makedirs(CHARTS_DIR, exist_ok=True)


def load_data():
    stats = pd.read_csv(os.path.join(DATA_DIR, "creator_stats.csv"), parse_dates=["date"])
    flags_path = os.path.join(RESULTS_DIR, "anomaly_flags.csv")
    flags = pd.read_csv(flags_path) if os.path.exists(flags_path) else pd.DataFrame(
        columns=["creatorId", "date", "metric", "anomalyType", "value", "pctChange", "threshold"]
    )
    if not flags.empty:
        flags["date"] = pd.to_datetime(flags["date"])
    return stats, flags


def print_table(creator_id, stats, flags):
    g = stats[stats["creatorId"] == creator_id].sort_values("date")
    creator_flags = flags[flags["creatorId"] == creator_id]
    flagged_dates = set(creator_flags["date"].dt.strftime("%Y-%m-%d")) if not creator_flags.empty else set()

    print(f"\n=== {creator_id} ===")
    print(f"{'Date':<12} {'Followers':>10} {'EngRate':>9}   Flag")
    print("-" * 45)
    for _, row in g.iterrows():
        date_str = row["date"].strftime("%Y-%m-%d")
        marker = ""
        if date_str in flagged_dates:
            atype = creator_flags[creator_flags["date"].dt.strftime("%Y-%m-%d") == date_str]["anomalyType"].iloc[0]
            marker = f"  <-- {atype.upper()}"
        print(f"{date_str:<12} {int(row['followerCount']):>10,} {row['engagementRate']:>9.4f}{marker}")


def make_chart(creator_id, stats, flags):
    g = stats[stats["creatorId"] == creator_id].sort_values("date")
    creator_flags = flags[flags["creatorId"] == creator_id]

    fig, (ax1, ax2) = plt.subplots(2, 1, figsize=(9, 6), sharex=True)

    ax1.plot(g["date"], g["followerCount"], color="#2b6cb0", linewidth=1.5)
    ax1.set_ylabel("Follower Count")
    ax1.set_title(f"{creator_id} — Daily Stats with Detected Anomalies")

    ax2.plot(g["date"], g["engagementRate"], color="#38a169", linewidth=1.5)
    ax2.set_ylabel("Engagement Rate")
    ax2.set_xlabel("Date")

    for _, flag in creator_flags.iterrows():
        target_ax = ax1 if flag["metric"] == "followerCount" else ax2
        y_series = g["followerCount"] if flag["metric"] == "followerCount" else g["engagementRate"]
        match_row = g[g["date"] == flag["date"]]
        y_val = match_row[flag["metric"]].iloc[0] if not match_row.empty else y_series.iloc[-1]
        target_ax.scatter([flag["date"]], [y_val], color="red", zorder=5, s=70, marker="X")
        target_ax.annotate(
            flag["anomalyType"].replace("_", " "),
            xy=(flag["date"], y_val),
            xytext=(10, 10),
            textcoords="offset points",
            fontsize=8,
            color="red",
        )

    fig.autofmt_xdate()
    plt.tight_layout()
    out_path = os.path.join(CHARTS_DIR, f"{creator_id}.png")
    fig.savefig(out_path, dpi=130)
    plt.close(fig)
    return out_path


def main():
    parser = argparse.ArgumentParser(description="Creator stats anomaly demo")
    parser.add_argument("--creator", type=str, default=None, help="creatorId to focus on")
    parser.add_argument("--table-only", action="store_true", help="skip chart generation")
    args = parser.parse_args()

    stats, flags = load_data()
    creator_ids = [args.creator] if args.creator else sorted(stats["creatorId"].unique())

    for cid in creator_ids:
        print_table(cid, stats, flags)
        if not args.table_only:
            path = make_chart(cid, stats, flags)
            print(f"  [chart saved to {path}]")


if __name__ == "__main__":
    main()
