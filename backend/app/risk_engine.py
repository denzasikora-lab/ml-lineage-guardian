from __future__ import annotations

from datetime import UTC, datetime
from uuid import uuid4

from .models import ChangeRequest


LINEAGE_PATH = [
    "warehouse.prod.orders_raw",
    "analytics.customer_360",
    "ml.churn_features",
    "ml.churn_v4",
]


def _remediation(change: ChangeRequest) -> dict:
    return {
        "priority": "do_now",
        "owner": "team-commerce-data",
        "goal": f"Keep `{change.previous_column}` available until all ML consumers use `{change.replacement_column}`.",
        "migration_sql": (
            "CREATE OR REPLACE VIEW analytics.orders_raw_compat AS\n"
            "SELECT\n"
            "  order_id,\n"
            "  customer_id,\n"
            f"  {change.replacement_column},\n"
            f"  {change.replacement_column} AS {change.previous_column}\n"
            f"FROM {change.source_asset};"
        ),
        "configuration_patch": {
            "models/customer_360.sql": {
                "replace": change.previous_column,
                "with": change.replacement_column,
            },
            "features/churn_features.yaml": {
                "feature": change.previous_column,
                "expression": change.replacement_column,
            },
        },
        "validate_before_removal": [
            "Run the lineage scan again and confirm C-01 is absent.",
            "Compare churn_features tenure values against the baseline for one release window.",
            "Run the churn_v4 feature-contract test before deleting the compatibility alias.",
        ],
        "rollback": f"Restore `{change.previous_column}` as an alias of `{change.replacement_column}` in analytics.orders_raw_compat.",
    }


def _critical_finding(change: ChangeRequest) -> dict:
    return {
        "finding_id": "C-01",
        "severity": "critical",
        "risk_score": 100,
        "risk_explanation": [
            {"signal": "Incompatible contract", "points": 45, "reason": "The old column disappears with no alias."},
            {"signal": "Served model exposure", "points": 30, "reason": "churn_v4 is a serving model."},
            {"signal": "Three downstream assets", "points": 15, "reason": "The change travels across transformation, feature group, and model."},
            {"signal": "High lineage confidence", "points": 10, "reason": "The complete dependency path is resolved."},
        ],
        "what_breaks": [
            {
                "asset": "analytics.customer_360",
                "kind": "transformation",
                "failure": f"SQL references missing column `{change.previous_column}` and the transformation fails.",
                "hop": 1,
            },
            {
                "asset": "ml.churn_features",
                "kind": "feature_group",
                "failure": f"Feature `{change.previous_column}` cannot be materialized; the feature is null or the job fails.",
                "hop": 2,
            },
            {
                "asset": "ml.churn_v4",
                "kind": "served_model",
                "failure": "The model input contract receives a missing or null tenure feature, making predictions unreliable.",
                "hop": 3,
            },
        ],
        "lineage_path": LINEAGE_PATH,
        "remediation": _remediation(change),
    }


def evaluate_change(change: ChangeRequest) -> dict:
    """Return an operational impact report, never an approve/block verdict."""
    scan_id = f"scan-{uuid4().hex[:12]}"
    report = {
        "scan_id": scan_id,
        "scanned_at": datetime.now(UTC).isoformat(),
        "change": change.model_dump(),
        "question_answered": "What will break because of this change, and what must be fixed first?",
    }

    if change.previous_column == change.replacement_column:
        report["finding"] = {
            "finding_id": "S-00",
            "severity": "safe",
            "risk_score": 0,
            "risk_explanation": [],
            "what_breaks": [],
            "lineage_path": [],
            "remediation": {"priority": "none", "goal": "No column contract changed."},
        }
    elif change.compatibility_alias_present:
        report["finding"] = {
            "finding_id": "M-01",
            "severity": "medium",
            "risk_score": 20,
            "risk_explanation": [{"signal": "Controlled migration", "points": 20, "reason": "A compatibility alias protects current consumers."}],
            "what_breaks": [],
            "lineage_path": LINEAGE_PATH,
            "remediation": {
                "priority": "scheduled",
                "goal": f"Migrate consumers to `{change.replacement_column}` before removing the alias.",
                "validate_before_removal": _remediation(change)["validate_before_removal"],
            },
        }
    else:
        report["finding"] = _critical_finding(change)

    return report
