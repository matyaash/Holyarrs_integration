"""Constants for the HolyArrs integration."""

from __future__ import annotations

from datetime import timedelta
from typing import Final

DOMAIN: Final = "holyarrs"

CONF_UPCOMING_DAYS: Final = "upcoming_days"
DEFAULT_UPCOMING_DAYS: Final = 7

DEFAULT_NAME: Final = "HolyArrs"
DEFAULT_URL: Final = "http://holyarrs.local:6262"

UPDATE_INTERVAL: Final = timedelta(minutes=15)

# How far ahead the coordinator looks, so the calendar entity's
# "next event" state is known even when nothing airs this week.
LOOKAHEAD_DAYS: Final = 60

# HolyArrs refuses calendar windows longer than this (days).
MAX_WINDOW_DAYS: Final = 366

CATEGORY_SHOWS: Final = "shows"
CATEGORY_MOVIES: Final = "movies"
CATEGORY_MUSIC: Final = "music"
CATEGORIES: Final = (CATEGORY_SHOWS, CATEGORY_MOVIES, CATEGORY_MUSIC)

# Starting colour of each calendar in the Calendar panel.
CATEGORY_COLOR: Final = {
    CATEGORY_SHOWS: "#3B82F6",
    CATEGORY_MOVIES: "#F23A2E",
    CATEGORY_MUSIC: "#A855F7",
}

# HolyArrs calendar "kind" -> category.
KIND_CATEGORY: Final = {
    "episode": CATEGORY_SHOWS,
    "cinema": CATEGORY_MOVIES,
    "digital": CATEGORY_MOVIES,
    "physical": CATEGORY_MOVIES,
    "album": CATEGORY_MUSIC,
}

MOVIE_KIND_LABEL: Final = {
    "cinema": "In cinemas",
    "digital": "Digital release",
    "physical": "Physical release",
}

# Slot states from HolyArrs, made readable.
STATE_LABEL: Final = {
    "not_out_yet": "Not out yet",
    "wanted": "Wanted",
    "searching": "Searching",
    "held": "Held",
    "chosen": "Chosen",
    "downloading": "Downloading",
    "stalled": "Stalled",
    "failed": "Failed",
    "importing": "Importing",
    "needs_a_decision": "Needs a decision",
    "rejected": "Rejected",
    "in_library": "In library",
    "better_wanted": "Upgrade wanted",
    "removed": "Removed",
}
