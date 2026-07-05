"""Coordinator that follows a device_tracker/person entity and reports
departures + disruptions for whichever train station is currently nearest.
"""
from __future__ import annotations

import logging
from datetime import datetime, timedelta

from homeassistant.core import HomeAssistant
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed

from .api import PTVApiClient, PTVApiError, PTVAuthError
from .const import DOMAIN, ROUTE_TYPE_TRAIN

_LOGGER = logging.getLogger(__name__)


class PTVNearestStationCoordinator(DataUpdateCoordinator):
    """Resolves the nearest train station to a tracked entity, then polls it."""

    def __init__(
        self,
        hass: HomeAssistant,
        client: PTVApiClient,
        tracked_entity_id: str,
        max_results: int,
        scan_interval: int,
        max_distance: int | None,
    ) -> None:
        super().__init__(
            hass,
            _LOGGER,
            name=f"{DOMAIN}_{tracked_entity_id}",
            update_interval=timedelta(seconds=scan_interval),
        )
        self._client = client
        self.tracked_entity_id = tracked_entity_id
        self.max_results = max_results
        self.max_distance = max_distance

    def _get_tracked_location(self) -> tuple[float, float]:
        state = self.hass.states.get(self.tracked_entity_id)
        if state is None:
            raise UpdateFailed(
                f"Tracked entity {self.tracked_entity_id} was not found"
            )
        lat = state.attributes.get("latitude")
        lon = state.attributes.get("longitude")
        if lat is None or lon is None:
            raise UpdateFailed(
                f"{self.tracked_entity_id} has no known location right now"
            )
        return lat, lon

    async def _async_update_data(self) -> dict:
        latitude, longitude = self._get_tracked_location()

        try:
            nearby = await self._client.get_stops_nearby(
                latitude,
                longitude,
                route_types=(ROUTE_TYPE_TRAIN,),
                max_results=1,
                max_distance=self.max_distance,
            )
        except PTVAuthError as err:
            raise UpdateFailed(f"Authentication with PTV failed: {err}") from err
        except PTVApiError as err:
            raise UpdateFailed(str(err)) from err

        if not nearby:
            raise UpdateFailed(
                "No train station found within range of the current location"
            )

        nearest = nearby[0]
        stop_id = nearest["stop_id"]
        stop_name = nearest.get("stop_name", f"Stop {stop_id}")
        distance_m = nearest.get("stop_distance")

        try:
            raw = await self._client.get_departures(
                stop_id, route_type=ROUTE_TYPE_TRAIN, max_results=self.max_results
            )
        except PTVAuthError as err:
            raise UpdateFailed(f"Authentication with PTV failed: {err}") from err
        except PTVApiError as err:
            raise UpdateFailed(str(err)) from err

        disruptions_by_id = raw.get("disruptions", {}) or {}
        routes_by_id = {r["route_id"]: r for r in raw.get("routes", [])}
        directions_by_id = {d["direction_id"]: d for d in raw.get("directions", [])}

        departures = []
        for dep in raw.get("departures", []):
            scheduled = dep.get("scheduled_departure_utc")
            estimated = dep.get("estimated_departure_utc")
            departure_time = estimated or scheduled
            if not departure_time:
                continue

            route = routes_by_id.get(dep.get("route_id"), {})
            direction = directions_by_id.get(dep.get("direction_id"), {})
            disruption_ids = dep.get("disruption_ids") or []
            dep_disruptions = [
                {
                    "title": (disruptions_by_id.get(str(d_id))
                              or disruptions_by_id.get(d_id, {})).get("title"),
                    "description": (disruptions_by_id.get(str(d_id))
                                     or disruptions_by_id.get(d_id, {})).get("description"),
                    "url": (disruptions_by_id.get(str(d_id))
                            or disruptions_by_id.get(d_id, {})).get("url"),
                }
                for d_id in disruption_ids
                if str(d_id) in disruptions_by_id or d_id in disruptions_by_id
            ]

            departures.append(
                {
                    "scheduled": scheduled,
                    "estimated": estimated,
                    "departure_time": departure_time,
                    "at_platform": dep.get("at_platform", False),
                    "platform_number": dep.get("platform_number"),
                    "route_name": route.get("route_name"),
                    "direction_name": direction.get("direction_name"),
                    "disruptions": dep_disruptions,
                }
            )

        departures.sort(key=lambda d: d["departure_time"])

        all_disruptions = [
            {
                "title": info.get("title"),
                "description": info.get("description"),
                "url": info.get("url"),
                "disruption_status": info.get("disruption_status"),
            }
            for info in disruptions_by_id.values()
            if info.get("disruption_status") == "Current"
        ]

        return {
            "stop_id": stop_id,
            "stop_name": stop_name,
            "distance_m": distance_m,
            "departures": departures,
            "disruptions": all_disruptions,
            "fetched_at": datetime.utcnow().isoformat(),
        }
