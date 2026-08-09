from __future__ import annotations

from datetime import UTC, datetime
from uuid import uuid4

from .models import ChangeRequest


LINEAGE_PATH = [
    "payments.prod.authorizations",
    "analytics.payment_velocity_15m",
    "ml.fraud_velocity_features",
    "ml.fraud_risk_v2",
]
INCIDENT_START = "2026-08-05 10:00:00+00"
INCIDENT_END = "2026-08-05 12:12:00+00"


def _remediation(change: ChangeRequest) -> dict:
    return {
        "priority": "do_now",
        "owner": "team-payments-data",
        "goal": "Pause stale online-feature publication, rebuild the missing authorization window, then resume only after the watermark meets its SLO.",
        "backfill_sql": (
            "BEGIN;\n"
            "DELETE FROM analytics.payment_velocity_15m\n"
            f"WHERE window_start >= TIMESTAMP '{INCIDENT_START}'\n"
            f"  AND window_start < TIMESTAMP '{INCIDENT_END}';\n\n"
            "INSERT INTO analytics.payment_velocity_15m (window_start, account_id, authorization_count_15m)\n"
            "SELECT\n"
            "  date_bin(INTERVAL '15 minutes', event_time, TIMESTAMP '2000-01-01 00:00:00+00') AS window_start,\n"
            "  account_id,\n"
            "  COUNT(*) AS authorization_count_15m\n"
            f"FROM {change.source_asset}\n"
            f"WHERE {change.freshness_field} >= TIMESTAMP '{INCIDENT_START}'\n"
            f"  AND {change.freshness_field} < TIMESTAMP '{INCIDENT_END}'\n"
            "GROUP BY 1, 2;\n"
            "COMMIT;"
        ),
        "configuration_patch": {
            "quality/freshness_policy.yaml": {
                "maximum_lag_minutes": change.maximum_lag_minutes,
                "on_breach": "pause_online_feature_publish",
            },
            "features/fraud_velocity.yaml": {
                "publish_requires": f"source_watermark_lag_minutes <= {change.maximum_lag_minutes}",
            },
        },
        "validate_before_resume": [
            f"Confirm the `{change.freshness_field}` watermark lag is at or below {change.maximum_lag_minutes} minutes for two consecutive checks.",
            "Recompute the missing 15-minute windows and compare authorization counts with the source event count.",
            "Run the fraud_risk_v2 online/offline velocity-feature parity test before re-enabling online publication.",
        ],
        "rollback": "Keep online feature publication paused and retain the last healthy feature snapshot while the source feed is repaired.",
    }


def _critical_finding(change: ChangeRequest) -> dict:
    return {
        "finding_id": "F-01",
        "severity": "critical",
        "risk_score": 100,
        "risk_explanation": [
            {"signal": "Freshness SLO breached", "points": 45, "reason": f"The source is {change.observed_lag_minutes} minutes late; the SLO is {change.maximum_lag_minutes} minutes."},
            {"signal": "Served model exposure", "points": 30, "reason": "fraud_risk_v2 scores live payment activity."},
            {"signal": "Three downstream assets", "points": 15, "reason": "The stale window travels across an aggregation, feature group, and model."},
            {"signal": "High lineage confidence", "points": 10, "reason": "The complete dependency path is resolved in DataHub lineage."},
        ],
        "what_breaks": [
            {"asset": "analytics.payment_velocity_15m", "kind": "transformation", "failure": "Recent authorizations are absent from 15-minute velocity windows, so the aggregate is stale.", "hop": 1},
            {"asset": "ml.fraud_velocity_features", "kind": "feature_group", "failure": "Velocity features undercount current payment activity and no longer represent the live event stream.", "hop": 2},
            {"asset": "ml.fraud_risk_v2", "kind": "served_model", "failure": "The model can miss rapid authorization bursts because it scores with stale velocity features.", "hop": 3},
        ],
        "lineage_path": LINEAGE_PATH,
        "remediation": _remediation(change),
    }


