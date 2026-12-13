"""Config flow for HolyArrs: an address and an API key."""

from __future__ import annotations

from collections.abc import Mapping
from datetime import timedelta
import logging
from typing import Any

import voluptuous as vol

from homeassistant.config_entries import ConfigFlow, ConfigFlowResult, OptionsFlow
from homeassistant.const import CONF_API_KEY, CONF_URL, CONF_VERIFY_SSL
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.selector import (
    NumberSelector,
    NumberSelectorConfig,
    NumberSelectorMode,
    TextSelector,
    TextSelectorConfig,
    TextSelectorType,
)
from homeassistant.util import dt as dt_util

from .api import (
    HolyArrsAuthError,
    HolyArrsClient,
    HolyArrsConnectionError,
    HolyArrsScopeError,
    normalize_url,
)
from .const import (
    CONF_UPCOMING_DAYS,
    DEFAULT_NAME,
    DEFAULT_UPCOMING_DAYS,
    DEFAULT_URL,
    DOMAIN,
    LOOKAHEAD_DAYS,
)
from .coordinator import HolyArrsConfigEntry

_LOGGER = logging.getLogger(__name__)

API_KEY_SELECTOR = TextSelector(TextSelectorConfig(type=TextSelectorType.PASSWORD))
URL_SELECTOR = TextSelector(TextSelectorConfig(type=TextSelectorType.URL))


async def _validate(hass: HomeAssistant, data: Mapping[str, Any]) -> dict[str, str]:
    """Try the address and key; return form errors (empty when fine)."""
    try:
        url = normalize_url(data[CONF_URL])
    except ValueError:
        return {CONF_URL: "invalid_url"}
    session = async_get_clientsession(hass, verify_ssl=data.get(CONF_VERIFY_SSL, True))
    client = HolyArrsClient(session, url, data[CONF_API_KEY])
    today = dt_util.now().date()
    try:
        await client.async_get_calendar(today, today + timedelta(days=1))
    except HolyArrsScopeError:
        return {"base": "insufficient_scope"}
    except HolyArrsAuthError:
        return {"base": "invalid_auth"}
    except HolyArrsConnectionError as err:
        _LOGGER.debug("Cannot connect to HolyArrs: %s", err)
        return {"base": "cannot_connect"}
    except Exception:
        _LOGGER.exception("Unexpected error talking to HolyArrs")
        return {"base": "unknown"}
    return {}


class HolyArrsConfigFlow(ConfigFlow, domain=DOMAIN):
    """Handle a config flow for HolyArrs."""

    VERSION = 1

    async def async_step_user(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Ask for the address and API key."""
        errors: dict[str, str] = {}
        if user_input is not None:
            errors = await _validate(self.hass, user_input)
            if not errors:
                user_input[CONF_URL] = normalize_url(user_input[CONF_URL])
                await self.async_set_unique_id(user_input[CONF_URL].lower())
                self._abort_if_unique_id_configured()
                return self.async_create_entry(title=DEFAULT_NAME, data=user_input)

        defaults = user_input or {}
        schema = vol.Schema(
            {
                vol.Required(CONF_URL, default=defaults.get(CONF_URL, DEFAULT_URL)): URL_SELECTOR,
                vol.Required(CONF_API_KEY): API_KEY_SELECTOR,
                vol.Optional(
                    CONF_VERIFY_SSL, default=defaults.get(CONF_VERIFY_SSL, True)
                ): bool,
            }
        )
        return self.async_show_form(step_id="user", data_schema=schema, errors=errors)

    async def async_step_reauth(
        self, entry_data: Mapping[str, Any]
    ) -> ConfigFlowResult:
        """Start reauth when the key is refused."""
        return await self.async_step_reauth_confirm()

    async def async_step_reauth_confirm(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Ask for a new API key."""
        entry = self._get_reauth_entry()
        errors: dict[str, str] = {}
        if user_input is not None:
            data = {**entry.data, CONF_API_KEY: user_input[CONF_API_KEY]}
            errors = await _validate(self.hass, data)
            if not errors:
                return self.async_update_reload_and_abort(entry, data=data)
        return self.async_show_form(
            step_id="reauth_confirm",
            data_schema=vol.Schema({vol.Required(CONF_API_KEY): API_KEY_SELECTOR}),
            description_placeholders={"url": entry.data[CONF_URL]},
            errors=errors,
        )

    async def async_step_reconfigure(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Change the address, key or certificate check."""
        entry = self._get_reconfigure_entry()
        errors: dict[str, str] = {}
        if user_input is not None:
            errors = await _validate(self.hass, user_input)
            if not errors:
                user_input[CONF_URL] = normalize_url(user_input[CONF_URL])
                await self.async_set_unique_id(user_input[CONF_URL].lower())
                self._abort_if_unique_id_mismatch(reason="wrong_server")
                return self.async_update_reload_and_abort(entry, data=user_input)
        current = user_input or entry.data
        schema = vol.Schema(
            {
                vol.Required(CONF_URL, default=current.get(CONF_URL, "")): URL_SELECTOR,
                vol.Required(CONF_API_KEY, default=current.get(CONF_API_KEY, "")): API_KEY_SELECTOR,
                vol.Optional(CONF_VERIFY_SSL, default=current.get(CONF_VERIFY_SSL, True)): bool,
            }
        )
        return self.async_show_form(step_id="reconfigure", data_schema=schema, errors=errors)

    @staticmethod
    @callback
    def async_get_options_flow(config_entry: HolyArrsConfigEntry) -> OptionsFlow:
        """Return the options flow."""
        return HolyArrsOptionsFlow()


class HolyArrsOptionsFlow(OptionsFlow):
    """Options: how many days the upcoming sensors look ahead."""

    async def async_step_init(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Manage the options."""
        if user_input is not None:
            return self.async_create_entry(
                data={CONF_UPCOMING_DAYS: int(user_input[CONF_UPCOMING_DAYS])}
            )
        days = self.config_entry.options.get(CONF_UPCOMING_DAYS, DEFAULT_UPCOMING_DAYS)
        schema = vol.Schema(
            {
                vol.Required(CONF_UPCOMING_DAYS, default=days): NumberSelector(
                    NumberSelectorConfig(
                        min=1, max=LOOKAHEAD_DAYS, step=1, mode=NumberSelectorMode.BOX
                    )
                ),
            }
        )
        return self.async_show_form(step_id="init", data_schema=schema)
