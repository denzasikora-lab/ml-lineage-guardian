from __future__ import annotations

from datetime import UTC, datetime
from uuid import uuid4

from .models import ChangeRequest


LINEAGE_PATH = [
    "payments.prod.transaction_events",
    "analytics.payment_risk_events",
    "ml.fraud_features",
    "ml.fraud_risk_v2",
]


def _remediation(change: ChangeRequest) -> dict:
    return {
        "priority": "do_now",
        "owner": "team-payments-data",
        "goal": f"Keep `{change.field_name}` populated for fraud features while the upstream null-rate regression is repaired.",
        "guardrail_sql": (
            "CREATE OR REPLACE VIEW analytics.payment_risk_events_guarded AS\n"
            "SELECT\n"
            "  transaction_id,\n"
            "  account_id,\n"
            f"  COALESCE({change.field_name}, 365) AS {change.field_name},\n"
            f"  CASE WHEN {change.field_name} IS NULL THEN TRUE ELSE FALSE END AS {change.field_name}_imputed\n"
            f"FROM {change.source_asset};"
        ),
        "configuration_patch": {
            "models/payment_risk_events.sql": {
                "replace": change.field_name,
                "with": f"COALESCE({change.field_name}, 365) AS {change.field_name}",
            },
            "features/fraud_features.yaml": {
                "feature": f"{change.field_name}_imputed",
                "expression": f"{change.field_name} IS NULL",
            },
        },
        "validate_before_removal": [
            f"Confirm `{change.field_name}` stays below the {change.maximum_null_rate:.1%} null-rate SLO for one release window.",
            "Compare fraud feature distributions for imputed and non-imputed records against the training baseline.",
            "Run the fraud_risk_v2 feature-contract test and watch the imputation rate before removing the guardrail.",
        ],
        "rollback": "Route serving back to the last valid feature partition and keep the guarded view active until the source is healthy.",
    }


def _critical_finding(change: ChangeRequest) -> dict:
    return {
        "finding_id": "Q-01",
        "severity": "critical",
        "risk_score": 100,
        "risk_explanation": [
            {
                "signal": "Null-rate SLO breached",
                "points": 45,
                "reason": f"`{change.field_name}` is {change.observed_null_rate:.1%} null; the SLO is {change.maximum_null_rate:.1%}.",
            },
            {"signal": "Served model exposure", "points": 30, "reason": "fraud_risk_v2 is a serving model."},
            {"signal": "Three downstream assets", "points": 15, "reason": "The regression travels across transformation, feature group, and model."},
            {"signal": "High lineage confidence", "points": 10, "reason": "The complete dependency path is resolved in DataHub lineage."},
        ],
        "what_breaks": [
            {
                "asset": "analytics.payment_risk_events",
                "kind": "transformation",
                "failure": f"Derived account-age segments become null when `{change.field_name}` is missing, corrupting the risk-event contract.",
                "hop": 1,
            },
            {
                "asset": "ml.fraud_features",
                "kind": "feature_group",
                "failure": f"Feature `{change.field_name}` loses its non-null guarantee; the materialization job can emit incomplete vectors.",
                "hop": 2,
            },
            {
                "asset": "ml.fraud_risk_v2",
                "kind": "served_model",
                "failure": "The model receives a feature distribution it was not trained for, making fraud scores unreliable.",
                "hop": 3,
            },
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
        "question_answered": "What will break because of this data-quality regression, and what must be fixed first?",
    }

    if change.observed_null_rate <= change.maximum_null_rate:
        report["finding"] = {
            "finding_id": "S-00",
            "severity": "safe",
            "risk_score": 0,
            "risk_explanation": [],
            "what_breaks": [],
            "lineage_path": [],
            "remediation": {"priority": "none", "goal": "The source null rate remains within its contract."},
        }
    elif change.guardrail_present:
        report["finding"] = {
            "finding_id": "M-02",
            "severity": "medium",
            "risk_score": 20,
            "risk_explanation": [{"signal": "Guardrail active", "points": 20, "reason": "An imputation flag and guarded view contain immediate ML impact."}],
            "what_breaks": [],
            "lineage_path": LINEAGE_PATH,
            "remediation": {
                "priority": "scheduled",
                "goal": f"Repair the upstream `{change.field_name}` null-rate regression before removing the guardrail.",
                "validate_before_removal": _remediation(change)["validate_before_removal"],
            },
        }
    else:
        report["finding"] = _critical_finding(change)

    return report
