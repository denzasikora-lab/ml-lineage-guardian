# 90-second demo narration

These six paragraphs take roughly one minute at a natural presentation pace. Pause briefly on each result card so the visual evidence remains readable.

## 1. Freshness SLO breach

First, authorizations arrive 132 minutes late versus a 15-minute SLO. Guardian follows lineage to stale payment velocity, features, and fraud scoring, then tells us to pause publishing and backfill only the missing window.

## 2. Online/offline desync

Second, the offline velocity is 18 but online serving returns 7. Guardian detects training-serving skew, pauses the feature group, refreshes it, and requires parity before scoring resumes.

## 3. Duplicate replay

Third, 124 expected authorizations become 248 because a retry replays the window. Guardian identifies duplicate IDs, prevents inflated-velocity false positives, and rebuilds the window after deduplication.

## 4. Partial backfill

Fourth, a two-hour backfill stops at 11:17, leaving forty-three minutes unrepaired. Guardian scopes the missing interval precisely, keeps publication closed, and resumes only after coverage and parity pass.

## 5. Late events

Fifth, a 09:57 event arrives after windows through 10:09 were finalized. Guardian recomputes only affected windows, restores event-time correctness, and revalidates source order before republishing.

## 6. Stale lineage

Finally, the pipeline serves fraud_risk_v3 while the catalog still lists v2. Guardian marks lineage confidence degraded, refreshes DataHub metadata, then repeats impact analysis using the verified served model.
