from __future__ import annotations

import os
from urllib.error import URLError
from urllib.request import Request, urlopen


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
