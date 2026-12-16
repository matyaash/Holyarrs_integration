"""Small async client for the HolyArrs JSON API."""

from __future__ import annotations

from datetime import date, timedelta
from typing import Any
from urllib.parse import urlsplit, urlunsplit

import aiohttp
from yarl import URL

from .const import MAX_WINDOW_DAYS

REQUEST_TIMEOUT = aiohttp.ClientTimeout(total=30)

# Pictures HolyArrs serves only with a key; nothing else may be fetched
# through the picture pass-through.
ARTWORK_PREFIXES = ("/api/v1/artwork/", "/api/v1/music-trending/art/")
MAX_IMAGE_BYTES = 15 * 1024 * 1024


class HolyArrsError(Exception):
    """Generic HolyArrs error."""


class HolyArrsConnectionError(HolyArrsError):
    """HolyArrs could not be reached or gave an unexpected answer."""


class HolyArrsAuthError(HolyArrsError):
    """The API key was refused (401)."""


class HolyArrsScopeError(HolyArrsAuthError):
    """The API key is valid but its scope does not cover the route (403)."""


def normalize_url(url: str) -> str:
    """Return the HolyArrs base address without trailing slash or /api/v1.

    Raises ValueError when it is not an http(s) address.
    """
    url = url.strip()
    if "://" not in url:
        url = f"http://{url}"
    parts = urlsplit(url)
    if parts.scheme not in ("http", "https") or not parts.netloc:
        raise ValueError(url)
    path = parts.path.rstrip("/")
    for suffix in ("/api/v1", "/api"):
        if path.endswith(suffix):
            path = path[: -len(suffix)]
            break
    return urlunsplit((parts.scheme, parts.netloc, path, "", ""))


class HolyArrsClient:
    """Talk to one HolyArrs server."""

    def __init__(self, session: aiohttp.ClientSession, url: str, api_key: str) -> None:
        self._session = session
        self._base = normalize_url(url)
        self._api_key = api_key

    @property
    def base_url(self) -> str:
        """Return the server's base address."""
        return self._base

    async def _get(self, path: str, params: dict[str, str] | None = None) -> Any:
        url = f"{self._base}/api/v1{path}"
        headers = {"X-Api-Key": self._api_key, "Accept": "application/json"}
        try:
            async with self._session.get(
                url, params=params, headers=headers, timeout=REQUEST_TIMEOUT
            ) as resp:
                if resp.status == 401:
                    raise HolyArrsAuthError("API key was refused")
                if resp.status == 403:
                    raise HolyArrsScopeError(
                        "API key is not allowed to read the calendar (needs the 'read' scope)"
                    )
                if resp.status == 404:
                    raise HolyArrsConnectionError(
                        f"{url} was not found; check the address and URL base"
                    )
                if resp.status >= 400:
                    message = await _error_message(resp)
                    raise HolyArrsConnectionError(f"HTTP {resp.status}: {message}")
                try:
                    return await resp.json(content_type=None)
                except ValueError as err:
                    raise HolyArrsConnectionError(
                        f"{url} did not answer with JSON; is this a HolyArrs address?"
                    ) from err
        except (aiohttp.ClientError, TimeoutError) as err:
            raise HolyArrsConnectionError(f"Cannot reach {self._base}: {err}") from err

    async def async_get_image(self, path_qs: str) -> tuple[bytes, str]:
        """Fetch one HolyArrs picture; path_qs is a path under ARTWORK_PREFIXES."""
        if not path_qs.startswith(ARTWORK_PREFIXES):
            raise HolyArrsError("Not a HolyArrs picture address")
        url = URL(self._base + path_qs, encoded=True)
        return await self._read_image(url, {"X-Api-Key": self._api_key})

    async def async_get_public_image(self, url: str) -> tuple[bytes, str]:
        """Fetch a picture from another site (such as TMDB), without the key."""
        if not url.startswith(("https://", "http://")):
            raise HolyArrsError("Not a web address")
        return await self._read_image(URL(url, encoded=True), {})

    async def _read_image(self, url: URL, headers: dict[str, str]) -> tuple[bytes, str]:
        headers = {**headers, "Accept": "image/*"}
        try:
            async with self._session.get(url, headers=headers, timeout=REQUEST_TIMEOUT) as resp:
                if resp.status in (401, 403):
                    raise HolyArrsAuthError(f"Picture refused: HTTP {resp.status}")
                if resp.status >= 400:
                    raise HolyArrsConnectionError(f"HTTP {resp.status}")
                content_type = resp.content_type or ""
                if not content_type.startswith("image/"):
                    raise HolyArrsConnectionError(f"Not a picture: {content_type}")
                length = resp.headers.get("Content-Length", "")
                if length.isdigit() and int(length) > MAX_IMAGE_BYTES:
                    raise HolyArrsConnectionError("Picture too large")
                # Read until the end: a picture arrives in several pieces.
                body = bytearray()
                async for chunk in resp.content.iter_chunked(64 * 1024):
                    body.extend(chunk)
                    if len(body) > MAX_IMAGE_BYTES:
                        raise HolyArrsConnectionError("Picture too large")
                return bytes(body), content_type
        except (aiohttp.ClientError, TimeoutError) as err:
            raise HolyArrsConnectionError(f"Cannot fetch picture: {err}") from err

    async def async_get_calendar(
        self, start: date, end: date, titles: str = "all"
    ) -> list[dict[str, Any]]:
        """Return calendar dates in [start, end).

        Windows longer than HolyArrs allows are split into several calls.
        """
        entries: list[dict[str, Any]] = []
        cursor = start
        while cursor < end:
            chunk_end = min(end, cursor + timedelta(days=MAX_WINDOW_DAYS))
            data = await self._get(
                "/calendar",
                {
                    "from": cursor.isoformat(),
                    "to": chunk_end.isoformat(),
                    "titles": titles,
                },
            )
            if not isinstance(data, dict) or not isinstance(data.get("dates"), list):
                raise HolyArrsConnectionError("Unexpected calendar answer from HolyArrs")
            entries.extend(d for d in data["dates"] if isinstance(d, dict))
            cursor = chunk_end
        return entries


async def _error_message(resp: aiohttp.ClientResponse) -> str:
    try:
        body = await resp.json(content_type=None)
    except (ValueError, aiohttp.ClientError):
        return resp.reason or "error"
    if isinstance(body, dict) and body.get("error"):
        return str(body["error"])
    return resp.reason or "error"
