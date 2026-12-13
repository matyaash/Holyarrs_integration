"""Data update coordinator for HolyArrs."""

from __future__ import annotations

from datetime import datetime, timedelta
import logging

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import ConfigEntryAuthFailed
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed
from homeassistant.util import dt as dt_util

from .api import HolyArrsAuthError, HolyArrsClient, HolyArrsError
from .artwork import image_url, new_token
from .const import DOMAIN, LOOKAHEAD_DAYS, UPDATE_INTERVAL
from .items import HolyArrsItem, parse_items

_LOGGER = logging.getLogger(__name__)

type HolyArrsConfigEntry = ConfigEntry[HolyArrsCoordinator]


class HolyArrsCoordinator(DataUpdateCoordinator[list[HolyArrsItem]]):
    """Fetch the upcoming HolyArrs calendar."""

    config_entry: HolyArrsConfigEntry

    def __init__(
        self, hass: HomeAssistant, entry: HolyArrsConfigEntry, client: HolyArrsClient
    ) -> None:
        """Initialize."""
        super().__init__(
            hass,
            _LOGGER,
            config_entry=entry,
            name=DOMAIN,
            update_interval=UPDATE_INTERVAL,
        )
        self.client = client
        self.image_token = new_token()

    def image_url(self, link: str) -> str | None:
        """Return a browser-loadable address for a HolyArrs picture link."""
        return image_url(self.config_entry.entry_id, self.image_token, link)

    async def _async_update_data(self) -> list[HolyArrsItem]:
        today = dt_util.now().date()
        try:
            raw = await self.client.async_get_calendar(
                today - timedelta(days=1), today + timedelta(days=LOOKAHEAD_DAYS + 1)
            )
        except HolyArrsAuthError as err:
            raise ConfigEntryAuthFailed(str(err)) from err
        except HolyArrsError as err:
            raise UpdateFailed(str(err)) from err
        return parse_items(raw)

    async def async_get_range(
        self, start: datetime, end: datetime, titles: str
    ) -> list[HolyArrsItem]:
        """Fetch items overlapping [start, end) for one kind of title."""
        # HolyArrs works in UTC days; pad a day each side and filter here.
        first = dt_util.as_utc(start).date() - timedelta(days=1)
        last = dt_util.as_utc(end).date() + timedelta(days=2)
        try:
            raw = await self.client.async_get_calendar(first, last, titles)
        except HolyArrsAuthError as err:
            self.config_entry.async_start_reauth(self.hass)
            raise HolyArrsError(str(err)) from err
        return [
            item
            for item in parse_items(raw)
            if item.end_local > start and item.start_local < end
        ]
