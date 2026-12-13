"""Turn HolyArrs calendar dates into calendar items."""

from __future__ import annotations

from collections.abc import Iterable, Mapping
from dataclasses import dataclass
from datetime import UTC, date, datetime, time, timedelta
from typing import Any

from homeassistant.components.calendar import CalendarEvent
from homeassistant.util import dt as dt_util

from .const import KIND_CATEGORY, MOVIE_KIND_LABEL, STATE_LABEL

DEFAULT_EPISODE_MINUTES = 30


@dataclass(frozen=True, slots=True)
class HolyArrsItem:
    """One date on the HolyArrs calendar."""

    uid: str
    kind: str
    category: str
    summary: str
    description: str
    start: date | datetime
    end: date | datetime

    @property
    def all_day(self) -> bool:
        """Return True for a whole-day item."""
        return not isinstance(self.start, datetime)

    @property
    def start_local(self) -> datetime:
        """Return the start as an aware local datetime."""
        return _to_local(self.start)

    @property
    def end_local(self) -> datetime:
        """Return the end as an aware local datetime."""
        return _to_local(self.end)

    def as_event(self) -> CalendarEvent:
        """Return a Home Assistant calendar event."""
        return CalendarEvent(
            start=self.start,
            end=self.end,
            summary=self.summary,
            description=self.description or None,
            uid=self.uid,
        )

    def as_attribute(self) -> dict[str, Any]:
        """Return a compact dict for sensor attributes."""
        return {
            "title": self.summary,
            "kind": self.kind,
            "start": self.start.isoformat(),
            "all_day": self.all_day,
        }


def _to_local(value: date | datetime) -> datetime:
    if isinstance(value, datetime):
        return dt_util.as_local(value)
    return datetime.combine(value, time.min, tzinfo=dt_util.get_default_time_zone())


def _parse_utc(value: Any) -> datetime | None:
    if not isinstance(value, str):
        return None
    parsed = dt_util.parse_datetime(value)
    if parsed is None:
        return None
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=UTC)
    return parsed.astimezone(UTC)


def _parse_day(value: Any) -> date | None:
    if not isinstance(value, str) or not value:
        return None
    try:
        return date.fromisoformat(value[:10])
    except ValueError:
        return None


def _int(value: Any) -> int | None:
    return value if isinstance(value, int) and not isinstance(value, bool) else None


def _names(value: Any) -> str:
    if isinstance(value, list):
        return ", ".join(str(v) for v in value if v)
    return ""


def _status_lines(raw: Mapping[str, Any]) -> list[str]:
    lines: list[str] = []
    if not raw.get("title_id"):
        lines.append("Status: Followed, not in library yet")
        return lines
    state = raw.get("state")
    if state:
        lines.append(f"Status: {STATE_LABEL.get(state, str(state).replace('_', ' ').capitalize())}")
    if raw.get("keep_up_to_date") is False:
        lines.append("Not kept up to date")
    return lines


def parse_item(raw: Mapping[str, Any]) -> HolyArrsItem | None:
    """Parse one calendar date; return None when it cannot be shown."""
    kind = raw.get("kind")
    category = KIND_CATEGORY.get(kind) if isinstance(kind, str) else None
    when = _parse_utc(raw.get("date"))
    if category is None or when is None:
        return None
    name = str(raw.get("name") or "Unknown")
    ident = raw.get("item_id") or raw.get("part_id") or ""
    owner = raw.get("title_id") or raw.get("tmdb") or name

    start: date | datetime
    end: date | datetime
    lines: list[str] = []

    if kind == "episode":
        season, episode = _int(raw.get("season")), _int(raw.get("episode"))
        summary = name
        if season is not None and episode is not None:
            summary += f" - S{season:02d}E{episode:02d}"
        if raw.get("episode_name"):
            summary += f" - {raw['episode_name']}"
        if raw.get("timed"):
            runtime = _int(raw.get("runtime")) or DEFAULT_EPISODE_MINUTES
            start = when
            end = when + timedelta(minutes=runtime)
        else:
            start = _parse_day(raw.get("air_day")) or when.date()
            end = start + timedelta(days=1)
        if raw.get("network"):
            lines.append(f"Network: {raw['network']}")
        if raw.get("runtime"):
            lines.append(f"Runtime: {raw['runtime']} min")
        if not ident:
            ident = f"s{season}e{episode}"
    elif kind == "album":
        album = raw.get("album") or "Unknown album"
        summary = f"{name} - {album}"
        start = when.date()
        end = start + timedelta(days=1)
        if raw.get("album_type"):
            lines.append(f"Type: {str(raw['album_type']).capitalize()}")
        tracks = _int(raw.get("tracks"))
        if tracks:
            lines.append(f"Tracks in library: {_int(raw.get('have')) or 0}/{tracks}")
        if genres := _names(raw.get("genres")):
            lines.append(f"Genres: {genres}")
    else:
        summary = f"{name} - {MOVIE_KIND_LABEL.get(kind, kind)}"
        start = when.date()
        end = start + timedelta(days=1)
        if year := _int(raw.get("year")):
            lines.append(f"Year: {year}")
        if cinema := _parse_utc(raw.get("cinema_date")):
            lines.append(f"In cinemas: {cinema.date().isoformat()}")
        if home := _parse_utc(raw.get("home_date")):
            lines.append(f"At home: {home.date().isoformat()}")
        if raw.get("runtime"):
            lines.append(f"Runtime: {raw['runtime']} min")
        for label, key in (("Genres", "genres"), ("Directors", "directors"), ("Cast", "cast")):
            if value := _names(raw.get(key)):
                lines.append(f"{label}: {value}")
        if raw.get("studio"):
            lines.append(f"Studio: {raw['studio']}")
        if raw.get("collection"):
            lines.append(f"Collection: {raw['collection']}")

    lines.extend(_status_lines(raw))
    day = start.date() if isinstance(start, datetime) else start
    return HolyArrsItem(
        uid=f"holyarrs-{kind}-{owner}-{ident}-{day.isoformat()}",
        kind=kind,
        category=category,
        summary=summary,
        description="\n".join(lines),
        start=start,
        end=end,
    )


def parse_items(raws: Iterable[Mapping[str, Any]]) -> list[HolyArrsItem]:
    """Parse, de-duplicate and sort calendar dates."""
    seen: dict[str, HolyArrsItem] = {}
    for raw in raws:
        if (item := parse_item(raw)) is not None:
            seen.setdefault(item.uid, item)
    return sorted(seen.values(), key=lambda i: (i.start_local, i.summary))
