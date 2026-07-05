"""Sensor platform for PTV Train Departures."""
from __future__ import annotations

from datetime import datetime

from homeassistant.components.sensor import SensorDeviceClass, SensorEntity
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity import DeviceInfo
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import (
    ATTR_AT_PLATFORM,
    ATTR_DIRECTION,
    ATTR_DISRUPTIONS,
    ATTR_DISTANCE,
    ATTR_PLATFORM,
    ATTR_ROUTE,
    ATTR_STOP_ID,
    ATTR_STOP_NAME,
    ATTR_UPCOMING,
    CONF_TRACKED_ENTITY,
    DOMAIN,
)
from .coordinator import PTVNearestStationCoordinator


async def async_setup_entry(
    hass: HomeAssistant, entry: ConfigEntry, async_add_entities: AddEntitiesCallback
) -> None:
    coordinator: PTVNearestStationCoordinator = hass.data[DOMAIN][entry.entry_id]
    async_add_entities(
        [
            PTVNearestStationSensor(coordinator, entry),
            PTVNextDepartureSensor(coordinator, entry),
            PTVDisruptionsSensor(coordinator, entry),
        ]
    )


class _PTVBaseEntity(CoordinatorEntity[PTVNearestStationCoordinator], SensorEntity):
    def __init__(
        self, coordinator: PTVNearestStationCoordinator, entry: ConfigEntry
    ) -> None:
        super().__init__(coordinator)
        self._entry = entry
        self._tracked_entity_id = entry.data[CONF_TRACKED_ENTITY]

    @property
    def device_info(self) -> DeviceInfo:
        return DeviceInfo(
            identifiers={(DOMAIN, self._tracked_entity_id)},
            name=f"PTV Nearest Train ({self._tracked_entity_id})",
            manufacturer="Public Transport Victoria",
            model="Nearest Station Tracker",
        )


class PTVNearestStationSensor(_PTVBaseEntity):
    """Shows which train station is currently nearest to the tracked entity."""

    _attr_icon = "mdi:map-marker-distance"

    def __init__(
        self, coordinator: PTVNearestStationCoordinator, entry: ConfigEntry
    ) -> None:
        super().__init__(coordinator, entry)
        self._attr_unique_id = f"{DOMAIN}_{self._tracked_entity_id}_nearest_station"
        self._attr_name = "Nearest Train Station"

    @property
    def native_value(self):
        return self.coordinator.data.get("stop_name")

    @property
    def extra_state_attributes(self) -> dict:
        return {
            ATTR_STOP_ID: self.coordinator.data.get("stop_id"),
            ATTR_DISTANCE: self.coordinator.data.get("distance_m"),
        }


class PTVNextDepartureSensor(_PTVBaseEntity):
    """Shows the next scheduled/estimated departure from the nearest station."""

    _attr_device_class = SensorDeviceClass.TIMESTAMP
    _attr_icon = "mdi:train"

    def __init__(
        self, coordinator: PTVNearestStationCoordinator, entry: ConfigEntry
    ) -> None:
        super().__init__(coordinator, entry)
        self._attr_unique_id = f"{DOMAIN}_{self._tracked_entity_id}_next_departure"
        self._attr_name = "Next Departure"

    @property
    def native_value(self):
        departures = self.coordinator.data.get("departures", [])
        if not departures:
            return None
        raw_time = departures[0]["departure_time"]
        try:
            return datetime.fromisoformat(raw_time.replace("Z", "+00:00"))
        except (ValueError, AttributeError):
            return None

    @property
    def extra_state_attributes(self) -> dict:
        departures = self.coordinator.data.get("departures", [])
        upcoming = [
            {
                "departure_time": d["departure_time"],
                "scheduled": d["scheduled"],
                "estimated": d["estimated"],
                ATTR_PLATFORM: d["platform_number"],
                ATTR_DIRECTION: d["direction_name"],
                ATTR_ROUTE: d["route_name"],
                ATTR_AT_PLATFORM: d["at_platform"],
                "disruptions": d["disruptions"],
            }
            for d in departures
        ]
        return {
            ATTR_STOP_NAME: self.coordinator.data.get("stop_name"),
            ATTR_DISTANCE: self.coordinator.data.get("distance_m"),
            ATTR_UPCOMING: upcoming,
        }


class PTVDisruptionsSensor(_PTVBaseEntity):
    """Shows the count of current disruptions affecting the nearest station."""

    _attr_icon = "mdi:alert-circle-outline"
    _attr_native_unit_of_measurement = "disruptions"

    def __init__(
        self, coordinator: PTVNearestStationCoordinator, entry: ConfigEntry
    ) -> None:
        super().__init__(coordinator, entry)
        self._attr_unique_id = f"{DOMAIN}_{self._tracked_entity_id}_disruptions"
        self._attr_name = "Disruptions"

    @property
    def native_value(self) -> int:
        return len(self.coordinator.data.get("disruptions", []))

    @property
    def extra_state_attributes(self) -> dict:
        return {
            ATTR_STOP_NAME: self.coordinator.data.get("stop_name"),
            ATTR_DISRUPTIONS: self.coordinator.data.get("disruptions", []),
        }
