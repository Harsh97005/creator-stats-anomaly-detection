# What we'd do differently with more time

**The evaluation is too easy right now, and we know it.** The 100% precision/
recall result is real, but it's a fair-weather result: all 4 injected
anomalies sit comfortably above the detection thresholds (an 18% drop against
a 10% floor, a 60% engagement crash against a 35% floor). With more time we'd
add a second, harder test tier — anomalies injected right at or just below
the threshold boundary (e.g. an 11% follower drop, a 36% engagement dip) — to
find out where the detector actually starts missing things or false-alarming,
rather than reporting a clean score on cases we deliberately made detectable.

**More realistic noise modeling.** Our normal-creator simulation uses a single
mean-reverting noise process per creator. Real engagement data has structure
we're not modeling: day-of-week effects (weekend dips are common), occasional
genuine one-off spikes from a single viral post that *aren't* anomalous in the
"something's wrong" sense, and gradual trend changes (slow decline as an
account matures) that shouldn't be flagged as sudden anomalies. A detector
tuned only against our current noise model may be miscalibrated against real
data with those patterns.

**Per-niche and per-account-size threshold tuning.** Right now every creator
uses the same thresholds (10% follower move, 35% engagement drop), just
computed against each creator's *own* trailing history for the statistical
component. In practice, a 500K-follower account and a 20K-follower account
likely have meaningfully different natural volatility profiles, and different
content niches (e.g. gaming vs. beauty) may have different normal engagement
swing patterns. We'd want a labeled dataset of real historical anomalies
(confirmed by account managers) to actually tune this instead of guessing.

**A fourth anomaly type we didn't build:** gradual, slow decline (e.g. -2%/day
for two straight weeks) rather than a sudden single-day move. Our current
detectors are tuned for sudden shifts; a slow bleed would likely evade both
detectors as currently thresholded, since no single day crosses the bar. This
is a real, plausible failure mode worth a dedicated detector (e.g. a trend
slope test over a longer window) rather than an extension of the existing two.

**Confidence scores, not just booleans.** Right now a day is either flagged or
not. A more useful version would output a continuous anomaly score (e.g. how
many standard deviations past the threshold) so account managers can triage —
a flag that's 2x over threshold probably deserves more urgency than one that
barely crossed it.

**Multi-signal corroboration.** A follower drop that coincides with an
engagement crash on the same day is a much stronger signal than either alone
(possibly account compromise or platform-wide issue vs. a bought-follower
purge that happens to land near noise). We didn't build cross-signal logic
in this prototype; it's a natural next layer once single-signal detection is
solid.
