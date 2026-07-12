# Creator Stats Anomaly Detection — Prototype

A standalone prototype that detects abnormal shifts in a creator's daily stats:
sudden follower drops, engagement-rate crashes, and suspicious follower spikes
(e.g. bought followers). Built for the "AI/ML Challenge — Option C."

## What's here

```
option-c-anomaly-detection/
├── src/
│   ├── data_generator.py     # simulates 45 days of daily stats for 12 creators, injects 4 anomalies
│   ├── anomaly_detector.py   # detects follower drops/spikes and engagement-rate crashes
│   ├── evaluate.py           # scores detector output against known-injected ground truth
│   └── demo.py               # CLI table + PNG chart per creator, anomalies marked
├── data/
│   ├── creator_stats.csv     # generated: {creatorId, date, followerCount, engagementRate}
│   └── ground_truth.json     # generated: which creator/day/type each injected anomaly is
├── results/
│   ├── anomaly_flags.csv     # generated: what the detector flagged
│   ├── evaluation_results.csv # generated: TP/FN/FP scoring, one row per case
│   └── charts/                # generated: one PNG per creator
├── INTEGRATION.md            # how this would plug into a real production system
├── FUTURE_WORK.md            # what we'd do with more time
└── requirements.txt
```

## Setup

Requires Python 3.10+.

```bash
cd option-c-anomaly-detection
pip install -r requirements.txt
```

## Run (in order — each step reads the previous step's output)

```bash
python3 src/data_generator.py     # writes data/creator_stats.csv, data/ground_truth.json
python3 src/anomaly_detector.py   # writes results/anomaly_flags.csv
python3 src/evaluate.py           # writes results/evaluation_results.csv, prints summary
python3 src/demo.py               # writes results/charts/*.png, prints a table per creator
```

To inspect a single creator instead of all 12:

```bash
python3 src/demo.py --creator creator_007            # table + chart
python3 src/demo.py --creator creator_007 --table-only  # table only, no chart
```

Everything is regenerated from the fixed random seed (`42`) in `data_generator.py`,
so re-running the pipeline reproduces the exact same data, flags, and scores shown
below.

## The simulated data

12 creators, 45 days each (540 creator-days total). 8 creators
behave normally: gentle organic follower growth with realistic day-to-day noise, and
an engagement rate that fluctuates in a stable band (~5-10% relative std) around a
per-creator baseline. 4 creators each get exactly one injected anomaly:

| Creator | Anomaly | Details |
|---|---|---|
| `creator_004` | Follower drop | -18% in a single day |
| `creator_007` | Engagement crash | -60% over 4 days (ramped decline) |
| `creator_010` | Follower spike | +27% in a single day |
| `creator_012` | Follower drop | -22% in a single day, on a creator with naturally higher baseline volatility (stress-tests whether the detector adapts per-creator rather than using one global threshold) |

## How detection works

**Follower drops/spikes:** for each day, compute the day-over-day % change in
follower count. Flag it if it exceeds *both* an absolute floor (10%) and a
per-creator statistical bar (that creator's own trailing mean-absolute-change
plus 3 standard deviations, computed over their last 10 days). Using the
creator's *own* recent history — not a single global threshold — is what lets
`creator_012` (a naturally noisier account) avoid false alarms on normal days
while still catching its real drop.

**Engagement-rate crashes:** compare a short recent window (last 3 days,
smoothed) against a longer trailing baseline window (10 days) that ends right
before the recent window starts. Flag the first day the recent average falls
35%+ below the baseline, then suppress repeat flags while it stays depressed
so a single crash is reported once, not once-per-day-it's-still-low.

Exact thresholds and the reasoning behind them are documented as comments in
`src/anomaly_detector.py`.

## Evaluation results

Run against the 4 injected anomalies and the 8 normal creators (540 total
creator-days):

| Metric | Result |
|---|---|
| True Positives (anomalies caught) | 4 / 4 |
| False Negatives (anomalies missed) | 0 |
| False Positives (normal days incorrectly flagged) | 0 |
| Recall | 100% |
| Precision | 100% |
| False-positive rate | 0 / 540 creator-days |

Full row-by-row scoring is in `results/evaluation_results.csv`.

**Honest caveat:** this is a clean score on synthetic data where the injected
anomalies are comfortably above the detection thresholds (e.g. an 18% drop
against a 10% floor). See `FUTURE_WORK.md` for what a harder, more realistic
test would look like and why a 100% score here shouldn't be read as "solved."

## Demo output

`src/demo.py` prints a per-creator table (date, followers, engagement rate,
flag if any) and saves a two-panel chart per creator to `results/charts/`,
with any detected anomaly marked with a red X and label. See
`results/charts/creator_007.png` for the clearest example (the engagement
crash is visually obvious).
