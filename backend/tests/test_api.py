"""HTTP-level contract tests for the FastAPI demo API.

External DataHub probes are patched at the application boundary so these tests
exercise request handling without requiring a running DataHub instance.
"""

import unittest
from unittest.mock import patch

from fastapi.testclient import TestClient

from app.datahub import LineageResolution, ResolvedAsset
from app.main import SCANS, app
from app.risk_engine import LINEAGE_PATH


CORE_STATUS = {
    "configured": True,
    "reachable": True,
    "gms_url": "http://datahub.test:8080",
    "token_configured": False,
}
AGENT_CONTEXT_STATUS = {
    "package": "datahub-agent-context",
    "mode": "read_only",
    "installed": True,
    "include_mutations": False,
}


class ApiTests(unittest.TestCase):
    def setUp(self):
        # SCANS is intentionally in-memory for this demo; isolate every HTTP
        # test from reports created by another test.
        SCANS.clear()
        self.core_status = patch("app.main.core_status", return_value=CORE_STATUS)
        self.agent_context_status = patch(
            "app.main.agent_context_status", return_value=AGENT_CONTEXT_STATUS
        )
        self.mock_core_status = self.core_status.start()
        self.mock_agent_context_status = self.agent_context_status.start()
        self.addCleanup(self.core_status.stop)
        self.addCleanup(self.agent_context_status.stop)
        self.addCleanup(SCANS.clear)
        self.client = TestClient(app)

    def create_scan(self) -> dict:
        response = self.client.post(
            "/api/scans",
            json={
                "source_asset": "payments.prod.authorizations",
                "freshness_field": "event_time",
                "observed_lag_minutes": 132,
                "maximum_lag_minutes": 15,
            },
        )
        self.assertEqual(response.status_code, 200)
        return response.json()

    def post_scan(self, body: dict):
        """POST an arbitrary scan body without asserting on the response.

        Used by the typed-incident and validation tests below, which need to
        inspect status codes other than the happy-path 200 that create_scan()
        already asserts for the freshness-breach fixture.
        """
        return self.client.post("/api/scans", json=body)

    def test_health_returns_service_and_mocked_datahub_status(self):
        response = self.client.get("/health")

        self.assertEqual(response.status_code, 200)
        self.assertEqual(
            response.json(),
            {
                "status": "ok",
                "service": "ml-lineage-guardian-api",
                "datahub_core": CORE_STATUS,
            },
        )
        self.mock_core_status.assert_called_once_with()

    def test_datahub_status_combines_core_and_agent_context_probes(self):
        response = self.client.get("/api/datahub/status")

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json(), {"core": CORE_STATUS, "agent_context_kit": AGENT_CONTEXT_STATUS})
        self.mock_core_status.assert_called_once_with()
        self.mock_agent_context_status.assert_called_once_with()

    def test_agent_context_status_passes_verify_connection_flag(self):
        response = self.client.get("/api/agent-context/status?verify_connection=true")

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json(), AGENT_CONTEXT_STATUS)
        self.mock_agent_context_status.assert_called_once_with(verify_connection=True)

    def test_create_and_read_scan_returns_remediation_report(self):
        created = self.create_scan()
        response = self.client.get(f"/api/scans/{created['scan_id']}")

        self.assertEqual(response.status_code, 200)
        report = response.json()
        self.assertEqual(report["scan_id"], created["scan_id"])
        self.assertEqual(report["finding"]["finding_id"], "F-01")
        self.assertIn("backfill_sql", report["finding"]["remediation"])

    def test_unknown_scan_returns_not_found(self):
        response = self.client.get("/api/scans/scan-does-not-exist")

        self.assertEqual(response.status_code, 404)
        self.assertEqual(response.json(), {"detail": "Scan not found. Start a scan first."})

    def test_datahub_dry_run_writeback_contains_remediation_payload(self):
        scan = self.create_scan()
        response = self.client.post(
            "/api/writeback",
            json={"scan_id": scan["scan_id"], "destination": "datahub", "dry_run": True},
        )

        self.assertEqual(response.status_code, 200)
        result = response.json()
        self.assertTrue(result["dry_run"])
        self.assertEqual(result["destination"], "datahub")
        self.assertEqual(result["payload"]["finding_id"], "F-01")
        self.assertIn("backfill_sql", result["payload"]["remediation"])

    def test_github_dry_run_writeback_uses_requested_destination(self):
        scan = self.create_scan()
        response = self.client.post(
            "/api/writeback",
            json={"scan_id": scan["scan_id"], "destination": "github", "dry_run": True},
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["destination"], "github")
        self.assertTrue(response.json()["dry_run"])

    def test_live_writeback_is_rejected_even_when_scan_exists(self):
        scan = self.create_scan()
        response = self.client.post(
            "/api/writeback",
            json={"scan_id": scan["scan_id"], "destination": "datahub", "dry_run": False},
        )

        self.assertEqual(response.status_code, 409)
        self.assertIn("Live write-back is deliberately disabled", response.json()["detail"])

    def test_feature_desynchronization_scan_reports_critical_finding(self):
        response = self.post_scan(
            {
                "change_type": "feature_desynchronization",
                "online_feature_value": 7,
                "offline_feature_value": 18,
            }
        )

        self.assertEqual(response.status_code, 200)
        finding = response.json()["finding"]
        self.assertEqual(finding["finding_id"], "F-02")
        self.assertEqual(finding["severity"], "critical")
        self.assertEqual(finding["risk_score"], 90)

    def test_feature_desynchronization_scan_is_safe_when_values_match(self):
        response = self.post_scan(
            {
                "change_type": "feature_desynchronization",
                "online_feature_value": 10,
                "offline_feature_value": 10,
            }
        )

        self.assertEqual(response.status_code, 200)
        finding = response.json()["finding"]
        self.assertEqual(finding["finding_id"], "S-00")
        self.assertEqual(finding["severity"], "safe")
        self.assertEqual(finding["risk_score"], 0)

    def test_duplicate_events_scan_reports_high_finding(self):
        response = self.post_scan(
            {
                "change_type": "duplicate_events",
                "expected_unique_event_count": 124,
                "observed_event_count": 248,
            }
        )

        self.assertEqual(response.status_code, 200)
        finding = response.json()["finding"]
        self.assertEqual(finding["finding_id"], "F-03")
        self.assertEqual(finding["severity"], "high")
        self.assertEqual(finding["risk_score"], 80)

    def test_out_of_order_events_scan_reports_high_finding(self):
        response = self.post_scan({"change_type": "out_of_order_events", "late_event_minutes": 12})

        self.assertEqual(response.status_code, 200)
        finding = response.json()["finding"]
        self.assertEqual(finding["finding_id"], "F-05")
        self.assertEqual(finding["severity"], "high")
        self.assertEqual(finding["risk_score"], 70)

    def test_partial_backfill_failure_scan_reports_high_finding(self):
        response = self.post_scan(
            {
                "change_type": "partial_backfill_failure",
                "requested_backfill_minutes": 120,
                "completed_backfill_minutes": 77,
            }
        )

        self.assertEqual(response.status_code, 200)
        finding = response.json()["finding"]
        self.assertEqual(finding["finding_id"], "F-04")
        self.assertEqual(finding["severity"], "high")
        self.assertEqual(finding["risk_score"], 75)

    def test_stale_lineage_metadata_scan_reports_medium_finding(self):
        response = self.post_scan(
            {
                "change_type": "stale_lineage_metadata",
                "catalog_model": "ml.fraud_risk_v2",
                "deployed_model": "ml.fraud_risk_v3",
            }
        )

        self.assertEqual(response.status_code, 200)
        finding = response.json()["finding"]
        self.assertEqual(finding["finding_id"], "F-06")
        self.assertEqual(finding["severity"], "medium")
        self.assertEqual(finding["risk_score"], 65)

    def test_scan_rejects_invalid_change_type(self):
        response = self.post_scan({"change_type": "not_a_real_type"})

        self.assertEqual(response.status_code, 422)

    def test_resolved_lineage_overrides_non_freshness_finding(self):
        source_urn = "urn:li:dataset:(urn:li:dataPlatform:kafka,payments.prod.authorizations,PROD)"
        velocity_asset = ResolvedAsset(
            urn="urn:li:dataset:(urn:li:dataPlatform:hive,analytics.payment_velocity_15m,PROD)",
            name="analytics.payment_velocity_15m",
            entity_type="dataset",
            hops=1,
            upstream_urn=source_urn,
            owners=["urn:li:corpuser:data-eng"],
        )
        model_asset = ResolvedAsset(
            urn="urn:li:mlModel:(urn:li:dataPlatform:mlflow,ml.fraud_risk_v2,PROD)",
            name="ml.fraud_risk_v2",
            entity_type="mlModel",
            hops=2,
            upstream_urn=velocity_asset.urn,
            owners=["urn:li:corpuser:ml-platform"],
        )
        resolution = LineageResolution(
            mode="datahub",
            source_asset="payments.prod.authorizations",
            source_urn=source_urn,
            assets=[velocity_asset, model_asset],
            retrieved_at="2026-08-09T00:00:00+00:00",
        )
        resolve_lineage_patch = patch("app.main.resolve_lineage", return_value=resolution)
        mock_resolve_lineage = resolve_lineage_patch.start()
        self.addCleanup(resolve_lineage_patch.stop)

        response = self.post_scan(
            {
                "change_type": "duplicate_events",
                "expected_unique_event_count": 124,
                "observed_event_count": 248,
            }
        )

        self.assertEqual(response.status_code, 200)
        report = response.json()
        self.assertEqual(report["resolution_mode"], "datahub")
        finding = report["finding"]
        # The finding is still the duplicate-events incident; only the
        # resolver-derived lineage evidence is overridden.
        self.assertEqual(finding["finding_id"], "F-03")
        self.assertEqual(
            finding["lineage_path"],
            [source_urn, "analytics.payment_velocity_15m", "ml.fraud_risk_v2"],
        )
        self.assertNotEqual(finding["lineage_path"], LINEAGE_PATH)
        self.assertEqual(
            [entry["asset"] for entry in finding["what_breaks"]],
            ["analytics.payment_velocity_15m", "ml.fraud_risk_v2"],
        )
        served_model_entry = next(entry for entry in finding["what_breaks"] if entry["asset"] == "ml.fraud_risk_v2")
        self.assertEqual(served_model_entry["kind"], "served_model")
        self.assertEqual(served_model_entry["owners"], ["urn:li:corpuser:ml-platform"])
        mock_resolve_lineage.assert_called_once_with("payments.prod.authorizations")

    def _build_datahub_resolution(self) -> tuple:
        """Shared DataHub-mode fixture reused by the resolver-override tests below.

        Mirrors the evidence used in test_resolved_lineage_overrides_non_freshness_finding
        so every non-freshness incident type is exercised against the same verified
        lineage: source -> analytics.payment_velocity_15m -> ml.fraud_risk_v2.
        """
        source_urn = "urn:li:dataset:(urn:li:dataPlatform:kafka,payments.prod.authorizations,PROD)"
        velocity_asset = ResolvedAsset(
            urn="urn:li:dataset:(urn:li:dataPlatform:hive,analytics.payment_velocity_15m,PROD)",
            name="analytics.payment_velocity_15m",
            entity_type="dataset",
            hops=1,
            upstream_urn=source_urn,
            owners=["urn:li:corpuser:data-eng"],
        )
        model_asset = ResolvedAsset(
            urn="urn:li:mlModel:(urn:li:dataPlatform:mlflow,ml.fraud_risk_v2,PROD)",
            name="ml.fraud_risk_v2",
            entity_type="mlModel",
            hops=2,
            upstream_urn=velocity_asset.urn,
            owners=["urn:li:corpuser:ml-platform"],
        )
        resolution = LineageResolution(
            mode="datahub",
            source_asset="payments.prod.authorizations",
            source_urn=source_urn,
            assets=[velocity_asset, model_asset],
            retrieved_at="2026-08-09T00:00:00+00:00",
        )
        return resolution, source_urn

    def _assert_resolver_evidence_overrides_finding(self, body: dict, expected_finding_id: str):
        resolution, source_urn = self._build_datahub_resolution()
        resolve_lineage_patch = patch("app.main.resolve_lineage", return_value=resolution)
        mock_resolve_lineage = resolve_lineage_patch.start()
        self.addCleanup(resolve_lineage_patch.stop)

        response = self.post_scan(body)

        self.assertEqual(response.status_code, 200)
        report = response.json()
        self.assertEqual(report["resolution_mode"], "datahub")
        finding = report["finding"]
        # The finding is still the incident-specific evaluator; only the
        # resolver-derived lineage evidence is overridden.
        self.assertEqual(finding["finding_id"], expected_finding_id)
        self.assertEqual(
            finding["lineage_path"],
            [source_urn, "analytics.payment_velocity_15m", "ml.fraud_risk_v2"],
        )
        self.assertEqual(
            [entry["asset"] for entry in finding["what_breaks"]],
            ["analytics.payment_velocity_15m", "ml.fraud_risk_v2"],
        )
        served_model_entry = next(entry for entry in finding["what_breaks"] if entry["asset"] == "ml.fraud_risk_v2")
        self.assertEqual(served_model_entry["kind"], "served_model")
        self.assertEqual(served_model_entry["owners"], ["urn:li:corpuser:ml-platform"])
        mock_resolve_lineage.assert_called_once_with("payments.prod.authorizations")
        return finding

    def test_resolved_lineage_overrides_feature_desynchronization_finding(self):
        finding = self._assert_resolver_evidence_overrides_finding(
            {
                "change_type": "feature_desynchronization",
                "online_feature_value": 7,
                "offline_feature_value": 18,
            },
            "F-02",
        )
        # The type's own hardcoded lineage path must not leak through.
        self.assertNotEqual(
            finding["lineage_path"],
            ["warehouse backfill", "analytics.payment_velocity_15m", "ml.fraud_velocity_features", "ml.fraud_risk_v2"],
        )

    def test_resolved_lineage_overrides_out_of_order_events_finding(self):
        finding = self._assert_resolver_evidence_overrides_finding(
            {"change_type": "out_of_order_events", "late_event_minutes": 12},
            "F-05",
        )
        self.assertNotEqual(finding["lineage_path"], LINEAGE_PATH)

    def test_resolved_lineage_overrides_partial_backfill_failure_finding(self):
        finding = self._assert_resolver_evidence_overrides_finding(
            {
                "change_type": "partial_backfill_failure",
                "requested_backfill_minutes": 120,
                "completed_backfill_minutes": 77,
            },
            "F-04",
        )
        self.assertNotEqual(
            finding["lineage_path"],
            ["backfill job", "analytics.payment_velocity_15m", "ml.fraud_velocity_features", "online publication"],
        )

    def test_resolved_lineage_overrides_stale_lineage_metadata_finding(self):
        finding = self._assert_resolver_evidence_overrides_finding(
            {
                "change_type": "stale_lineage_metadata",
                "catalog_model": "ml.fraud_risk_v2",
                "deployed_model": "ml.fraud_risk_v3",
            },
            "F-06",
        )
        self.assertNotEqual(
            finding["lineage_path"],
            ["payment pipeline", "ml.fraud_velocity_features", "DataHub catalog: ml.fraud_risk_v2", "served pipeline: ml.fraud_risk_v3"],
        )

    def test_feature_desynchronization_scan_reports_remediation_details(self):
        response = self.post_scan(
            {
                "change_type": "feature_desynchronization",
                "online_feature_value": 7,
                "offline_feature_value": 18,
            }
        )

        self.assertEqual(response.status_code, 200)
        remediation = response.json()["finding"]["remediation"]
        self.assertEqual(remediation["owner"], "team-ml-platform")
        self.assertEqual(
            remediation["configuration_patch"]["features/fraud_velocity.yaml"]["publish_requires"],
            "online_offline_parity == true",
        )
        self.assertIn("paused", remediation["rollback"])

    def test_duplicate_events_scan_reports_remediation_details(self):
        response = self.post_scan(
            {
                "change_type": "duplicate_events",
                "expected_unique_event_count": 124,
                "observed_event_count": 248,
            }
        )

        self.assertEqual(response.status_code, 200)
        remediation = response.json()["finding"]["remediation"]
        self.assertEqual(remediation["owner"], "team-payments-data")
        self.assertEqual(
            remediation["configuration_patch"]["pipelines/authorizations.yaml"]["deduplication_key"],
            "authorization_id",
        )
        self.assertIn("unpublished", remediation["rollback"])

    def test_out_of_order_events_scan_reports_remediation_details(self):
        response = self.post_scan({"change_type": "out_of_order_events", "late_event_minutes": 12})

        self.assertEqual(response.status_code, 200)
        remediation = response.json()["finding"]["remediation"]
        self.assertEqual(remediation["owner"], "team-payments-data")
        self.assertEqual(
            remediation["configuration_patch"]["pipelines/payment_velocity.yaml"]["allowed_lateness_minutes"],
            12,
        )
        self.assertIn("paused", remediation["rollback"])


if __name__ == "__main__":
    unittest.main()
