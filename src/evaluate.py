"""
Evaluates anomaly_detector.py output against the known-injected ground truth.

Matching rule: a detected flag counts as a True Positive for a ground-truth
anomaly if it's the same creator, the same anomaly type, and the flagged date
falls within TOLERANCE_DAYS of the injected date (or within the injected
[date, endDate] window for multi-day engagement crashes). This tolerance
exists because a detector legitimately might flag a sustained crash a day or
two after it started, once enough evidence has accumulated -- that's still a
correct catch, not a miss.

Any ground-truth anomaly with no matching flag -> False Negative.
Any flag that doesn't match a ground-truth anomaly (any creator/day the
generator did NOT inject an anomaly into) -> False Positive.

Writes results/evaluation_results.csv (one row per ground-truth anomaly plus a
row per unmatched false-positive flag) and prints a summary.
"""

import json
import os
from datetime import datetime, timedelta

import pandas as pd

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
DATA_DIR = os.path.join(SCRIPT_DIR, "..", "data")
RESULTS_DIR = os.path.join(SCRIPT_DIR, "..", "results")

TOLERANCE_DAYS = 2  # a flag within +/- this many days of the injected date counts as a hit


def parse_date(s):
    return datetime.strptime(s, "%Y-%m-%d").date()


def main():
    with open(os.path.join(DATA_DIR, "ground_truth.json")) as f:
        ground_truth = json.load(f)

    flags_df = pd.read_csv(os.path.join(RESULTS_DIR, "anomaly_flags.csv"))

    matched_flag_indices = set()
    eval_rows = []

    for gt in ground_truth:
        gt_start = parse_date(gt["date"])
        gt_end = parse_date(gt.get("endDate", gt["date"]))
        window_start = gt_start - timedelta(days=TOLERANCE_DAYS)
        window_end = gt_end + timedelta(days=TOLERANCE_DAYS)

        match = None
        for idx, row in flags_df.iterrows():
            if idx in matched_flag_indices:
                continue
            if row["creatorId"] != gt["creatorId"]:
                continue
            if row["anomalyType"] != gt["anomalyType"]:
                continue
            flag_date = parse_date(row["date"])
            if window_start <= flag_date <= window_end:
                match = row
                matched_flag_indices.add(idx)
                break

        eval_rows.append({
            "creatorId": gt["creatorId"],
            "anomalyType": gt["anomalyType"],
            "injectedDate": gt["date"],
            "magnitude": gt["magnitude"],
            "result": "TRUE_POSITIVE" if match is not None else "FALSE_NEGATIVE",
            "detectedDate": match["date"] if match is not None else None,
            "detectedPctChange": match["pctChange"] if match is not None else None,
        })

    # any flag not matched to a ground-truth anomaly is a false positive
    for idx, row in flags_df.iterrows():
        if idx not in matched_flag_indices:
            eval_rows.append({
                "creatorId": row["creatorId"],
                "anomalyType": row["anomalyType"],
                "injectedDate": None,
                "magnitude": None,
                "result": "FALSE_POSITIVE",
                "detectedDate": row["date"],
                "detectedPctChange": row["pctChange"],
            })

    eval_df = pd.DataFrame(eval_rows)
    out_path = os.path.join(RESULTS_DIR, "evaluation_results.csv")
    eval_df.to_csv(out_path, index=False)

    n_gt = len(ground_truth)
    n_tp = (eval_df["result"] == "TRUE_POSITIVE").sum()
    n_fn = (eval_df["result"] == "FALSE_NEGATIVE").sum()
    n_fp = (eval_df["result"] == "FALSE_POSITIVE").sum()

    # normal (non-anomalous) creator-days that were correctly left unflagged
    stats_df = pd.read_csv(os.path.join(DATA_DIR, "creator_stats.csv"))
    total_creator_days = len(stats_df)
    n_tn = total_creator_days - n_tp - n_fn - n_fp  # everything else was correctly quiet

    recall = n_tp / n_gt if n_gt else float("nan")
    precision = n_tp / (n_tp + n_fp) if (n_tp + n_fp) else float("nan")
    fp_rate_per_creator_day = n_fp / total_creator_days

    print("=== Evaluation Summary ===")
    print(f"Injected anomalies (ground truth): {n_gt}")
    print(f"True Positives (caught):            {n_tp}")
    print(f"False Negatives (missed):            {n_fn}")
    print(f"False Positives (incorrectly flagged normal behavior): {n_fp}")
    print(f"Recall (catch rate):                 {recall:.1%}")
    print(f"Precision:                            {precision:.1%}" if n_tp + n_fp else "Precision: n/a (no flags)")
    print(f"False-positive rate (per creator-day): {fp_rate_per_creator_day:.4%} "
          f"({n_fp} / {total_creator_days} creator-days)")
    print(f"\nWritten to {out_path}")


if __name__ == "__main__":
    main()
