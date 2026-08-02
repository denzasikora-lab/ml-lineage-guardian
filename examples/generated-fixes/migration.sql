-- Generated remediation for synthetic finding C-01.
-- Preserve the existing output contract for one release while consumers migrate.
CREATE OR REPLACE VIEW analytics.orders_raw_compat AS
SELECT
  order_id,
  customer_id,
  tenure_days,
  tenure_days AS customer_tenure_days
FROM warehouse.prod.orders_raw;

-- Follow-up migration, only after downstream contract validation:
-- ALTER VIEW analytics.orders_raw_compat DROP COLUMN customer_tenure_days;
