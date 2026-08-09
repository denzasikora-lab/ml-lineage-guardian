import os
import unittest
from dataclasses import dataclass
from unittest.mock import patch

from app.datahub import DataHubLineageResolver, resolve_lineage, risk_resolution


@dataclass
class FakeLineageResult:
    urn: str
    type: str
    name: str | None = None


class FakeEntities:
    def __init__(self, assets):
        self.assets = assets
        self.reads = []

    def get(self, urn):
        self.reads.append(urn)
        return self.assets[urn]


class FakeSearch:
    def __init__(self, candidates):
        self.candidates = candidates

    def get_urns(self, query):
        return self.candidates.get(query, [])


class FakeLineage:
    def __init__(self, edges):
        self.edges = edges
        self.calls = []

    def get_lineage(self, **kwargs):
        self.calls.append(kwargs)
        return self.edges.get(kwargs["source_urn"], [])


class FakeDataHubClient:
    def __init__(self, assets, candidates, edges):
        self.entities = FakeEntities(assets)
        self.search = FakeSearch(candidates)
        self.lineage = FakeLineage(edges)
        self.connection_checked = False

    def test_connection(self):
        self.connection_checked = True


SOURCE = "urn:li:dataset:(urn:li:dataPlatform:postgres,payments.prod.authorizations,PROD)"
AGGREGATE = "urn:li:dataset:(urn:li:dataPlatform:postgres,analytics.payment_velocity_15m,PROD)"
FEATURES = "urn:li:dataset:(urn:li:dataPlatform:feast,ml.fraud_velocity_features,PROD)"
MODEL = "urn:li:mlModel:fraud_risk_v2"


def fixture_client(edges=None, candidates=None):
    assets = {
        SOURCE: {"name": "payments.prod.authorizations", "owners": [{"owner": "urn:li:corpgroup:payments"}]},
        AGGREGATE: {"name": "analytics.payment_velocity_15m", "owners": [{"owner": "urn:li:corpgroup:payments"}]},
        FEATURES: {"name": "ml.fraud_velocity_features", "owners": [{"owner": "urn:li:corpgroup:ml-platform"}]},
        MODEL: {"name": "ml.fraud_risk_v2", "owners": [{"owner": "urn:li:corpgroup:fraud"}]},
    }
    return FakeDataHubClient(
        assets,
        candidates or {"payments.prod.authorizations": [SOURCE]},
        {
            SOURCE: [FakeLineageResult(AGGREGATE, "dataset", "analytics.payment_velocity_15m")],
            AGGREGATE: [FakeLineageResult(FEATURES, "dataset", "ml.fraud_velocity_features")],
            FEATURES: [FakeLineageResult(MODEL, "mlModel", None)],
        }
        if edges is None
        else edges,
    )


