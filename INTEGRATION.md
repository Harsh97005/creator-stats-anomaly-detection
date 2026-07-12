# Integration: from prototype to production

## Where this would run

Anomaly detection is naturally a **scheduled batch job**, not something
triggered by a live user request. The realistic trigger is: once a day, after
that day's creator stats have been pulled in from each platform's API (or from
whatever ingestion pipeline the CRM already has for refreshing follower/
engagement numbers), a job runs the detector over each managed creator's
recent history and writes out any new flags. A nightly cron job / scheduled
Lambda / Airflow DAG task — whatever the existing ingestion pipeline already
uses for its daily refresh — is the natural home, run immediately after that
day's snapshot lands.

It should *not* be triggered per-page-view or per-request; the detection
logic needs a window of history to compare against, and running it more than
once a day on the same data wastes compute without adding value (stats don't
change intra-day at the granularity we're monitoring).

## What needs to exist first

The one piece of infrastructure this prototype assumes but doesn't build: **a
table that stores a daily snapshot of each creator's stats over time**, not
just the current/latest values. Most CRMs default to storing only "current
follower count" as a field on the creator record, overwriting it on each
refresh — that's enough for Option A (match scoring) but not for this, since
detecting a *drop* or *crash* requires comparing today against a recent
history, not just today's number in isolation.

Minimum schema needed:
```
creator_stat_snapshots(creatorId, date, followerCount, engagementRate)
```
This is exactly the shape used in this prototype's `data/creator_stats.csv` —
so the transition is mostly "point the detector at a real table instead of a
CSV," not a redesign.

Beyond that:
- **A place to write flags** — a `creator_anomaly_flags` table (or reuse of an
  existing notifications/activity-log table) so flags persist and can be
  displayed in the agency's dashboard, not just logged to stdout.
- **A notification path** — however the CRM already alerts account managers
  (email, in-app notification, Slack integration) so a flag actually reaches
  a human, since the whole point is surfacing something that needs attention.

## Minimum viable version vs. a more ambitious version

**Minimum viable:**
- Daily scheduled job runs the detector (as-is, roughly) against each managed
  creator's trailing ~2 weeks of stored snapshots.
- New flags get written to a flags table and shown as a badge/indicator next
  to the creator in the existing CRM UI — no new UI needed beyond that badge.
- An account manager sees the badge next time they open that creator's
  profile. No proactive push notification yet.

**More ambitious version:**
- Real-time or near-real-time ingestion (e.g. webhook-driven where the
  platform API supports it) rather than a once-daily batch, so a follower
  purge is caught within hours, not up to a day later.
- Proactive notifications (email/Slack) pushed to the assigned account
  manager the moment a flag is written, with the chart shown in this
  prototype embedded directly in the notification.
- A feedback loop: let account managers mark a flag as "false alarm" or
  "real issue, resolved," and use that labeled data to retune thresholds
  per-niche or per-creator over time rather than relying on the fixed
  thresholds in this prototype.
- Extending the anomaly types beyond the three here — e.g. detecting a sudden
  drop in *posting frequency*, which often precedes or accompanies the stat
  anomalies this prototype already looks for.
