from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field


class ChangeRequest(BaseModel):
    """A source data-quality regression to inspect for downstream ML impact."""

    source_asset: str = "payments.prod.transaction_events"
    field_name: str = "account_age_days"
    change_type: Literal["null_rate_regression"] = "null_rate_regression"
    baseline_null_rate: float = Field(default=0.0, ge=0, le=1)
    observed_null_rate: float = Field(default=0.18, ge=0, le=1)
    maximum_null_rate: float = Field(default=0.001, ge=0, le=1)
    guardrail_present: bool = False


class WritebackRequest(BaseModel):
    scan_id: str
    destination: str = Field(default="datahub", pattern="^(datahub|github)$")
    dry_run: bool = True
