from __future__ import annotations

import os
from dataclasses import asdict, dataclass, field
from datetime import UTC, datetime
from typing import Any, Callable
from urllib.error import URLError
from urllib.request import Request, urlopen


@dataclass(frozen=True)
class ResolvedAsset:
    """A catalog entity found while traversing downstream lineage."""

    urn: str
    name: str
    entity_type: str
    hops: int
    upstream_urn: str
    owners: list[str] = field(default_factory=list)


@dataclass(frozen=True)
class LineageResolution:
    """Read-only lineage evidence attached to an impact report."""

    mode: str
    source_asset: str
    source_urn: str | None
    assets: list[ResolvedAsset]
    retrieved_at: str
    warnings: list[str] = field(default_factory=list)
    max_hops: int = 3
    truncated: bool = False

    def as_dict(self) -> dict[str, Any]:
        payload = asdict(self)
        payload["node_count"] = len(self.assets)
        return payload


class DataHubLineageResolver:
    """Resolve bounded downstream lineage using the official DataHub Python SDK.

    The SDK is imported only when a live lookup is requested. This keeps the
    public fixture demo and unit tests independent from DataHub credentials.
    All calls are read-only: search, entity retrieval, and lineage traversal.
    """

    def __init__(self, client_factory: Callable[[], Any] | None = None, max_hops: int = 3, max_results: int = 50):
        self.client_factory = client_factory
        self.max_hops = max_hops
        self.max_results = max_results

    def resolve(self, source_asset: str) -> LineageResolution:
        retrieved_at = datetime.now(UTC).isoformat()
        try:
            client = self.client_factory() if self.client_factory else self._client_from_env()
            client.test_connection()
            source_urn = self._resolve_source_urn(client, source_asset)
            assets, truncated = self._walk_downstream(client, source_urn)
            if not assets:
                return LineageResolution(
                    mode="unresolved",
                    source_asset=source_asset,
                    source_urn=source_urn,
                    assets=[],
                    retrieved_at=retrieved_at,
                    warnings=["The verified source has no downstream lineage within the configured traversal bounds."],
                    max_hops=self.max_hops,
                )
            return LineageResolution(
                mode="datahub",
                source_asset=source_asset,
                source_urn=source_urn,
                assets=assets,
                retrieved_at=retrieved_at,
                max_hops=self.max_hops,
                truncated=truncated,
            )
        except Exception as error:  # callers must receive an explicit degraded state, never a false live claim
            return LineageResolution(
                mode="unresolved",
                source_asset=source_asset,
                source_urn=None,
                assets=[],
                retrieved_at=retrieved_at,
                warnings=[f"Live DataHub lineage resolution was unavailable: {error}"],
                max_hops=self.max_hops,
            )

    @staticmethod
    def _client_from_env() -> Any:
        from datahub.sdk.main_client import DataHubClient

        return DataHubClient.from_env(datahub_component="ml-lineage-guardian")

    @staticmethod
    def _resolve_source_urn(client: Any, source_asset: str) -> str:
        if source_asset.startswith("urn:"):
            client.entities.get(source_asset)
            return source_asset

        candidates = list(client.search.get_urns(query=source_asset))
        exact_candidates: list[str] = []
        for candidate in candidates:
            urn = str(candidate)
            entity = client.entities.get(urn)
            names = {
                str(value)
                for value in (
                    DataHubLineageResolver._entity_name(entity),
                    DataHubLineageResolver._entity_qualified_name(entity),
                )
                if value
            }
            if source_asset in names:
                exact_candidates.append(urn)
        if len(exact_candidates) != 1:
            raise LookupError(
                f"Expected one exact DataHub entity for {source_asset!r}, found {len(exact_candidates)}. Submit an exact URN when search is ambiguous."
            )
        return exact_candidates[0]

    def _walk_downstream(self, client: Any, source_urn: str) -> tuple[list[ResolvedAsset], bool]:
        """Perform a bounded, cycle-safe BFS so hop counts reflect real entity edges."""
        queue: list[tuple[str, int]] = [(source_urn, 0)]
        seen = {source_urn}
        assets: list[ResolvedAsset] = []
        truncated = False

        while queue:
            urn, depth = queue.pop(0)
            if depth >= self.max_hops:
                continue
            results = client.lineage.get_lineage(
                source_urn=urn,
                direction="downstream",
                max_hops=1,
                count=self.max_results,
            )
            for result in results:
                child_urn = str(getattr(result, "urn", ""))
                if not child_urn or child_urn in seen:
                    continue
                if len(seen) >= self.max_results:
                    truncated = True
                    break
                seen.add(child_urn)
                child_depth = depth + 1
                entity = self._read_entity(client, child_urn)
                assets.append(
                    ResolvedAsset(
                        urn=child_urn,
                        name=str(getattr(result, "name", None) or self._entity_name(entity) or self._entity_qualified_name(entity) or child_urn),
                        entity_type=str(getattr(result, "type", None) or self._entity_type(entity) or "unknown"),
                        hops=child_depth,
                        upstream_urn=urn,
                        owners=self._entity_owners(entity),
                    )
                )
                queue.append((child_urn, child_depth))
            if truncated:
                break
        return assets, truncated

    @staticmethod
    def _read_entity(client: Any, urn: str) -> Any | None:
        try:
            return client.entities.get(urn)
        except Exception:
            return None

    @staticmethod
    def _entity_name(entity: Any | None) -> str | None:
        if entity is None:
            return None
        if isinstance(entity, dict):
            return entity.get("name") or entity.get("display_name")
        return getattr(entity, "name", None) or getattr(entity, "display_name", None)

    @staticmethod
    def _entity_qualified_name(entity: Any | None) -> str | None:
        if entity is None:
            return None
        if isinstance(entity, dict):
            return entity.get("qualified_name")
        return getattr(entity, "qualified_name", None)

    @staticmethod
    def _entity_type(entity: Any | None) -> str | None:
        if entity is None:
            return None
        if isinstance(entity, dict):
            return entity.get("type") or entity.get("entity_type")
        return getattr(entity, "type", None) or getattr(entity, "entity_type", None)

    @staticmethod
    def _entity_owners(entity: Any | None) -> list[str]:
        if entity is None:
            return []
        if isinstance(entity, dict):
            owners = entity.get("owners") or entity.get("ownership", {}).get("owners", [])
        else:
            ownership = getattr(entity, "ownership", None)
            owners = getattr(entity, "owners", None) or getattr(ownership, "owners", [])
        result: list[str] = []
        for owner in owners or []:
            owner_urn = owner.get("owner") if isinstance(owner, dict) else getattr(owner, "owner", owner)
            if owner_urn:
                result.append(str(owner_urn))
        return result


