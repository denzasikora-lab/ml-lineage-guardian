from __future__ import annotations

from pydantic import BaseModel, Field


class ChangeRequest(BaseModel):
    """A source-level contract change to inspect for ML impact."""

    source_asset: str = "warehouse.prod.orders_raw"
    previous_column: str = "customer_tenure_days"
    replacement_column: str = "tenure_days"
    change_type: str = "column_renamed"
    compatibility_alias_present: bool = False


class WritebackRequest(BaseModel):
    scan_id: str
    destination: str = Field(default="datahub", pattern="^(datahub|github)$")
    dry_run: bool = True
