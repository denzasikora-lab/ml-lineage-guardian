import unittest

from app.models import ChangeRequest
from app.risk_engine import evaluate_change


class RiskEngineTests(unittest.TestCase):
    def test_renaming_a_feature_source_without_alias_reports_exact_breakage(self):
        report = evaluate_change(ChangeRequest())
        finding = report["finding"]

        self.assertEqual(finding["finding_id"], "C-01")
        self.assertEqual(finding["risk_score"], 100)
        self.assertEqual([item["asset"] for item in finding["what_breaks"]], [
            "analytics.customer_360",
            "ml.churn_features",
            "ml.churn_v4",
        ])

    def test_compatibility_alias_changes_critical_breakage_to_controlled_migration(self):
        report = evaluate_change(ChangeRequest(compatibility_alias_present=True))
        finding = report["finding"]

        self.assertEqual(finding["severity"], "medium")
        self.assertEqual(finding["risk_score"], 20)
        self.assertEqual(finding["what_breaks"], [])

    def test_remediation_contains_a_concrete_alias_and_verification_plan(self):
        report = evaluate_change(ChangeRequest())
        remediation = report["finding"]["remediation"]

        self.assertIn("tenure_days AS customer_tenure_days", remediation["migration_sql"])
        self.assertIn("models/customer_360.sql", remediation["configuration_patch"])
        self.assertEqual(len(remediation["validate_before_removal"]), 3)


if __name__ == "__main__":
    unittest.main()
