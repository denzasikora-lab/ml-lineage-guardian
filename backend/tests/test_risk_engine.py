import unittest

from app.models import ChangeRequest
from app.risk_engine import evaluate_change


class RiskEngineTests(unittest.TestCase):
    def test_freshness_breach_reports_exact_fraud_breakage(self):
        finding = evaluate_change(ChangeRequest())["finding"]
        self.assertEqual(finding["finding_id"], "F-01")
        self.assertEqual(finding["risk_score"], 100)
        self.assertEqual([item["asset"] for item in finding["what_breaks"]], ["analytics.payment_velocity_15m", "ml.fraud_velocity_features", "ml.fraud_risk_v2"])

    def test_publish_guardrail_contains_immediate_impact(self):
        finding = evaluate_change(ChangeRequest(publish_guardrail_active=True))["finding"]
        self.assertEqual((finding["severity"], finding["risk_score"], finding["what_breaks"]), ("medium", 20, []))

    def test_healthy_watermark_is_safe(self):
        finding = evaluate_change(ChangeRequest(observed_lag_minutes=15))["finding"]
        self.assertEqual((finding["severity"], finding["risk_score"], finding["what_breaks"]), ("safe", 0, []))

    def test_remediation_contains_backfill_and_resume_checks(self):
        remediation = evaluate_change(ChangeRequest())["finding"]["remediation"]
        self.assertIn("DELETE FROM analytics.payment_velocity_15m", remediation["backfill_sql"])
        self.assertIn("pause_online_feature_publish", remediation["configuration_patch"]["quality/freshness_policy.yaml"]["on_breach"])
        self.assertEqual(len(remediation["validate_before_resume"]), 3)


if __name__ == "__main__":
    unittest.main()
