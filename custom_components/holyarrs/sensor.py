"""Upcoming-count sensors for HolyArrs."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, time, timedelta
from typing import Any

from homeassistant.components.sensor import SensorEntity, SensorEntityDescription
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.util import dt as dt_util

from .const import (
    CATEGORY_MOVIES,
    CATEGORY_MUSIC,
    CATEGORY_SHOWS,
    CONF_UPCOMING_DAYS,
    DEFAULT_UPCOMING_DAYS,
)
from .coordinator import HolyArrsConfigEntry, HolyArrsCoordinator
from .entity import HolyArrsEntity
from .items import HolyArrsItem

MAX_LISTED = 25


@dataclass(frozen=True, kw_only=True)
class HolyArrsSensorDescription(SensorEntityDescription):
    """Describes a HolyArrs upcoming sensor."""

    category: str


SENSORS = (
    HolyArrsSensorDescription(
        key="upcoming_episodes",
        translation_key="upcoming_episodes",
        category=CATEGORY_SHOWS,
        native_unit_of_measurement="episodes",
        icon="mdi:television",
    ),
    HolyArrsSensorDescription(
        key="upcoming_movies",
        translation_key="upcoming_movies",
        category=CATEGORY_MOVIES,
        native_unit_of_measurement="movies",
        icon="mdi:movie-open",
    ),
    HolyArrsSensorDescription(
        key="upcoming_albums",
        translation_key="upcoming_albums",
        category=CATEGORY_MUSIC,
        native_unit_of_measurement="albums",
        icon="mdi:album",
    ),
)


async def async_setup_entry(
    hass: HomeAssistant,
    entry: HolyArrsConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Set up HolyArrs sensors."""
    coordinator = entry.runtime_data
    async_add_entities(HolyArrsUpcomingSensor(coordinator, d) for d in SENSORS)


class HolyArrsUpcomingSensor(HolyArrsEntity, SensorEntity):
    """How many dates of one kind are coming up in the next days."""

    entity_description: HolyArrsSensorDescription
    _unrecorded_attributes = frozenset({"items"})

    def __init__(
        self, coordinator: HolyArrsCoordinator, description: HolyArrsSensorDescription
    ) -> None:
        """Initialize."""
        super().__init__(coordinator, description)
        self._days: int = coordinator.config_entry.options.get(
            CONF_UPCOMING_DAYS, DEFAULT_UPCOMING_DAYS
        )

    def _upcoming(self) -> list[HolyArrsItem]:
        start = datetime.combine(dt_util.now().date(), time.min, dt_util.get_default_time_zone())
        end = start + timedelta(days=self._days)
        return [
            item
            for item in self.coordinator.data
            if item.category == self.entity_description.category
            and start <= item.start_local < end
        ]

    @property
    def native_value(self) -> int:
        """Return the number of upcoming dates."""
        return len(self._upcoming())

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        """List the upcoming dates."""
        items = self._upcoming()
        return {
            "days": self._days,
            "items": [item.as_attribute() for item in items[:MAX_LISTED]],
        }
