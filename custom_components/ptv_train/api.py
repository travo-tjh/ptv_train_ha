"""Thin async client for the PTV Timetable API (v3)."""
from __future__ import annotations

import hashlib
import hmac
import logging
from urllib.parse import urlencode

import async_timeout
from aiohttp import ClientSession

from .const import BASE_URL, ROUTE_TYPE_TRAIN

_LOGGER = logging.getLogger(__name__)

REQUEST_TIMEOUT = 15


class PTVApiError(Exception):
    """Generic PTV API error."""


class PTVAuthError(PTVApiError):
    """Raised when the devid/key pair is rejected."""


class PTVApiClient:
    """Handles request signing and calls against the PTV Timetable API."""

    def __init__(self, session: ClientSession, devid: str, api_key: str) -> None:
        self._session = session
        self._devid = devid
        self._key = api_key.encode("utf-8")

    def _build_url(self, path: str, params: dict | None = None) -> str:
        params = dict(params or {})
        params["devid"] = self._devid
        query = urlencode(params, doseq=True)
        request = f"{path}?{query}"
        signature = hmac.new(
            self._key, request.encode("utf-8"), hashlib.sha1
        ).hexdigest().upper()
        return f"{BASE_URL}{request}&signature={signature}"

    async def _get(self, path: str, params: dict | None = None) -> dict:
        url = self._build_url(path, params)
        try:
            async with async_timeout.timeout(REQUEST_TIMEOUT):
                async with self._session.get(url) as resp:
                    if resp.status == 401:
                        raise PTVAuthError(
                            "PTV rejected the developer ID / API key pair"
                        )
                    if resp.status != 200:
                        text = await resp.text()
                        raise PTVApiError(
                            f"PTV API returned HTTP {resp.status}: {text[:200]}"
                        )
                    return await resp.json()
        except PTVApiError:
            raise
        except Exception as err:  # noqa: BLE001
            raise PTVApiError(f"Error communicating with PTV API: {err}") from err

    async def health_check(self) -> dict:
        """Confirm the credentials and connectivity are OK."""
        return await self._get("/v3/healthcheck")

    async def search_stops(
        self, term: str, route_types: tuple[int, ...] = (ROUTE_TYPE_TRAIN,)
    ) -> list[dict]:
        """Search for stops matching a free-text term."""
        data = await self._get(
            f"/v3/search/{term}", {"route_types": list(route_types)}
        )
        return data.get("stops", [])

    async def get_stops_nearby(
        self,
        latitude: float,
        longitude: float,
        route_types: tuple[int, ...] = (ROUTE_TYPE_TRAIN,),
        max_results: int = 5,
        max_distance: int | None = None,
    ) -> list[dict]:
        """Return stops nearest to a coordinate, closest first."""
        params: dict = {
            "route_types": list(route_types),
            "max_results": max_results,
        }
        if max_distance is not None:
            params["max_distance"] = max_distance
        data = await self._get(f"/v3/stops/location/{latitude},{longitude}", params)
        return data.get("stops", [])

    async def get_departures(
        self,
        stop_id: int,
        route_type: int = ROUTE_TYPE_TRAIN,
        max_results: int = 5,
    ) -> dict:
        """Get upcoming departures (with disruptions expanded) for a stop."""
        return await self._get(
            f"/v3/departures/route_type/{route_type}/stop/{stop_id}",
            {
                "max_results": max_results,
                "expand": "All",
                "include_cancelled": "true",
            },
        )
