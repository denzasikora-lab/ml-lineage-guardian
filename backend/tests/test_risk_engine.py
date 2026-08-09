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

    def test_feature_desynchronization_reports_parity_failure(self):
        finding = evaluate_change(ChangeRequest(change_type="feature_desynchronization"))["finding"]
        self.assertEqual((finding["finding_id"], finding["severity"], finding["risk_score"]), ("F-02", "critical", 90))
        self.assertIn("7 while the corrected offline value is 18", finding["what_breaks"][0]["failure"])

    def test_feature_desynchronization_remediation_targets_online_offline_parity(self):
        remediation = evaluate_change(ChangeRequest(change_type="feature_desynchronization"))["finding"]["remediation"]
        self.assertEqual(remediation["owner"], "team-ml-platform")
        self.assertEqual(
            remediation["configuration_patch"]["features/fraud_velocity.yaml"]["publish_requires"],
            "online_offline_parity == true",
        )
        self.assertEqual(len(remediation["validate_before_resume"]), 3)
        self.assertTrue(all(isinstance(item, str) and item for item in remediation["validate_before_resume"]))
        self.assertIn("paused", remediation["rollback"])
        self.assertIn("feature snapshot", remediation["rollback"])

    def test_duplicate_events_reports_only_affected_assets(self):
        finding = evaluate_change(ChangeRequest(change_type="duplicate_events"))["finding"]
        self.assertEqual((finding["finding_id"], finding["severity"], finding["risk_score"]), ("F-03", "high", 80))
        self.assertEqual([item["asset"] for item in finding["what_breaks"]], ["analytics.payment_velocity_15m", "ml.fraud_risk_v2"])

    def test_duplicate_events_remediation_targets_deduplication(self):
        remediation = evaluate_change(ChangeRequest(change_type="duplicate_events"))["finding"]["remediation"]
        self.assertEqual(remediation["owner"], "team-payments-data")
        configuration_patch = remediation["configuration_patch"]["pipelines/authorizations.yaml"]
        self.assertEqual(configuration_patch["deduplication_key"], "authorization_id")
        self.assertTrue(configuration_patch["idempotent_replay"])
        self.assertEqual(len(remediation["validate_before_resume"]), 3)
        self.assertTrue(all(isinstance(item, str) and item for item in remediation["validate_before_resume"]))
        self.assertIn("unpublished", remediation["rollback"])

    def test_out_of_order_events_can_be_safe(self):
        finding = evaluate_change(ChangeRequest(change_type="out_of_order_events", late_event_minutes=0))["finding"]
        self.assertEqual((finding["finding_id"], finding["severity"], finding["risk_score"]), ("S-00", "safe", 0))

    def test_out_of_order_events_remediation_targets_late_window_reopen(self):
        change = ChangeRequest(change_type="out_of_order_events", late_event_minutes=12)
        remediation = evaluate_change(change)["finding"]["remediation"]
        self.assertEqual(remediation["owner"], "team-payments-data")
        configuration_patch = remediation["configuration_patch"]["pipelines/payment_velocity.yaml"]
        self.assertEqual(configuration_patch["allowed_lateness_minutes"], change.late_event_minutes)
        self.assertTrue(configuration_patch["reopen_finalized_windows"])
        self.assertEqual(len(remediation["validate_before_resume"]), 3)
        self.assertTrue(all(isinstance(item, str) and item for item in remediation["validate_before_resume"]))
        self.assertIn("paused", remediation["rollback"])

    def test_partial_backfill_targets_only_missing_range(self):
        finding = evaluate_change(ChangeRequest(change_type="partial_backfill_failure"))["finding"]
        self.assertEqual((finding["finding_id"], finding["severity"], finding["risk_score"]), ("F-04", "high", 75))
        self.assertIn("43 minutes", finding["what_breaks"][0]["failure"])
        self.assertTrue(finding["remediation"]["configuration_patch"]["jobs/payment-velocity-backfill.yaml"]["resume_from_completed_window"])

    def test_stale_lineage_requires_human_review(self):
        finding = evaluate_change(ChangeRequest(change_type="stale_lineage_metadata"))["finding"]
        self.assertEqual((finding["finding_id"], finding["severity"], finding["risk_score"]), ("F-06", "medium", 65))
        self.assertEqual(finding["remediation"]["priority"], "human_review")
        self.assertIn("ml.fraud_risk_v3", finding["what_breaks"][1]["asset"])

    def test_resolution_can_replace_fixture_lineage_and_include_provenance(self):
        report = evaluate_change(
            ChangeRequest(),
            resolution={
                "lineage_path": ["urn:li:dataset:source", "urn:li:mlModel:target"],
                "what_breaks": [{"asset": "target", "kind": "served_model", "failure": "Verified downstream dependency.", "hop": 1}],
                "resolution_mode": "datahub",
                "source_urn": "urn:li:dataset:source",
                "retrieved_at": "2026-08-09T00:00:00+00:00",
            },
        )
        self.assertEqual(report["finding"]["lineage_path"], ["urn:li:dataset:source", "urn:li:mlModel:target"])
        self.assertEqual(report["resolution_mode"], "datahub")
        self.assertEqual(report["source_urn"], "urn:li:dataset:source")


if __name__ == "__main__":
    unittest.main()
