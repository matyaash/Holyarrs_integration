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
    # Layout the Upcoming Media Card uses unless the card sets its own.
    card_lines: tuple[str, str, str, str, str]
    card_icon: str


SENSORS = (
    HolyArrsSensorDescription(
        key="upcoming_episodes",
        translation_key="upcoming_episodes",
        category=CATEGORY_SHOWS,
        native_unit_of_measurement="episodes",
        icon="mdi:television",
        card_lines=("$title", "$episode", "$release", "$number - $runtime", "$studio"),
        card_icon="mdi:television",
    ),
    HolyArrsSensorDescription(
        key="upcoming_movies",
        translation_key="upcoming_movies",
        category=CATEGORY_MOVIES,
        native_unit_of_measurement="movies",
        icon="mdi:movie-open",
        card_lines=("$title", "$episode", "$release", "$genres", "$number - $runtime"),
        card_icon="mdi:movie-open",
    ),
    HolyArrsSensorDescription(
        key="upcoming_albums",
        translation_key="upcoming_albums",
        category=CATEGORY_MUSIC,
        native_unit_of_measurement="albums",
        icon="mdi:album",
        card_lines=("$title", "$episode", "$release", "$number - $runtime", "$genres"),
        card_icon="mdi:album",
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
    # Long lists with picture addresses: not kept in history.
    _unrecorded_attributes = frozenset({"items", "data"})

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
    def entity_picture(self) -> str | None:
        """Show the next item's wide picture (or poster) in place of the icon.

        Looks past the sensor's day window, so a quiet week still has a
        picture; with nothing ahead at all, the icon is shown.
        """
        now = dt_util.now()
        image = self.coordinator.image_url
        for item in self.coordinator.data:
            if item.category != self.entity_description.category or item.end_local <= now:
                continue
            for link in (item.fanart, item.still, item.poster):
                if url := image(link):
                    return url
        return None

    @property
    def native_value(self) -> int:
        """Return the number of upcoming dates."""
        return len(self._upcoming())

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        """List the upcoming dates."""
        items = self._upcoming()[:MAX_LISTED]
        image = self.coordinator.image_url
        lines = self.entity_description.card_lines
        card_template = {
            "title_default": lines[0],
            "line1_default": lines[1],
            "line2_default": lines[2],
            "line3_default": lines[3],
            "line4_default": lines[4],
            "icon": self.entity_description.card_icon,
        }
        return {
            "days": self._days,
            "items": [item.as_attribute(image) for item in items],
            # The Upcoming Media Card reads this list: a layout, then the items.
            "data": [card_template, *(item.as_media_card(image) for item in items)],
        }