def _safe_finding(goal: str) -> dict:
    return {
        "finding_id": "S-00",
        "severity": "safe",
        "risk_score": 0,
        "risk_explanation": [],
        "what_breaks": [],
        "lineage_path": [],
        "remediation": {"priority": "none", "goal": goal},
    }


def _feature_desynchronization_finding(change: ChangeRequest) -> dict:
    if change.online_feature_value == change.offline_feature_value:
        return _safe_finding("Online and offline payment velocity values are in parity.")
    return {
        "finding_id": "F-02", "severity": "critical", "risk_score": 90,
        "risk_explanation": [
            {"signal": "Online/offline feature parity failed", "points": 50, "reason": f"Online payment velocity is {change.online_feature_value}; the corrected offline value is {change.offline_feature_value}."},
            {"signal": "Served model exposure", "points": 30, "reason": "fraud_risk_v2 receives the stale online feature during live scoring."},
            {"signal": "Recovery gate required", "points": 10, "reason": "Publication must remain paused until parity is restored."},
        ],
        "what_breaks": [
            {"asset": "ml.fraud_velocity_features", "kind": "feature_group", "failure": f"The online feature group serves {change.online_feature_value} while the corrected offline value is {change.offline_feature_value}.", "hop": 2},
            {"asset": "ml.fraud_risk_v2", "kind": "served_model", "failure": "Live scoring receives a different feature value than the model expects from the offline dataset.", "hop": 3},
        ],
        "lineage_path": ["warehouse backfill", "analytics.payment_velocity_15m", "ml.fraud_velocity_features", "ml.fraud_risk_v2"],
        "remediation": {
            "priority": "do_now", "owner": "team-ml-platform",
            "goal": "Pause online publication, refresh the affected online feature group, then rebuild the parity snapshot.",
            "configuration_patch": {"features/fraud_velocity.yaml": {"publish_requires": "online_offline_parity == true"}},
            "validate_before_resume": ["Online payment_velocity_15m equals the corrected offline value.", "Parity check passes for the affected entity sample.", "Resume scoring only after the refreshed feature group is published."],
            "rollback": "Keep online feature publication paused and serve the last known-good feature snapshot.",
        },
    }


def _duplicate_events_finding(change: ChangeRequest) -> dict:
    if change.observed_event_count <= change.expected_unique_event_count:
        return _safe_finding("Processed event counts do not exceed the expected unique-event count.")
    duplicate_count = change.observed_event_count - change.expected_unique_event_count
    return {
        "finding_id": "F-03", "severity": "high", "risk_score": 80,
        "risk_explanation": [
            {"signal": "Duplicate event replay", "points": 45, "reason": f"{duplicate_count} duplicate events were processed beyond {change.expected_unique_event_count} expected unique events."},
            {"signal": "Aggregation inflation", "points": 20, "reason": "Duplicate authorizations inflate payment velocity."},
            {"signal": "Served model exposure", "points": 15, "reason": "Inflated velocity can create false-positive fraud alerts."},
        ],
        "what_breaks": [
            {"asset": "analytics.payment_velocity_15m", "kind": "transformation", "failure": "The same payment authorizations are counted twice and inflate velocity.", "hop": 1},
            {"asset": "ml.fraud_risk_v2", "kind": "served_model", "failure": "Inflated velocity can trigger false-positive fraud alerts during live scoring.", "hop": 3},
        ],
        "lineage_path": LINEAGE_PATH,
        "remediation": {
            "priority": "do_now", "owner": "team-payments-data",
            "goal": "Deduplicate the affected event window, rebuild payment_velocity_15m, then republish refreshed features.",
            "configuration_patch": {"pipelines/authorizations.yaml": {"deduplication_key": "authorization_id", "idempotent_replay": True}},
            "validate_before_resume": [f"Unique event count returns to {change.expected_unique_event_count} for the affected window.", "Duplicate-event ratio returns to zero.", "Rebuilt velocity features pass the fraud scoring sanity check."],
            "rollback": "Keep the affected feature snapshot unpublished until the deduplicated aggregate is verified.",
        },
    }


