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


def evaluate_change(change: ChangeRequest) -> dict:
    """Return an operational impact report, never an approve/block verdict."""
    report = {
        "scan_id": f"scan-{uuid4().hex[:12]}",
        "scanned_at": datetime.now(UTC).isoformat(),
        "change": change.model_dump(),
        "question_answered": "What will break because this source is late, and what must be fixed before live scoring resumes?",
    }
    if change.observed_lag_minutes <= change.maximum_lag_minutes:
        report["finding"] = {"finding_id": "S-00", "severity": "safe", "risk_score": 0, "risk_explanation": [], "what_breaks": [], "lineage_path": [], "remediation": {"priority": "none", "goal": "The source watermark remains within its freshness SLO."}}
    elif change.publish_guardrail_active:
        report["finding"] = {
            "finding_id": "M-03", "severity": "medium", "risk_score": 20,
            "risk_explanation": [{"signal": "Publish guardrail active", "points": 20, "reason": "Stale features are held back while the missing window is repaired."}],
            "what_breaks": [], "lineage_path": LINEAGE_PATH,
            "remediation": {"priority": "scheduled", "goal": "Backfill the missing event window and repair the source watermark before re-enabling online publication.", "validate_before_resume": _remediation(change)["validate_before_resume"]},
        }
    else:
        report["finding"] = _critical_finding(change)
    return report
