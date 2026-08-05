-- Targeted backfill for synthetic finding F-01.
BEGIN;
DELETE FROM analytics.payment_velocity_15m
WHERE window_start >= TIMESTAMP '2026-08-05 10:00:00+00'
  AND window_start < TIMESTAMP '2026-08-05 12:12:00+00';
INSERT INTO analytics.payment_velocity_15m (window_start, account_id, authorization_count_15m)
SELECT date_bin(INTERVAL '15 minutes', event_time, TIMESTAMP '2000-01-01 00:00:00+00'), account_id, COUNT(*)
FROM payments.prod.authorizations
WHERE event_time >= TIMESTAMP '2026-08-05 10:00:00+00' AND event_time < TIMESTAMP '2026-08-05 12:12:00+00'
GROUP BY 1, 2;
COMMIT;
