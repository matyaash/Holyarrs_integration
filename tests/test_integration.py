"""Tests for the HolyArrs integration."""

from datetime import timedelta
from http import HTTPStatus

from freezegun.api import FrozenDateTimeFactory
import pytest
from pytest_homeassistant_custom_component.common import MockConfigEntry
from pytest_homeassistant_custom_component.test_util.aiohttp import AiohttpClientMocker

from homeassistant import config_entries
from homeassistant.config_entries import ConfigEntryState
from homeassistant.const import CONF_API_KEY, CONF_URL, CONF_VERIFY_SSL
from homeassistant.core import HomeAssistant
from homeassistant.data_entry_flow import FlowResultType
from homeassistant.helpers import entity_registry as er
from homeassistant.util import dt as dt_util

from custom_components.holyarrs.const import CONF_UPCOMING_DAYS, DOMAIN

URL = "http://holyarrs.test:6262"
CAL = f"{URL}/api/v1/calendar"
KEY = "hak_testkey"

CALENDAR = {
    "from": "2026-12-12",
    "to": "2027-02-11",
    "titles": "all",
    "dates": [
        {
            "title_id": 4, "name": "Severance", "kind": "episode",
            "date": "2026-12-14T02:00:00Z", "item_id": 88, "season": 3, "episode": 2,
            "episode_name": "Hello Ms. Cobel", "air_day": "2026-12-13", "timed": True,
            "runtime": 55, "network": "Apple TV+", "state": "wanted", "keep_up_to_date": True,
            "poster": "/api/v1/artwork/sev%20poster.jpg?v=2",
            "backdrop": "https://image.tmdb.org/t/p/w1280/sev.jpg",
        },
        {
            "title_id": 5, "name": "Quiet Show", "kind": "episode",
            "date": "2026-12-15T00:00:00Z", "item_id": 90, "season": 1, "episode": 1,
            "air_day": "2026-12-15", "timed": False, "state": "in_library", "keep_up_to_date": True,
            "poster": "file:///etc/passwd",
        },
        {
            "title_id": 0, "name": "Followed Show", "kind": "episode", "tmdb": "123",
            "date": "2026-12-20T00:00:00Z", "season": 2, "episode": 1, "air_day": "2026-12-20",
            "timed": False, "keep_up_to_date": False,
        },
        {
            "title_id": 7, "name": "Big Movie", "year": 2026, "kind": "digital",
            "date": "2026-12-16T00:00:00Z", "genres": ["Action"], "cast": ["A", "B"],
            "state": "wanted", "keep_up_to_date": True,
        },
        {
            "title_id": 9, "name": "Some Artist", "kind": "album", "part_id": 3,
            "album": "New Record", "album_type": "album", "tracks": 10, "have": 0,
            "poster": "/api/v1/music-trending/art/poster/abc",
            "date": "2027-01-20T00:00:00Z", "keep_up_to_date": True,
        },
        {"title_id": 10, "name": "Weird", "kind": "something_new", "date": "2026-12-16T00:00:00Z"},
    ],
    "my_follows": 3,
    "people": 1,
}

USER_INPUT = {CONF_URL: URL + "/", CONF_API_KEY: KEY, CONF_VERIFY_SSL: True}


@pytest.fixture
def frozen(freezer: FrozenDateTimeFactory):
    """Freeze time to a known day."""
    freezer.move_to("2026-12-13T12:00:00+00:00")
    return freezer


async def _setup(hass: HomeAssistant, aioclient_mock: AiohttpClientMocker, **options):
    aioclient_mock.get(CAL, json=CALENDAR)
    entry = MockConfigEntry(
        domain=DOMAIN,
        title="HolyArrs",
        unique_id=URL.lower(),
        data={CONF_URL: URL, CONF_API_KEY: KEY, CONF_VERIFY_SSL: True},
        options=options,
    )
    entry.add_to_hass(hass)
    await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    return entry


async def test_user_flow(hass: HomeAssistant, aioclient_mock: AiohttpClientMocker, frozen) -> None:
    """Address and key are all it takes."""
    aioclient_mock.get(CAL, json=CALENDAR)
    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": config_entries.SOURCE_USER}
    )
    assert result["type"] is FlowResultType.FORM
    result = await hass.config_entries.flow.async_configure(result["flow_id"], USER_INPUT)
    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert result["data"][CONF_URL] == URL
    assert result["data"][CONF_API_KEY] == KEY
    # The key went in the header, not the address.
    _, url, _, headers = aioclient_mock.mock_calls[-1]
    assert headers["X-Api-Key"] == KEY
    assert "apikey" not in str(url)
    await hass.async_block_till_done()

    # Same server again is refused.
    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": config_entries.SOURCE_USER}
    )
    result = await hass.config_entries.flow.async_configure(result["flow_id"], USER_INPUT)
    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == "already_configured"