def _out_of_order_events_finding(change: ChangeRequest) -> dict:
    if change.late_event_minutes == 0:
        return _safe_finding("No events arrived outside the finalized aggregation window.")
    return {
        "finding_id": "F-05", "severity": "high", "risk_score": 70,
        "risk_explanation": [
            {"signal": "Late event after finalization", "points": 40, "reason": f"An event arrived {change.late_event_minutes} minutes after its aggregation window was finalized."},
            {"signal": "Event-time windows stale", "points": 20, "reason": "Previously finalized velocity windows omit the late authorization."},
            {"signal": "Feature inconsistency", "points": 10, "reason": "Fraud velocity no longer represents correct event-time ordering."},
        ],
        "what_breaks": [
            {"asset": "analytics.payment_velocity_15m", "kind": "transformation", "failure": "Finalized aggregation windows omit the late authorization.", "hop": 1},
            {"asset": "ml.fraud_velocity_features", "kind": "feature_group", "failure": "Fraud velocity no longer represents correct event-time ordering.", "hop": 2},
        ],
        "lineage_path": LINEAGE_PATH,
        "remediation": {
            "priority": "do_now", "owner": "team-payments-data",
            "goal": "Recompute only the aggregation windows affected by the late event, then republish the corrected features.",
            "configuration_patch": {"pipelines/payment_velocity.yaml": {"allowed_lateness_minutes": change.late_event_minutes, "reopen_finalized_windows": True}},
            "validate_before_resume": ["Rebuilt windows include the late authorization.", "Event-time watermark validation passes.", "Corrected velocity values match the source event sequence."],
            "rollback": "Keep publication paused for affected windows while maintaining healthy windows unchanged.",
        },
    }


def _partial_backfill_finding(change: ChangeRequest) -> dict:
    missing_minutes = max(change.requested_backfill_minutes - change.completed_backfill_minutes, 0)
    if missing_minutes == 0:
        return _safe_finding("The requested backfill interval is fully materialized.")
    return {
        "finding_id": "F-04", "severity": "high", "risk_score": 75,
        "risk_explanation": [
            {"signal": "Partial backfill", "points": 40, "reason": f"{missing_minutes} minutes of the requested backfill remain unprocessed."},
            {"signal": "Incomplete features", "points": 20, "reason": "Feature values remain incomplete after the recovery job stopped early."},
            {"signal": "Publication gate", "points": 15, "reason": "Online publication must remain blocked until the remaining range is rebuilt."},
        ],
        "what_breaks": [
            {"asset": "analytics.payment_velocity_15m", "kind": "transformation", "failure": f"The final {missing_minutes} minutes remain absent after the partial recovery.", "hop": 1},
            {"asset": "ml.fraud_velocity_features", "kind": "feature_group", "failure": "Feature values remain incomplete and must not be republished.", "hop": 2},
            {"asset": "online publication", "kind": "publication_gate", "failure": "The publication gate must stay closed until the remaining range is rebuilt.", "hop": 3},
        ],
        "lineage_path": ["backfill job", "analytics.payment_velocity_15m", "ml.fraud_velocity_features", "online publication"],
        "remediation": {
            "priority": "do_now", "owner": "team-payments-data",
            "goal": "Re-run only the missing backfill interval; do not repeat the healthy completed range.",
            "configuration_patch": {"jobs/payment-velocity-backfill.yaml": {"resume_from_completed_window": True, "remaining_minutes": missing_minutes}},
            "validate_before_resume": ["Remaining gap is empty after the targeted rerun.", "Watermark and rebuilt event counts cover the full requested window.", "Feature parity passes before publication is unblocked."],
            "rollback": "Preserve the completed backfill range and keep publication blocked until the missing range succeeds.",
        },
    }