class DataHubLineageResolverTests(unittest.TestCase):
    def test_resolves_verified_source_with_bounded_downstream_bfs(self):
        client = fixture_client()
        resolution = DataHubLineageResolver(client_factory=lambda: client).resolve("payments.prod.authorizations")

        self.assertTrue(client.connection_checked)
        self.assertEqual(resolution.mode, "datahub")
        self.assertEqual(resolution.source_urn, SOURCE)
        self.assertEqual([asset.urn for asset in resolution.assets], [AGGREGATE, FEATURES, MODEL])
        self.assertEqual([asset.hops for asset in resolution.assets], [1, 2, 3])
        self.assertEqual(resolution.assets[-1].owners, ["urn:li:corpgroup:fraud"])
        self.assertEqual([call["max_hops"] for call in client.lineage.calls], [1, 1, 1])

    def test_ambiguous_or_missing_exact_source_is_unresolved_not_fixture(self):
        client = fixture_client(candidates={"payments.prod.authorizations": [SOURCE, SOURCE]})
        resolution = DataHubLineageResolver(client_factory=lambda: client).resolve("payments.prod.authorizations")

        self.assertEqual(resolution.mode, "unresolved")
        self.assertIn("Expected one exact DataHub entity", resolution.warnings[0])

    def test_empty_verified_lineage_is_unresolved(self):
        client = fixture_client(edges={})
        resolution = DataHubLineageResolver(client_factory=lambda: client).resolve("payments.prod.authorizations")

        self.assertEqual(resolution.mode, "unresolved")
        self.assertIn("no downstream lineage", resolution.warnings[0])

    def test_cycles_and_node_limit_are_safe_and_visible(self):
        client = fixture_client(
            edges={
                SOURCE: [FakeLineageResult(AGGREGATE, "dataset", "analytics.payment_velocity_15m")],
                AGGREGATE: [
                    FakeLineageResult(SOURCE, "dataset", "payments.prod.authorizations"),
                    FakeLineageResult(FEATURES, "dataset", "ml.fraud_velocity_features"),
                ],
                FEATURES: [FakeLineageResult(MODEL, "mlModel", "ml.fraud_risk_v2")],
            }
        )
        resolution = DataHubLineageResolver(client_factory=lambda: client, max_hops=3, max_results=3).resolve("payments.prod.authorizations")

        self.assertEqual(resolution.mode, "datahub")
        self.assertTrue(resolution.truncated)
        self.assertEqual([asset.urn for asset in resolution.assets], [AGGREGATE, FEATURES])

    def test_risk_adapter_uses_catalog_assets_and_includes_provenance(self):
        resolution = DataHubLineageResolver(client_factory=fixture_client).resolve("payments.prod.authorizations")
        adapted = risk_resolution(resolution)

        self.assertEqual(adapted["resolution_mode"], "datahub")
        self.assertEqual(adapted["lineage_path"], [SOURCE, "analytics.payment_velocity_15m", "ml.fraud_velocity_features", "ml.fraud_risk_v2"])
        self.assertEqual(adapted["what_breaks"][-1]["kind"], "served_model")
        self.assertEqual(adapted["lineage_resolution"]["node_count"], 3)

    def test_explicit_fixture_mode_never_attempts_live_sdk_import(self):
        resolution = resolve_lineage("payments.prod.authorizations", mode="fixture")

        self.assertEqual(resolution.mode, "fixture")
        self.assertIn("disabled", resolution.warnings[0])

    def test_missing_source_with_zero_candidates_is_unresolved(self):
        client = fixture_client(candidates={"payments.prod.authorizations": []})
        resolution = DataHubLineageResolver(client_factory=lambda: client).resolve("payments.prod.authorizations")

        self.assertEqual(resolution.mode, "unresolved")
        self.assertIn("Live DataHub lineage resolution was unavailable", resolution.warnings[0])
        self.assertIn("found 0", resolution.warnings[0])

    def test_partial_downstream_metadata_degrades_gracefully_without_crashing(self):
        partial_assets = {
            SOURCE: {"name": "payments.prod.authorizations", "owners": [{"owner": "urn:li:corpgroup:payments"}]},
            AGGREGATE: {},
            FEATURES: {"name": "some_name"},
        }
        client = FakeDataHubClient(
            partial_assets,
            {"payments.prod.authorizations": [SOURCE]},
            {
                SOURCE: [FakeLineageResult(AGGREGATE, "dataset", None)],
                AGGREGATE: [FakeLineageResult(FEATURES, "dataset", None)],
            },
        )
        resolution = DataHubLineageResolver(client_factory=lambda: client).resolve("payments.prod.authorizations")

        self.assertEqual(resolution.mode, "datahub")
        self.assertEqual(resolution.assets[0].name, AGGREGATE)
        self.assertEqual(resolution.assets[0].owners, [])
        self.assertEqual(resolution.assets[1].name, "some_name")
        self.assertEqual(resolution.assets[1].owners, [])

    def test_connection_failure_is_unresolved_with_warning(self):
        class FailingConnectionClient(FakeDataHubClient):
            def test_connection(self):
                raise ConnectionError("gms unreachable")

        client = FailingConnectionClient({}, {}, {})
        resolution = DataHubLineageResolver(client_factory=lambda: client).resolve("payments.prod.authorizations")

        self.assertEqual(resolution.mode, "unresolved")
        self.assertIsNone(resolution.source_urn)
        self.assertEqual(resolution.assets, [])
        self.assertIn("gms unreachable", resolution.warnings[0])

    def test_auto_mode_falls_back_to_fixture_when_unconfigured(self):
        with patch.dict(os.environ, {"DATAHUB_GMS_URL": ""}, clear=False):
            resolution = resolve_lineage("payments.prod.authorizations", mode="auto")

        self.assertEqual(resolution.mode, "fixture")
        self.assertIn("DataHub is not configured", resolution.warnings[0])


if __name__ == "__main__":
    unittest.main()
