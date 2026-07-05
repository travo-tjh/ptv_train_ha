"""Config flow for PTV Train Departures."""
from __future__ import annotations

import logging
from typing import Any

import voluptuous as vol
from homeassistant import config_entries
from homeassistant.core import callback
from homeassistant.helpers import selector
from homeassistant.helpers.aiohttp_client import async_get_clientsession

from .api import PTVApiClient, PTVApiError, PTVAuthError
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

_LOGGER = logging.getLogger(__name__)


class PTVConfigFlow(config_entries.ConfigFlow, domain=DOMAIN):
    """Set up credentials and pick an entity whose location we follow.

    On every poll, the nearest train station to that entity's current
    location is looked up via PTV's Stops Nearby API, so "home" and "on the
    phone, out and about" both just work automatically.
    """

    VERSION = 1

    async def async_step_user(
        self, user_input: dict[str, Any] | None = None
    ) -> config_entries.FlowResult:
        errors: dict[str, str] = {}

        if user_input is not None:
            tracked_entity_id = user_input[CONF_TRACKED_ENTITY]

            await self.async_set_unique_id(f"{DOMAIN}_{tracked_entity_id}")
            self._abort_if_unique_id_configured()

            state = self.hass.states.get(tracked_entity_id)
            if state is None:
                errors["base"] = "entity_not_found"
            elif (
                state.attributes.get("latitude") is None
                or state.attributes.get("longitude") is None
            ):
                errors["base"] = "entity_no_location"
            else:
                session = async_get_clientsession(self.hass)
                client = PTVApiClient(
                    session, user_input[CONF_DEVID], user_input[CONF_API_KEY]
                )
                try:
                    await client.health_check()
                except PTVAuthError:
                    errors["base"] = "invalid_auth"
                except PTVApiError:
                    errors["base"] = "cannot_connect"

            if not errors:
                friendly = state.name if state else tracked_entity_id
                return self.async_create_entry(
                    title=f"PTV nearest station ({friendly})",
                    data={
                        CONF_DEVID: user_input[CONF_DEVID],
                        CONF_API_KEY: user_input[CONF_API_KEY],
                        CONF_TRACKED_ENTITY: tracked_entity_id,
                    },
                    options={
                        CONF_MAX_RESULTS: DEFAULT_MAX_RESULTS,
                        CONF_SCAN_INTERVAL: DEFAULT_SCAN_INTERVAL,
                        CONF_MAX_DISTANCE: DEFAULT_MAX_DISTANCE,
                    },
                )

        schema = vol.Schema(
            {
                vol.Required(CONF_DEVID): str,
                vol.Required(CONF_API_KEY): str,
                vol.Required(CONF_TRACKED_ENTITY): selector.EntitySelector(
                    selector.EntitySelectorConfig(
                        domain=["device_tracker", "person"]
                    )
                ),
            }
        )
        return self.async_show_form(
            step_id="user", data_schema=schema, errors=errors
        )

    @staticmethod
    @callback
    def async_get_options_flow(
        config_entry: config_entries.ConfigEntry,
    ) -> PTVOptionsFlow:
        return PTVOptionsFlow(config_entry)


class PTVOptionsFlow(config_entries.OptionsFlow):
    """Let the user tweak polling interval, result count and search radius."""

    def __init__(self, config_entry: config_entries.ConfigEntry) -> None:
        self._config_entry = config_entry

    async def async_step_init(
        self, user_input: dict[str, Any] | None = None
    ) -> config_entries.FlowResult:
        if user_input is not None:
            return self.async_create_entry(title="", data=user_input)

        current = self._config_entry.options
        schema = vol.Schema(
            {
                vol.Required(
                    CONF_MAX_RESULTS,
                    default=current.get(CONF_MAX_RESULTS, DEFAULT_MAX_RESULTS),
                ): vol.All(int, vol.Range(min=1, max=20)),
                vol.Required(
                    CONF_SCAN_INTERVAL,
                    default=current.get(CONF_SCAN_INTERVAL, DEFAULT_SCAN_INTERVAL),
                ): vol.All(int, vol.Range(min=30, max=3600)),
                vol.Required(
                    CONF_MAX_DISTANCE,
                    default=current.get(CONF_MAX_DISTANCE, DEFAULT_MAX_DISTANCE),
                ): vol.All(int, vol.Range(min=100, max=20000)),
            }
        )
        return self.async_show_form(step_id="init", data_schema=schema)