def _stale_lineage_finding(change: ChangeRequest) -> dict:
    if change.catalog_model == change.deployed_model:
        return _safe_finding("Catalog lineage matches the deployed pipeline model.")
    return {
        "finding_id": "F-06", "severity": "medium", "risk_score": 65,
        "risk_explanation": [
            {"signal": "Catalog/deployment mismatch", "points": 40, "reason": f"Catalog lineage targets {change.catalog_model}, while the pipeline serves {change.deployed_model}."},
            {"signal": "Degraded lineage confidence", "points": 25, "reason": "The catalog can miss the live model in the impact blast radius."},
        ],
        "what_breaks": [
            {"asset": "impact analysis", "kind": "analysis", "failure": f"The catalog can miss the real served {change.deployed_model} model.", "hop": 0},
            {"asset": change.deployed_model, "kind": "served_model", "failure": "The live model is not included in the stale lineage blast radius.", "hop": 3},
        ],
        "lineage_path": ["payment pipeline", "ml.fraud_velocity_features", f"DataHub catalog: {change.catalog_model}", f"served pipeline: {change.deployed_model}"],
        "remediation": {
            "priority": "human_review", "owner": "team-data-governance",
            "goal": "Refresh and verify lineage metadata, then re-run impact analysis before automated remediation.",
            "configuration_patch": {"datahub/lineage-ingestion.yaml": {"refresh_deployment_manifest": True, "require_human_review": True}},
            "validate_before_resume": ["Catalog target matches the deployed pipeline manifest.", f"Lineage refresh includes {change.deployed_model} as the served model.", "Re-run impact analysis with restored lineage confidence."],
            "rollback": "Block automated remediation and retain the last verified lineage snapshot until metadata is reconciled.",
        },
    }


def _apply_resolution(report: dict, resolution: dict | None) -> dict:
    """Attach read-only resolver evidence without coupling the engine to DataHub.

    A resolver may replace the fixture-derived path and impact list with verified
    catalog results.  Its provenance stays at report level so callers can state
    whether a response was derived from DataHub or a deterministic fixture.
    """
    if resolution is None:
        return report

    finding = report["finding"]
    for key in ("lineage_path", "what_breaks"):
        if key in resolution:
            finding[key] = resolution[key]
    for key in ("resolution_mode", "source_urn", "source_urns", "retrieved_at", "resolution_warnings", "lineage_resolution"):
        if key in resolution:
            report[key] = resolution[key]
    return report


def evaluate_change(change: ChangeRequest, resolution: dict | None = None) -> dict:
    """Return an operational impact report, never an approve/block verdict."""
    report = {
        "scan_id": f"scan-{uuid4().hex[:12]}",
        "scanned_at": datetime.now(UTC).isoformat(),
        "change": change.model_dump(),
        "question_answered": "What will break because this source is late, and what must be fixed before live scoring resumes?",
    }
    if change.change_type == "freshness_slo_breach" and change.observed_lag_minutes <= change.maximum_lag_minutes:
        report["finding"] = _safe_finding("The source watermark remains within its freshness SLO.")
    elif change.change_type == "freshness_slo_breach" and change.publish_guardrail_active:
        report["finding"] = {
            "finding_id": "M-03", "severity": "medium", "risk_score": 20,
            "risk_explanation": [{"signal": "Publish guardrail active", "points": 20, "reason": "Stale features are held back while the missing window is repaired."}],
            "what_breaks": [], "lineage_path": LINEAGE_PATH,
            "remediation": {"priority": "scheduled", "goal": "Backfill the missing event window and repair the source watermark before re-enabling online publication.", "validate_before_resume": _remediation(change)["validate_before_resume"]},
        }
    elif change.change_type == "freshness_slo_breach":
        report["finding"] = _critical_finding(change)
    else:
        evaluators = {
            "feature_desynchronization": _feature_desynchronization_finding,
            "duplicate_events": _duplicate_events_finding,
            "out_of_order_events": _out_of_order_events_finding,
            "partial_backfill_failure": _partial_backfill_finding,
            "stale_lineage_metadata": _stale_lineage_finding,
        }
        report["finding"] = evaluators[change.change_type](change)
    return _apply_resolution(report, resolution)
