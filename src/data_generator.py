"""
Generates simulated daily creator-stat snapshots.

Produces:
  data/creator_stats.csv   -- {creatorId, date, followerCount, engagementRate}
  data/ground_truth.json   -- which creators/days have an injected anomaly, and what kind

Design notes:
- 12 creators, 45 days each (comfortably above the 10 creators / 30 days minimum).
- 8 creators behave "normally": gentle organic follower growth (small positive daily
  drift + noise) and engagement rate that fluctuates in a stable band around a
  per-creator baseline.
- 4 creators each get exactly one injected anomaly, covering all three anomaly types
  named in the brief, plus a second follower-drop case at a different magnitude/context
  so the detector has to generalize rather than key off one hardcoded scenario:
    - creator_004: sudden follower drop (~-18% in one day)          -> "follower_drop"
    - creator_007: engagement-rate crash (~-60% over 4 days)        -> "engagement_crash"
    - creator_010: suspicious follower spike (~+27% in one day)     -> "follower_spike"
    - creator_012: sudden follower drop (~-22% in one day, on a
      creator with naturally higher day-to-day volatility)          -> "follower_drop"
"""

import json
import os
import random
from datetime import date, timedelta

import numpy as np
import pandas as pd

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
DATA_DIR = os.path.join(SCRIPT_DIR, "..", "data")
os.makedirs(DATA_DIR, exist_ok=True)

random.seed(42)
np.random.seed(42)

N_DAYS = 45
START_DATE = date(2026, 5, 1)
DATES = [START_DATE + timedelta(days=i) for i in range(N_DAYS)]

# (creatorId, niche, starting_followers, baseline_engagement_rate, daily_volatility)
CREATORS = [
    ("creator_001", "beauty",   82_000, 0.034, 0.006),
    ("creator_002", "fitness",  145_000, 0.028, 0.005),
    ("creator_003", "gaming",   310_000, 0.041, 0.007),
    ("creator_004", "beauty",   54_000, 0.037, 0.006),   # -> follower_drop
    ("creator_005", "travel",   98_000, 0.031, 0.005),
    ("creator_006", "fashion",  220_000, 0.026, 0.006),
    ("creator_007", "fitness",  76_000, 0.033, 0.005),   # -> engagement_crash
    ("creator_008", "food",     61_000, 0.045, 0.007),
    ("creator_009", "gaming",   402_000, 0.039, 0.006),
    ("creator_010", "fashion",  135_000, 0.030, 0.006),  # -> follower_spike
    ("creator_011", "travel",   47_000, 0.036, 0.007),
    ("creator_012", "beauty",   89_000, 0.032, 0.012),   # naturally noisier account -> follower_drop
]

ground_truth = []


def simulate_normal_followers(start, days, volatility):
    """Gentle organic growth: small positive drift + daily noise."""
    vals = [start]
    for _ in range(1, days):
        drift = np.random.normal(0.0015, volatility)  # ~0.15% avg daily growth
        vals.append(max(0, vals[-1] * (1 + drift)))
    return vals


def simulate_normal_engagement(baseline, days, volatility):
    """Engagement rate wobbling around a stable baseline, mean-reverting.

    Noise magnitude is tuned so the stationary (long-run) relative std of the
    series lands around 8-12% of baseline -- realistic day-to-day organic
    fluctuation -- rather than the 20%+ relative swings a naive noise term
    would produce once mean-reversion amplifies it.
    """
    vals = [baseline]
    for _ in range(1, days):
        noise = np.random.normal(0, volatility * 0.25)
        reversion = 0.15 * (baseline - vals[-1])  # pull back toward baseline
        vals.append(max(0.002, vals[-1] + reversion + noise))
    return vals


def inject_follower_drop(followers, drop_day_idx, pct_drop):
    followers = followers.copy()
    followers[drop_day_idx] = followers[drop_day_idx - 1] * (1 - pct_drop)
    # subsequent days continue growing from the new, lower base
    for i in range(drop_day_idx + 1, len(followers)):
        drift = np.random.normal(0.0015, 0.006)
        followers[i] = max(0, followers[i - 1] * (1 + drift))
    return followers


