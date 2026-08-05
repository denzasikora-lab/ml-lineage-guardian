-- Generated production guardrail for synthetic finding Q-01.
-- 365 is the approved training-median fallback in this deterministic fixture.
CREATE OR REPLACE VIEW analytics.payment_risk_events_guarded AS
SELECT
  transaction_id,
  account_id,
  COALESCE(account_age_days, 365) AS account_age_days,
  CASE WHEN account_age_days IS NULL THEN TRUE ELSE FALSE END AS account_age_days_imputed
FROM payments.prod.transaction_events;

-- Keep this guardrail until the source remains below the 0.1% null-rate SLO
-- for one release window and fraud_risk_v2 feature validation passes.
