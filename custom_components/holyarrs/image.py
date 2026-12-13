"""Image entities: the next episode's, movie's and album's picture.

Picture entity, picture glance and picture cards show image entities, so
these let a dashboard show the fanart of what is coming next.
"""

from __future__ import annotations

from dataclasses import dataclass
import logging
from typing import Any

from homeassistant.components.image import ImageEntity, ImageEntityDescription
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.util import dt as dt_util

from .api import ARTWORK_PREFIXES, HolyArrsError
from .const import CATEGORY_MOVIES, CATEGORY_MUSIC, CATEGORY_SHOWS
from .coordinator import HolyArrsConfigEntry, HolyArrsCoordinator
from .entity import HolyArrsEntity
from .items import HolyArrsItem

_LOGGER = logging.getLogger(__name__)


@dataclass(frozen=True, kw_only=True)
class HolyArrsImageDescription(ImageEntityDescription):
    """Describes a 'next' picture."""

    category: str


IMAGES = (
    HolyArrsImageDescription(key="next_episode", translation_key="next_episode", category=CATEGORY_SHOWS),
    HolyArrsImageDescription(key="next_movie", translation_key="next_movie", category=CATEGORY_MOVIES),
    HolyArrsImageDescription(key="next_album", translation_key="next_album", category=CATEGORY_MUSIC),
)


async def async_setup_entry(
    hass: HomeAssistant,
    entry: HolyArrsConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Set up HolyArrs image entities."""
    coordinator = entry.runtime_data
    async_add_entities(HolyArrsNextImage(coordinator, d) for d in IMAGES)


def _fetchable(link: str) -> bool:
    return link.startswith(("https://", "http://", *ARTWORK_PREFIXES))


class HolyArrsNextImage(HolyArrsEntity, ImageEntity):
    """The wide picture (or poster) of the next item of one kind."""

    entity_description: HolyArrsImageDescription

    def __init__(
        self, coordinator: HolyArrsCoordinator, description: HolyArrsImageDescription
    ) -> None:
        """Initialize."""
        super().__init__(coordinator, description)
        ImageEntity.__init__(self, coordinator.hass)
        self._item: HolyArrsItem | None = None
        self._link = ""
        self._cache: tuple[str, bytes, str] | None = None
        self._update_pick()

    def _pick(self) -> tuple[HolyArrsItem | None, str]:
        now = dt_util.now()
        for item in self.coordinator.data or []:
            if item.category != self.entity_description.category or item.end_local <= now:
                continue
            for link in (item.fanart, item.still, item.poster):
                if link and _fetchable(link):
                    return item, link
        return None, ""

    def _update_pick(self) -> None:
        item, link = self._pick()
        self._item = item
        if link != self._link:
            self._link = link
            self._cache = None
            self._attr_image_last_updated = dt_util.utcnow() if link else None

    @callback
    def _handle_coordinator_update(self) -> None:
        self._update_pick()
        super()._handle_coordinator_update()

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        """Say which item the picture belongs to."""
        item = self._item
        if item is None:
            return {}
        return {
            "title": item.summary,
            "kind": item.kind,
            "start": item.start.isoformat(),
        }

    async def async_image(self) -> bytes | None:
        """Return the picture's bytes."""
        link = self._link
        if not link:
            return None
        if self._cache and self._cache[0] == link:
            self._attr_content_type = self._cache[2]
            return self._cache[1]
        client = self.coordinator.client
        try:
            if link.startswith(ARTWORK_PREFIXES):
                body, content_type = await client.async_get_image(link)
            else:
                body, content_type = await client.async_get_public_image(link)
        except HolyArrsError as err:
            _LOGGER.debug("Picture %s not available: %s", link, err)
            return None
        self._cache = (link, body, content_type)
        self._attr_content_type = content_type
        return body