def inject_follower_spike(followers, spike_day_idx, pct_spike):
    followers = followers.copy()
    followers[spike_day_idx] = followers[spike_day_idx - 1] * (1 + pct_spike)
    for i in range(spike_day_idx + 1, len(followers)):
        drift = np.random.normal(0.0015, 0.006)
        followers[i] = max(0, followers[i - 1] * (1 + drift))
    return followers


def inject_engagement_crash(engagement, crash_start_idx, crash_len, total_pct_drop):
    engagement = engagement.copy()
    base = engagement[crash_start_idx - 1]
    target = base * (1 - total_pct_drop)
    # ramp down over crash_len days, then stay depressed with normal noise around the new low
    for step, i in enumerate(range(crash_start_idx, crash_start_idx + crash_len), start=1):
        frac = step / crash_len
        engagement[i] = base + (target - base) * frac + np.random.normal(0, 0.001)
    for i in range(crash_start_idx + crash_len, len(engagement)):
        noise = np.random.normal(0, 0.001)
        reversion = 0.1 * (target - engagement[i - 1])
        engagement[i] = max(0.002, engagement[i - 1] + reversion + noise)
    return engagement


rows = []

for creator_id, niche, start_followers, baseline_er, vol in CREATORS:
    followers = simulate_normal_followers(start_followers, N_DAYS, vol)
    engagement = simulate_normal_engagement(baseline_er, N_DAYS, vol)

    if creator_id == "creator_004":
        drop_idx = 25
        pct = 0.18
        followers = inject_follower_drop(followers, drop_idx, pct)
        ground_truth.append({
            "creatorId": creator_id,
            "anomalyType": "follower_drop",
            "date": str(DATES[drop_idx]),
            "magnitude": f"-{pct*100:.0f}% single-day follower drop",
        })

    elif creator_id == "creator_007":
        crash_start = 20
        crash_len = 4
        pct = 0.60
        engagement = inject_engagement_crash(engagement, crash_start, crash_len, pct)
        ground_truth.append({
            "creatorId": creator_id,
            "anomalyType": "engagement_crash",
            "date": str(DATES[crash_start]),
            "endDate": str(DATES[crash_start + crash_len - 1]),
            "magnitude": f"-{pct*100:.0f}% engagement rate crash over {crash_len} days",
        })

    elif creator_id == "creator_010":
        spike_idx = 30
        pct = 0.27
        followers = inject_follower_spike(followers, spike_idx, pct)
        ground_truth.append({
            "creatorId": creator_id,
            "anomalyType": "follower_spike",
            "date": str(DATES[spike_idx]),
            "magnitude": f"+{pct*100:.0f}% single-day follower spike",
        })

    elif creator_id == "creator_012":
        drop_idx = 15
        pct = 0.22
        followers = inject_follower_drop(followers, drop_idx, pct)
        ground_truth.append({
            "creatorId": creator_id,
            "anomalyType": "follower_drop",
            "date": str(DATES[drop_idx]),
            "magnitude": f"-{pct*100:.0f}% single-day follower drop (high-volatility account)",
        })

    for i, d in enumerate(DATES):
        rows.append({
            "creatorId": creator_id,
            "date": str(d),
            "followerCount": int(round(followers[i])),
            "engagementRate": round(engagement[i], 5),
        })

df = pd.DataFrame(rows)
df.to_csv(os.path.join(DATA_DIR, "creator_stats.csv"), index=False)

with open(os.path.join(DATA_DIR, "ground_truth.json"), "w") as f:
    json.dump(ground_truth, f, indent=2)

print(f"Generated {len(df)} rows for {len(CREATORS)} creators over {N_DAYS} days.")
print(f"Injected {len(ground_truth)} anomalies:")
for g in ground_truth:
    print(f"  - {g['creatorId']}: {g['anomalyType']} on {g['date']} ({g['magnitude']})")
