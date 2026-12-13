"""Calendar entities for HolyArrs: shows, movies and music."""

from __future__ import annotations

from datetime import datetime

from homeassistant.components.calendar import CalendarEntity, CalendarEvent
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers.entity import EntityDescription
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.util import dt as dt_util

from .api import HolyArrsError
from .const import CATEGORIES
from .coordinator import HolyArrsConfigEntry
from .entity import HolyArrsEntity

CALENDARS = tuple(EntityDescription(key=c, translation_key=c) for c in CATEGORIES)


async def async_setup_entry(
    hass: HomeAssistant,
    entry: HolyArrsConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Set up HolyArrs calendars."""
    coordinator = entry.runtime_data
    async_add_entities(HolyArrsCalendar(coordinator, d) for d in CALENDARS)


class HolyArrsCalendar(HolyArrsEntity, CalendarEntity):
    """One HolyArrs calendar (shows, movies or music)."""

    @property
    def event(self) -> CalendarEvent | None:
        """Return the current or next event."""
        now = dt_util.now()
        for item in self.coordinator.data:
            if item.category == self.entity_description.key and item.end_local > now:
                return item.as_event()
        return None

    async def async_get_events(
        self, hass: HomeAssistant, start_date: datetime, end_date: datetime
    ) -> list[CalendarEvent]:
        """Return events between start_date and end_date."""
        key = self.entity_description.key
        try:
            items = await self.coordinator.async_get_range(start_date, end_date, key)
        except HolyArrsError as err:
            raise HomeAssistantError(f"Could not read the HolyArrs calendar: {err}") from err
        return [item.as_event() for item in items if item.category == key]
