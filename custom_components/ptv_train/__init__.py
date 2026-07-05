"""The PTV Train Departures integration."""
from __future__ import annotations

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import Event, HomeAssistant, callback
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.event import async_track_state_change_event

from .api import PTVApiClient
from .const import (
    CONF_API_KEY,
    CONF_DEVID,
    CONF_MAX_DISTANCE,
    CONF_MAX_RESULTS,
    CONF_SCAN_INTERVAL,
    CONF_TRACKED_ENTITY,
    DEFAULT_MAX_DISTANCE,
    DEFAULT_MAX_RESULTS,
    DEFAULT_SCAN_INTERVAL,
    DOMAIN,
)
from .coordinator import PTVNearestStationCoordinator

PLATFORMS = ["sensor"]


async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """Set up PTV Train Departures from a config entry."""
    session = async_get_clientsession(hass)
    client = PTVApiClient(session, entry.data[CONF_DEVID], entry.data[CONF_API_KEY])
    tracked_entity_id = entry.data[CONF_TRACKED_ENTITY]

    coordinator = PTVNearestStationCoordinator(
        hass,
        client,
        tracked_entity_id=tracked_entity_id,
        max_results=entry.options.get(CONF_MAX_RESULTS, DEFAULT_MAX_RESULTS),
        scan_interval=entry.options.get(CONF_SCAN_INTERVAL, DEFAULT_SCAN_INTERVAL),
        max_distance=entry.options.get(CONF_MAX_DISTANCE, DEFAULT_MAX_DISTANCE),
    )
    await coordinator.async_config_entry_first_refresh()

    hass.data.setdefault(DOMAIN, {})[entry.entry_id] = coordinator
    entry.async_on_unload(entry.add_update_listener(async_update_options))

    @callback
    def _tracked_entity_moved(event: Event) -> None:
        """Refresh immediately when the followed entity's state changes,
        so a change of location (e.g. leaving home) is picked up right away
        instead of waiting for the next scheduled poll."""
        hass.async_create_task(coordinator.async_request_refresh())

    entry.async_on_unload(
        async_track_state_change_event(
            hass, [tracked_entity_id], _tracked_entity_moved
        )
    )

    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    return True


async def async_update_options(hass: HomeAssistant, entry: ConfigEntry) -> None:
    """Reload the entry when options change (e.g. scan interval)."""
    await hass.config_entries.async_reload(entry.entry_id)


async def async_unload_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """Unload a config entry."""
    unloaded = await hass.config_entries.async_unload_platforms(entry, PLATFORMS)
    if unloaded:
        hass.data[DOMAIN].pop(entry.entry_id)
    return unloaded
