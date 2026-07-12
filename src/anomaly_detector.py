"""
Anomaly detection over creator daily-stat time series.

Two independent detectors, run per creator:

1. Follower drop/spike detector (day-over-day % change)
   For each day, compute the day-over-day % change in follower count. Compare it
   against that SAME creator's own trailing baseline (mean + std of their recent
   % changes), not a global constant -- different creators have different natural
   volatility (see creator_012, deliberately noisier, in the generator).

   A day is flagged if BOTH:
     a) |pct_change| exceeds an absolute floor (ABS_FOLLOWER_THRESHOLD), so we
        don't flag accounts whose baseline volatility is itself tiny, and
     b) |pct_change| exceeds (trailing mean_abs_change + Z * trailing std),
        a per-creator statistical bar.
   Requiring both avoids two failure modes: a pure z-score test would flag
   ordinary noise on very stable accounts, while a pure absolute-threshold test
   would flag naturally volatile accounts too often.

2. Engagement-rate crash detector (sustained relative decline)
   Compare a short recent window (last CRASH_RECENT_WINDOW days, smoothed) against
   a longer trailing baseline window that ends before the recent window starts.
   Flag the day the recent smoothed average first crosses more than
   CRASH_DROP_THRESHOLD below the baseline, so a crash is reported once, on the
   day it becomes detectable, rather than on every day it stays low.

Output: results/anomaly_flags.csv with one row per detected anomaly-day.
"""

import os

import numpy as np
import pandas as pd

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
DATA_DIR = os.path.join(SCRIPT_DIR, "..", "data")
RESULTS_DIR = os.path.join(SCRIPT_DIR, "..", "results")
os.makedirs(RESULTS_DIR, exist_ok=True)

# --- tunable thresholds -----------------------------------------------------
FOLLOWER_BASELINE_WINDOW = 10   # trailing days used to build each creator's own baseline
ABS_FOLLOWER_THRESHOLD = 0.10   # absolute floor: never flag below a 10% single-day move
Z_MULTIPLIER = 3.0              # statistical bar: mean_abs_change + Z * std

CRASH_RECENT_WINDOW = 3         # smoothed "current" engagement level
CRASH_BASELINE_WINDOW = 10      # trailing baseline window, ending before the recent window
CRASH_DROP_THRESHOLD = 0.35     # flag if recent avg is 35%+ below baseline
MIN_HISTORY_DAYS = 12           # don't attempt detection until this much history exists
# -----------------------------------------------------------------------------


def detect_follower_anomalies(g: pd.DataFrame) -> list:
    g = g.reset_index(drop=True)
    followers = g["followerCount"].astype(float).values
    dates = g["date"].values
    pct_change = np.zeros(len(followers))
    pct_change[1:] = (followers[1:] - followers[:-1]) / np.maximum(followers[:-1], 1)

    flags = []
    for i in range(MIN_HISTORY_DAYS, len(followers)):
        window = pct_change[max(0, i - FOLLOWER_BASELINE_WINDOW):i]
        if len(window) < 5:
            continue
        mean_abs = np.mean(np.abs(window))
        std = np.std(window)
        stat_bar = mean_abs + Z_MULTIPLIER * std
        threshold = max(ABS_FOLLOWER_THRESHOLD, stat_bar)

        change = pct_change[i]
        if abs(change) >= threshold:
            anomaly_type = "follower_spike" if change > 0 else "follower_drop"
            flags.append({
                "creatorId": g["creatorId"].iloc[0],
                "date": dates[i],
                "metric": "followerCount",
                "anomalyType": anomaly_type,
                "value": followers[i],
                "pctChange": round(change, 4),
                "threshold": round(threshold, 4),
            })
    return flags


def detect_engagement_crashes(g: pd.DataFrame) -> list:
    g = g.reset_index(drop=True)
    er = g["engagementRate"].astype(float).values
    dates = g["date"].values

    flags = []
    already_flagged_recently = -999
    for i in range(MIN_HISTORY_DAYS, len(er)):
        recent_start = i - CRASH_RECENT_WINDOW + 1
        baseline_end = recent_start
        baseline_start = max(0, baseline_end - CRASH_BASELINE_WINDOW)
        if baseline_end - baseline_start < 5:
            continue

        recent_avg = np.mean(er[recent_start:i + 1])
        baseline_avg = np.mean(er[baseline_start:baseline_end])
        if baseline_avg <= 0:
            continue

        drop = (baseline_avg - recent_avg) / baseline_avg
        if drop >= CRASH_DROP_THRESHOLD:
            # only report the first day the crash becomes detectable; suppress
            # repeat flags for the following days while it's still depressed
            if i - already_flagged_recently > CRASH_RECENT_WINDOW:
                flags.append({
                    "creatorId": g["creatorId"].iloc[0],
                    "date": dates[i],
                    "metric": "engagementRate",
                    "anomalyType": "engagement_crash",
                    "value": round(recent_avg, 5),
                    "pctChange": round(-drop, 4),
                    "threshold": round(-CRASH_DROP_THRESHOLD, 4),
                })
            already_flagged_recently = i
    return flags


def run_detection(csv_path: str) -> pd.DataFrame:
    df = pd.read_csv(csv_path, parse_dates=["date"])
    df = df.sort_values(["creatorId", "date"])

    all_flags = []
    for creator_id, g in df.groupby("creatorId"):
        all_flags.extend(detect_follower_anomalies(g))
        all_flags.extend(detect_engagement_crashes(g))

    flags_df = pd.DataFrame(all_flags)
    if not flags_df.empty:
        flags_df["date"] = pd.to_datetime(flags_df["date"]).dt.strftime("%Y-%m-%d")
        flags_df = flags_df.sort_values(["creatorId", "date"]).reset_index(drop=True)
    return flags_df


if __name__ == "__main__":
    stats_path = os.path.join(DATA_DIR, "creator_stats.csv")
    flags_df = run_detection(stats_path)
    out_path = os.path.join(RESULTS_DIR, "anomaly_flags.csv")
    flags_df.to_csv(out_path, index=False)

    print(f"Detected {len(flags_df)} anomaly-days.")
    if not flags_df.empty:
        for _, row in flags_df.iterrows():
            print(f"  - {row['creatorId']} | {row['date']} | {row['anomalyType']} "
                  f"| pctChange={row['pctChange']:+.1%} (threshold {row['threshold']:+.1%})")
    print(f"\nWritten to {out_path}")