def resolve_lineage(source_asset: str, mode: str | None = None) -> LineageResolution:
    """Resolve live lineage only when explicitly enabled, otherwise label fixture mode."""
    requested_mode = mode or os.getenv("LINEAGE_RESOLUTION_MODE", "fixture")
    if requested_mode not in {"fixture", "auto", "datahub"}:
        raise ValueError("LINEAGE_RESOLUTION_MODE must be fixture, auto, or datahub")
    if requested_mode == "fixture":
        return LineageResolution(
            mode="fixture",
            source_asset=source_asset,
            source_urn=None,
            assets=[],
            retrieved_at=datetime.now(UTC).isoformat(),
            warnings=["Live lineage resolution is disabled; the deterministic fixture report is in use."],
        )
    if requested_mode == "auto" and not os.getenv("DATAHUB_GMS_URL"):
        return LineageResolution(
            mode="fixture",
            source_asset=source_asset,
            source_urn=None,
            assets=[],
            retrieved_at=datetime.now(UTC).isoformat(),
            warnings=["DataHub is not configured; the deterministic fixture report is in use."],
        )
    return DataHubLineageResolver().resolve(source_asset)


def risk_resolution(resolution: LineageResolution) -> dict[str, Any]:
    """Translate catalog evidence into the stable risk-engine response contract."""
    provenance = resolution.as_dict()
    result: dict[str, Any] = {
        "resolution_mode": resolution.mode,
        "source_urn": resolution.source_urn,
        "retrieved_at": resolution.retrieved_at,
        "resolution_warnings": resolution.warnings,
        "lineage_resolution": provenance,
    }
    if resolution.mode != "datahub":
        return result

    assets_by_urn = {asset.urn: asset for asset in resolution.assets}
    terminals = sorted(
        resolution.assets,
        key=lambda asset: (
            "model" in asset.entity_type.lower() or "model" in asset.urn.lower(),
            asset.hops,
            asset.urn,
        ),
        reverse=True,
    )
    if terminals and resolution.source_urn:
        path = [terminals[0]]
        while path[-1].upstream_urn != resolution.source_urn:
            parent = assets_by_urn.get(path[-1].upstream_urn)
            if parent is None:
                break
            path.append(parent)
        result["lineage_path"] = [resolution.source_urn, *[asset.name for asset in reversed(path)]]

    result["what_breaks"] = [
        {
            "asset": asset.name,
            "urn": asset.urn,
            "kind": _risk_kind(asset),
            "failure": f"Verified downstream {asset.entity_type} depends on the affected source through {asset.hops} lineage hop(s).",
            "hop": asset.hops,
            "owners": asset.owners,
        }
        for asset in resolution.assets
    ]
    return result


def _risk_kind(asset: ResolvedAsset) -> str:
    entity_type = asset.entity_type.lower()
    urn = asset.urn.lower()
    if "model" in entity_type or "mlmodel" in urn:
        return "served_model"
    if "feature" in entity_type or "feature" in urn:
        return "feature_group"
    if "datajob" in entity_type or "datajob" in urn:
        return "transformation"
    return "dataset"


def core_status(timeout_seconds: float = 2.0) -> dict:
    """Probe the actual DataHub Core GMS health endpoint without exposing tokens."""
    base_url = os.getenv("DATAHUB_GMS_URL", "http://host.docker.internal:8080").rstrip("/")
    token = os.getenv("DATAHUB_GMS_TOKEN", "")
    headers = {"Accept": "application/json"}
    if token:
        headers["Authorization"] = f"Bearer {token}"

    try:
        request = Request(f"{base_url}/health", headers=headers)
        with urlopen(request, timeout=timeout_seconds) as response:  # noqa: S310 - operator-provided local endpoint
            return {
                "configured": True,
                "reachable": response.status < 400,
                "gms_url": base_url,
                "token_configured": bool(token),
            }
    except (URLError, TimeoutError, OSError) as error:
        return {
            "configured": True,
            "reachable": False,
            "gms_url": base_url,
            "token_configured": bool(token),
            "detail": str(error),
        }
