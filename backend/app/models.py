from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field


class ChangeRequest(BaseModel):
    """A deterministic data-quality incident to inspect for downstream ML impact.

    Defaults describe the public payments demo.  The optional evidence fields let
    callers exercise the other incident types without needing a live catalog.
    """

    source_asset: str = "payments.prod.authorizations"
    freshness_field: str = "event_time"
    change_type: Literal[
        "freshness_slo_breach",
        "feature_desynchronization",
        "duplicate_events",
        "out_of_order_events",
        "partial_backfill_failure",
        "stale_lineage_metadata",
    ] = "freshness_slo_breach"
    observed_lag_minutes: int = Field(default=132, ge=0)
    maximum_lag_minutes: int = Field(default=15, ge=1)
    publish_guardrail_active: bool = False
    offline_feature_value: int = Field(default=18, ge=0)
    online_feature_value: int = Field(default=7, ge=0)
    expected_unique_event_count: int = Field(default=124, ge=0)
    observed_event_count: int = Field(default=248, ge=0)
    late_event_minutes: int = Field(default=12, ge=0)
    requested_backfill_minutes: int = Field(default=120, ge=1)
    completed_backfill_minutes: int = Field(default=77, ge=0)
    deployed_model: str = "ml.fraud_risk_v3"
    catalog_model: str = "ml.fraud_risk_v2"


class WritebackRequest(BaseModel):
    scan_id: str
    destination: str = Field(default="datahub", pattern="^(datahub|github)$")
    dry_run: bool = True
