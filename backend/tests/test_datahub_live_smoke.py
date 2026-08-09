"""Opt-in smoke test proving DataHubLineageResolver works against a real DataHub Core.

Every other test in this suite (see test_datahub.py) injects a FAKE client via
``client_factory=``, so nothing in the default suite ever exercises the real DataHub
Python SDK end-to-end. That is correct for CI, but it leaves a real gap: no test proves
that ``DataHubLineageResolver._client_from_env()`` -> ``DataHubClient.from_env(...)`` ->
``client.entities.get`` / ``client.search.get_urns`` / ``client.lineage.get_lineage``
actually works against a live, operator-run DataHub Core.

This module fills that gap, but only when explicitly opted into. It is SKIPPED by
default, never runs in CI, and never touches the network or imports the DataHub SDK
unless ``DATAHUB_LIVE_SMOKE=1`` is set. See docs/DATAHUB.md, section 6, for how to run
it against a local DataHub Core started with ``make core-up`` (from ``datahub/``).

Note: this file does not import the DataHub SDK directly. ``DataHubLineageResolver``
already performs that import lazily inside ``_client_from_env()``, so this module
collects cleanly even in environments where ``acryl-datahub`` is not installed -- the
skip guard below is checked before any resolver method that would need it runs.
"""

import os
import unittest

from app.datahub import DataHubLineageResolver, core_status

LIVE_SMOKE_ENABLED = os.getenv("DATAHUB_LIVE_SMOKE") == "1"
SKIP_REASON = "Set DATAHUB_LIVE_SMOKE=1 with a real DATAHUB_GMS_URL to run this against a live DataHub Core."

DEFAULT_SOURCE_ASSET = "payments.prod.authorizations"


@unittest.skipUnless(LIVE_SMOKE_ENABLED, SKIP_REASON)
class DataHubLiveSmokeTests(unittest.TestCase):
    """Opt-in, read-only smoke tests against a real, operator-run DataHub Core.

    These tests never run by default and are not part of CI. They are gated behind
    ``DATAHUB_LIVE_SMOKE=1`` and require a real ``DATAHUB_GMS_URL`` pointing at a
    reachable DataHub Core (optionally with ``DATAHUB_GMS_TOKEN``). See
    docs/DATAHUB.md, "Opt-in live smoke test against a real DataHub Core".

    Both tests below intentionally accept more than one legitimate live outcome
    (e.g. ``mode`` of ``"datahub"`` *or* ``"unresolved"``; ``reachable`` True *or*
    False) because the operator's local catalog and Core availability are outside
    this repository's control. The point of these tests is that the real SDK call
    path runs end-to-end without raising an unhandled exception, not that a
    particular catalog happens to contain a particular asset right now.
    """

    def setUp(self):
        gms_url = os.getenv("DATAHUB_GMS_URL")
        self.assertTrue(
            gms_url,
            "DATAHUB_LIVE_SMOKE=1 is set but DATAHUB_GMS_URL is not configured. "
            "Export DATAHUB_GMS_URL (and DATAHUB_GMS_TOKEN if your Core requires "
            "authentication) before running this smoke test -- see docs/DATAHUB.md, "
            "section 6, for the exact invocation. Failing fast here instead of letting "
            "the real SDK client hang or raise an opaque connection error.",
        )

    def test_resolve_against_real_datahub_core_completes_without_crashing(self):
        """DataHubLineageResolver().resolve(...) must run end-to-end against a real client.

        No ``client_factory`` override is passed, so the resolver builds a real client
        from environment variables via ``_client_from_env`` / ``DataHubClient.from_env``.
        """
        source_asset = os.getenv("DATAHUB_SMOKE_SOURCE_ASSET", DEFAULT_SOURCE_ASSET)

        resolution = DataHubLineageResolver().resolve(source_asset)

        self.assertIn(
            resolution.mode,
            {"datahub", "unresolved"},
            "resolve() must return 'datahub' when a matching entity with downstream "
            f"lineage exists, or 'unresolved' when it does not -- got {resolution.mode!r} "
            f"for source_asset={source_asset!r}.",
        )

        if resolution.mode == "unresolved":
            print(
                f"\n[live smoke] source_asset={source_asset!r} was unresolved against "
                f"{os.getenv('DATAHUB_GMS_URL')!r}. This can be legitimate (the asset may "
                f"not exist in this catalog, or has no downstream lineage). Warnings for a "
                f"human to read:\n  " + "\n  ".join(resolution.warnings or ["(no warnings recorded)"])
            )
        else:
            print(
                f"\n[live smoke] source_asset={source_asset!r} resolved via DataHub: "
                f"source_urn={resolution.source_urn!r}, "
                f"{len(resolution.assets)} downstream asset(s), truncated={resolution.truncated}."
            )

    def test_core_status_against_real_gms_url_reports_sane_provenance(self):
        """core_status() must report a sane, non-crashing shape against a real GMS URL.

        ``configured`` must be True since DATAHUB_GMS_URL is set (enforced in setUp).
        ``reachable`` is NOT hard-asserted True: the operator's Core may briefly be
        down, and the point of this test is proving core_status() never raises and
        always yields legible provenance for a human to read.
        """
        status = core_status()

        self.assertTrue(
            status.get("configured"),
            f"Expected core_status() to report configured=True with DATAHUB_GMS_URL set, got {status!r}.",
        )
        print(
            f"\n[live smoke] core_status against {status.get('gms_url')!r}: "
            f"reachable={status.get('reachable')!r} detail={status.get('detail')!r}"
        )


if __name__ == "__main__":
    unittest.main()