@pytest.mark.parametrize(
    ("kwargs", "error"),
    [
        ({"status": HTTPStatus.UNAUTHORIZED}, "invalid_auth"),
        ({"status": HTTPStatus.FORBIDDEN}, "insufficient_scope"),
        ({"status": HTTPStatus.NOT_FOUND}, "cannot_connect"),
        ({"text": "<html>not json</html>"}, "cannot_connect"),
        ({"exc": TimeoutError}, "cannot_connect"),
    ],
)
async def test_user_flow_errors(
    hass: HomeAssistant, aioclient_mock: AiohttpClientMocker, kwargs, error
) -> None:
    """Errors are shown on the form."""
    aioclient_mock.get(CAL, **kwargs)
    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": config_entries.SOURCE_USER}
    )
    result = await hass.config_entries.flow.async_configure(result["flow_id"], USER_INPUT)
    assert result["type"] is FlowResultType.FORM
    assert result["errors"] == {"base": error}


async def test_url_base_and_bad_url(hass: HomeAssistant, aioclient_mock: AiohttpClientMocker) -> None:
    """A URL base is kept; a pasted /api/v1 is dropped; junk is refused."""
    aioclient_mock.get("https://example.com/holyarrs/api/v1/calendar", json=CALENDAR)
    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": config_entries.SOURCE_USER}
    )
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {**USER_INPUT, CONF_URL: "ftp://nope"}
    )
    assert result["errors"] == {CONF_URL: "invalid_url"}
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {**USER_INPUT, CONF_URL: "https://example.com/holyarrs/api/v1/"}
    )
    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert result["data"][CONF_URL] == "https://example.com/holyarrs"


async def test_entities(hass: HomeAssistant, aioclient_mock: AiohttpClientMocker, frozen) -> None:
    """Calendars and sensors show the right dates."""
    await hass.config.async_set_time_zone("UTC")
    entry = await _setup(hass, aioclient_mock)
    assert entry.state is ConfigEntryState.LOADED

    shows = hass.states.get("calendar.holyarrs_shows")
    assert shows.attributes["message"] == "Severance - S03E02 - Hello Ms. Cobel"
    assert shows.attributes["start_time"] == "2026-12-14 02:00:00"
    assert shows.attributes["end_time"] == "2026-12-14 02:55:00"
    assert "Network: Apple TV+" in shows.attributes["description"]
    assert "Status: Wanted" in shows.attributes["description"]

    movies = hass.states.get("calendar.holyarrs_movies")
    assert movies.attributes["message"] == "Big Movie - Digital release"
    assert movies.attributes["all_day"] is True
    assert movies.attributes["start_time"] == "2026-12-16 00:00:00"

    # Newer Home Assistant stores each calendar's starting colour.
    reg = er.async_get(hass).async_get("calendar.holyarrs_movies")
    if "calendar" in reg.options:
        assert reg.options["calendar"]["color"] == "#F23A2E"

    music = hass.states.get("calendar.holyarrs_music")
    assert music.attributes["message"] == "Some Artist - New Record"

    episodes = hass.states.get("sensor.holyarrs_upcoming_episodes")
    # 13th..19th: the 20th is the eighth day.
    assert episodes.state == "2"
    assert episodes.attributes["items"][1]["title"] == "Quiet Show - S01E01"
    assert hass.states.get("sensor.holyarrs_upcoming_movies").state == "1"
    assert hass.states.get("sensor.holyarrs_upcoming_albums").state == "0"


async def test_options_change_days(hass: HomeAssistant, aioclient_mock: AiohttpClientMocker, frozen) -> None:
    """The options flow sets the sensors' window."""
    await hass.config.async_set_time_zone("UTC")
    entry = await _setup(hass, aioclient_mock)
    result = await hass.config_entries.options.async_init(entry.entry_id)
    result = await hass.config_entries.options.async_configure(
        result["flow_id"], {CONF_UPCOMING_DAYS: 2}
    )
    assert result["type"] is FlowResultType.CREATE_ENTRY
    await hass.async_block_till_done()
    assert entry.options[CONF_UPCOMING_DAYS] == 2
    # Only the timed episode (14th) falls in 13th-14th.
    assert hass.states.get("sensor.holyarrs_upcoming_episodes").state == "1"


