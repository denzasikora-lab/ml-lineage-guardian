import unittest

from app.models import ChangeRequest
from app.risk_engine import evaluate_change


class RiskEngineTests(unittest.TestCase):
    def test_null_rate_breach_reports_exact_fraud_breakage(self):
        finding = evaluate_change(ChangeRequest())["finding"]

        self.assertEqual(finding["finding_id"], "Q-01")
        self.assertEqual(finding["risk_score"], 100)
        self.assertEqual([item["asset"] for item in finding["what_breaks"]], [
            "analytics.payment_risk_events",
            "ml.fraud_features",
            "ml.fraud_risk_v2",
        ])

    def test_guardrail_changes_critical_breakage_to_controlled_recovery(self):
        finding = evaluate_change(ChangeRequest(guardrail_present=True))["finding"]

        self.assertEqual(finding["severity"], "medium")
        self.assertEqual(finding["risk_score"], 20)
        self.assertEqual(finding["what_breaks"], [])

    def test_healthy_null_rate_is_safe(self):
        finding = evaluate_change(ChangeRequest(observed_null_rate=0.001))["finding"]

        self.assertEqual(finding["severity"], "safe")
        self.assertEqual(finding["risk_score"], 0)
        self.assertEqual(finding["what_breaks"], [])

    def test_remediation_contains_a_concrete_guardrail_and_verification_plan(self):
        remediation = evaluate_change(ChangeRequest())["finding"]["remediation"]

        self.assertIn("COALESCE(account_age_days, 365)", remediation["guardrail_sql"])
        self.assertIn("account_age_days_imputed", remediation["guardrail_sql"])
        self.assertIn("features/fraud_features.yaml", remediation["configuration_patch"])
        self.assertEqual(len(remediation["validate_before_removal"]), 3)


if __name__ == "__main__":
    unittest.main()
