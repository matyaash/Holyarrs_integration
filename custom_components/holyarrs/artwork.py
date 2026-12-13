"""Pass HolyArrs pictures through Home Assistant.

HolyArrs serves stored artwork only with the API key, which a browser
showing a dashboard does not have. Home Assistant fetches the picture with
the key and hands it on. The address carries a random token made at each
start, like camera pictures do; only HolyArrs picture addresses are allowed.
"""

from __future__ import annotations

from hmac import compare_digest
from http import HTTPStatus
import logging
import secrets
from urllib.parse import unquote

from aiohttp import web

from homeassistant.components.http import HomeAssistantView
from homeassistant.config_entries import ConfigEntryState
from homeassistant.core import HomeAssistant, callback

from .api import ARTWORK_PREFIXES, HolyArrsError
from .const import DOMAIN

_LOGGER = logging.getLogger(__name__)

VIEW_ROOT = "/api/holyarrs/artwork"
_REGISTERED = f"{DOMAIN}_artwork_view"


def new_token() -> str:
    """Return a fresh random token for picture addresses."""
    return secrets.token_urlsafe(24)


def image_url(entry_id: str, token: str, link: str) -> str | None:
    """Return an address a browser can load for a HolyArrs picture link."""
    if not link:
        return None
    if link.startswith(("https://", "http://")):
        return link
    if link.startswith(ARTWORK_PREFIXES):
        return f"{VIEW_ROOT}/{entry_id}/{token}{link}"
    return None


@callback
def async_register_view(hass: HomeAssistant) -> None:
    """Register the pass-through once."""
    if hass.data.get(_REGISTERED):
        return
    hass.http.register_view(HolyArrsArtworkView(hass))
    hass.data[_REGISTERED] = True


class HolyArrsArtworkView(HomeAssistantView):
    """Serve one HolyArrs picture."""

    url = VIEW_ROOT + "/{entry_id}/{token}/{path:.+}"
    name = "api:holyarrs:artwork"
    requires_auth = False

    def __init__(self, hass: HomeAssistant) -> None:
        """Initialize."""
        self.hass = hass

    async def get(
        self, request: web.Request, entry_id: str, token: str, path: str
    ) -> web.StreamResponse:
        """Fetch the picture from HolyArrs and return it."""
        entry = self.hass.config_entries.async_get_entry(entry_id)
        if (
            entry is None
            or entry.domain != DOMAIN
            or entry.state is not ConfigEntryState.LOADED
            or not compare_digest(token, entry.runtime_data.image_token)
        ):
            return web.Response(status=HTTPStatus.NOT_FOUND)

        # Keep HolyArrs' own encoding of the path as it gave it.
        rest = request.rel_url.raw_path[len(f"{VIEW_ROOT}/{entry_id}/{token}") :]
        if not rest.startswith(ARTWORK_PREFIXES) or ".." in unquote(rest).split("/"):
            return web.Response(status=HTTPStatus.NOT_FOUND)
        if request.query_string:
            rest += "?" + request.rel_url.raw_query_string

        try:
            body, content_type = await entry.runtime_data.client.async_get_image(rest)
        except HolyArrsError as err:
            _LOGGER.debug("Picture %s not available: %s", rest, err)
            return web.Response(status=HTTPStatus.BAD_GATEWAY)
        return web.Response(
            body=body,
            content_type=content_type,
            headers={"Cache-Control": "private, max-age=86400"},
        )