async def test_get_events_service(hass: HomeAssistant, aioclient_mock: AiohttpClientMocker, frozen) -> None:
    """calendar.get_events asks HolyArrs for that kind and range."""
    await hass.config.async_set_time_zone("UTC")
    await _setup(hass, aioclient_mock)
    aioclient_mock.clear_requests()
    aioclient_mock.get(CAL, json=CALENDAR)
    start = dt_util.now()
    result = await hass.services.async_call(
        "calendar",
        "get_events",
        {"entity_id": "calendar.holyarrs_shows", "start_date_time": start,
         "end_date_time": start + timedelta(days=8)},
        blocking=True,
        return_response=True,
    )
    events = result["calendar.holyarrs_shows"]["events"]
    assert [e["summary"] for e in events] == [
        "Severance - S03E02 - Hello Ms. Cobel",
        "Quiet Show - S01E01",
        "Followed Show - S02E01",
    ]
    assert events[1]["start"] == "2026-12-15"
    assert "Followed, not in library yet" in events[2]["description"]
    _, url, _, _ = aioclient_mock.mock_calls[-1]
    assert url.query["titles"] == "shows"


async def test_get_events_long_range_splits(hass: HomeAssistant, aioclient_mock: AiohttpClientMocker, frozen) -> None:
    """Ranges over a year become several calls."""
    await hass.config.async_set_time_zone("UTC")
    await _setup(hass, aioclient_mock)
    aioclient_mock.clear_requests()
    aioclient_mock.get(CAL, json=CALENDAR)
    start = dt_util.now()
    await hass.services.async_call(
        "calendar", "get_events",
        {"entity_id": "calendar.holyarrs_movies", "start_date_time": start,
         "end_date_time": start + timedelta(days=500)},
        blocking=True, return_response=True,
    )
    assert aioclient_mock.call_count == 2


async def test_auth_failure_starts_reauth(hass: HomeAssistant, aioclient_mock: AiohttpClientMocker) -> None:
    """A refused key at start-up asks for a new one, and reauth fixes it."""
    aioclient_mock.get(CAL, status=HTTPStatus.UNAUTHORIZED)
    entry = MockConfigEntry(
        domain=DOMAIN, unique_id=URL.lower(),
        data={CONF_URL: URL, CONF_API_KEY: "old", CONF_VERIFY_SSL: True},
    )
    entry.add_to_hass(hass)
    await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    assert entry.state is ConfigEntryState.SETUP_ERROR
    flows = hass.config_entries.flow.async_progress()
    assert len(flows) == 1 and flows[0]["context"]["source"] == "reauth"

    aioclient_mock.clear_requests()
    aioclient_mock.get(CAL, json=CALENDAR)
    result = await hass.config_entries.flow.async_configure(
        flows[0]["flow_id"], {CONF_API_KEY: "new"}
    )
    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == "reauth_successful"
    assert entry.data[CONF_API_KEY] == "new"
    await hass.async_block_till_done()
    assert await hass.config_entries.async_unload(entry.entry_id)
    await hass.async_block_till_done()


async def test_unreachable_retries(hass: HomeAssistant, aioclient_mock: AiohttpClientMocker) -> None:
    """A server that is down makes the entry retry."""
    aioclient_mock.get(CAL, exc=TimeoutError)
    entry = MockConfigEntry(
        domain=DOMAIN, unique_id=URL.lower(),
        data={CONF_URL: URL, CONF_API_KEY: KEY, CONF_VERIFY_SSL: True},
    )
    entry.add_to_hass(hass)
    await hass.config_entries.async_setup(entry.entry_id)
    assert entry.state is ConfigEntryState.SETUP_RETRY


def test_brand_icons_present() -> None:
    """The integration ships its own icon for newer Home Assistant."""
    from pathlib import Path

    from custom_components import holyarrs

    brand = Path(holyarrs.__file__).parent / "brand"
    for name in ("icon.png", "icon@2x.png", "dark_icon.png", "dark_icon@2x.png"):
        assert (brand / name).stat().st_size > 1000


