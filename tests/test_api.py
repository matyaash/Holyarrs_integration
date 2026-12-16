"""Tests for the HolyArrs client against a real local server."""

import asyncio

import aiohttp
from aiohttp import web
from aiohttp.test_utils import TestServer

from custom_components.holyarrs.api import HolyArrsClient

PICTURE = bytes(range(256)) * 4000  # about 1 MB


async def _slow_picture(request: web.Request) -> web.StreamResponse:
    """Send the picture in several pieces with pauses, like a real network."""
    resp = web.StreamResponse(headers={"Content-Type": "image/jpeg"})
    await resp.prepare(request)
    for i in range(0, len(PICTURE), 100_000):
        await resp.write(PICTURE[i : i + 100_000])
        await asyncio.sleep(0.01)
    await resp.write_eof()
    return resp


async def test_picture_read_whole_when_sent_in_pieces(socket_enabled) -> None:
    """A picture sent in pieces arrives complete, not just its top part."""
    app = web.Application()
    app.router.add_get("/api/v1/artwork/big.jpg", _slow_picture)
    app.router.add_get("/tmdb/big.jpg", _slow_picture)
    server = TestServer(app, host="127.0.0.1")
    await server.start_server()
    try:
        async with aiohttp.ClientSession() as session:
            client = HolyArrsClient(session, str(server.make_url("/")), "hak_key")
            body, content_type = await client.async_get_image("/api/v1/artwork/big.jpg")
            assert content_type == "image/jpeg"
            assert len(body) == len(PICTURE)
            assert body == PICTURE
            body, _ = await client.async_get_public_image(str(server.make_url("/tmdb/big.jpg")))
            assert body == PICTURE
    finally:
        await server.close()


async def test_picture_too_large_is_refused(socket_enabled, monkeypatch) -> None:
    """The size limit still holds while reading in pieces."""
    import pytest

    from custom_components.holyarrs import api

    monkeypatch.setattr(api, "MAX_IMAGE_BYTES", 300_000)
    app = web.Application()
    app.router.add_get("/api/v1/artwork/big.jpg", _slow_picture)
    server = TestServer(app, host="127.0.0.1")
    await server.start_server()
    try:
        async with aiohttp.ClientSession() as session:
            client = HolyArrsClient(session, str(server.make_url("/")), "hak_key")
            with pytest.raises(api.HolyArrsConnectionError, match="too large"):
                await client.async_get_image("/api/v1/artwork/big.jpg")
    finally:
        await server.close()
