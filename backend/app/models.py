from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field


class ChangeRequest(BaseModel):
    """A source freshness breach to inspect for downstream ML impact."""

    source_asset: str = "payments.prod.authorizations"
    freshness_field: str = "event_time"
    change_type: Literal["freshness_slo_breach"] = "freshness_slo_breach"
    observed_lag_minutes: int = Field(default=132, ge=0)
    maximum_lag_minutes: int = Field(default=15, ge=1)
    publish_guardrail_active: bool = False


class WritebackRequest(BaseModel):
    scan_id: str
    destination: str = Field(default="datahub", pattern="^(datahub|github)$")
    dry_run: bool = True