async def test_pictures_and_media_card(
    hass: HomeAssistant, aioclient_mock: AiohttpClientMocker, hass_client_no_auth, frozen
) -> None:
    """Sensors carry pictures; HolyArrs pictures come through Home Assistant."""
    await hass.config.async_set_time_zone("UTC")
    entry = await _setup(hass, aioclient_mock)
    token = entry.runtime_data.image_token
    state = hass.states.get("sensor.holyarrs_upcoming_episodes")

    first = state.attributes["items"][0]
    assert first["poster"] == (
        f"/api/holyarrs/artwork/{entry.entry_id}/{token}/api/v1/artwork/sev%20poster.jpg?v=2"
    )
    assert first["fanart"] == "https://image.tmdb.org/t/p/w1280/sev.jpg"
    # Anything that is not http(s) or a HolyArrs picture is dropped.
    assert state.attributes["items"][1]["poster"] is None

    # The next episode's wide picture replaces the icon.
    assert state.attributes["entity_picture"] == "https://image.tmdb.org/t/p/w1280/sev.jpg"
    # Nothing with a picture ahead: the icon stays.
    assert "entity_picture" not in hass.states.get("sensor.holyarrs_upcoming_movies").attributes

    data = state.attributes["data"]
    assert data[0]["title_default"] == "$title"
    assert data[1] == {
        "airdate": "2026-12-14T02:00:00+00:00",
        "release": "$day, $date $time",
        "flag": False,
        "title": "Severance",
        "episode": "Hello Ms. Cobel",
        "number": "S03E02",
        "runtime": "55",
        "studio": "Apple TV+",
        "genres": "",
        "poster": first["poster"],
        "fanart": "https://image.tmdb.org/t/p/w1280/sev.jpg",
    }
    assert data[2]["flag"] is True  # in library
    assert data[2]["release"] == "$day, $date"
    assert data[2]["runtime"] == ""

    client = await hass_client_no_auth()
    aioclient_mock.get(
        f"{URL}/api/v1/artwork/sev%20poster.jpg?v=2",
        content=b"\x89PNG...",
        headers={"Content-Type": "image/png"},
    )
    resp = await client.get(first["poster"])
    assert resp.status == 200
    assert resp.content_type == "image/png"
    assert await resp.read() == b"\x89PNG..."
    _, url, _, headers = aioclient_mock.mock_calls[-1]
    assert headers["X-Api-Key"] == KEY

    # Wrong token, other API routes, path tricks: refused without asking HolyArrs.
    calls = aioclient_mock.call_count
    base = f"/api/holyarrs/artwork/{entry.entry_id}"
    for bad in (
        f"{base}/wrong/api/v1/artwork/sev.jpg",
        f"{base}/{token}/api/v1/calendar",
        f"{base}/{token}/api/v1/artwork/%2e%2e/calendar",
        f"/api/holyarrs/artwork/nope/{token}/api/v1/artwork/sev.jpg",
    ):
        assert (await client.get(bad)).status == 404, bad
    assert aioclient_mock.call_count == calls

    # Music: outside the 7-day window, but still the next album, so its
    # picture (only a poster here) comes through Home Assistant.
    albums = hass.states.get("sensor.holyarrs_upcoming_albums")
    assert albums.state == "0"
    assert albums.attributes["entity_picture"] == (
        f"{base}/{token}/api/v1/music-trending/art/poster/abc"
    )

    # HolyArrs answering with something that is not a picture is not passed on.
    aioclient_mock.get(f"{URL}/api/v1/artwork/x.jpg", json={"secret": 1})
    assert (await client.get(f"{base}/{token}/api/v1/artwork/x.jpg")).status == 502

    assert await hass.config_entries.async_unload(entry.entry_id)
    await hass.async_block_till_done()


async def test_next_images(
    hass: HomeAssistant, aioclient_mock: AiohttpClientMocker, hass_client_no_auth, frozen
) -> None:
    """Image entities show the next item's picture for picture cards."""
    await hass.config.async_set_time_zone("UTC")
    entry = await _setup(hass, aioclient_mock)
    client = await hass_client_no_auth()

    episode = hass.states.get("image.holyarrs_next_episode")
    assert episode.attributes["title"] == "Severance - S03E02 - Hello Ms. Cobel"
    aioclient_mock.get(
        "https://image.tmdb.org/t/p/w1280/sev.jpg",
        content=b"tmdb-jpeg",
        headers={"Content-Type": "image/jpeg"},
    )
    # Cards load the entity_picture address, which carries an access token.
    resp = await client.get(episode.attributes["entity_picture"])
    assert resp.status == 200
    assert await resp.read() == b"tmdb-jpeg"
    _, url, _, headers = aioclient_mock.mock_calls[-1]
    assert str(url) == "https://image.tmdb.org/t/p/w1280/sev.jpg"
    assert "X-Api-Key" not in (headers or {})  # the key never leaves for TMDB

    # The album's picture is a HolyArrs one: fetched with the key.
    aioclient_mock.get(
        f"{URL}/api/v1/music-trending/art/poster/abc",
        content=b"album-png",
        headers={"Content-Type": "image/png"},
    )
    album = hass.states.get("image.holyarrs_next_album")
    resp = await client.get(album.attributes["entity_picture"])
    assert resp.status == 200
    assert resp.content_type == "image/png"
    assert await resp.read() == b"album-png"
    _, _, _, headers = aioclient_mock.mock_calls[-1]
    assert headers["X-Api-Key"] == KEY

    # No movie has a picture: the entity has no image.
    movie = hass.states.get("image.holyarrs_next_movie")
    assert movie.state == "unknown"
    assert (await client.get(movie.attributes["entity_picture"])).status != 200

    assert await hass.config_entries.async_unload(entry.entry_id)
    await hass.async_block_till_done()
