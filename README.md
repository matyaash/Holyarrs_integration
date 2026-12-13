# HolyArrs for Home Assistant

A custom integration that **reads** your HolyArrs calendar into Home Assistant,
the same way the Sonarr and Radarr integrations do. Home Assistant pulls from
HolyArrs. Nothing is installed in HolyArrs, and HolyArrs never pushes anything.

Setup asks for only two things: the **address** of HolyArrs and an **API key**.

## What you get

| Entity | What it shows |
|---|---|
| `calendar.holyarrs_shows` | Episodes of the shows you have and follow. Episodes with a known air time are timed events; the rest are all-day events. |
| `calendar.holyarrs_movies` | Movie dates: in cinemas, digital release and physical release. |
| `calendar.holyarrs_music` | Album release dates. |
| `sensor.holyarrs_upcoming_episodes` | Number of episodes in the next 7 days, with the list in the `items` attribute. |
| `sensor.holyarrs_upcoming_movies` | Number of movie dates in the next 7 days. |
| `sensor.holyarrs_upcoming_albums` | Number of album releases in the next 7 days. |
| `image.holyarrs_next_episode` | Wide picture (fanart) of the next episode, for picture cards. |
| `image.holyarrs_next_movie` | Wide picture of the next movie date. |
| `image.holyarrs_next_album` | Picture of the next album release. |

The calendars appear in the Home Assistant **Calendar** panel, and you can use
them in calendar cards, calendar triggers and the `calendar.get_events` action.
Each calendar starts with its own colour (Shows blue, Movies red, Music purple).
Each event's description shows extra detail: network, runtime and download
status (Wanted, Downloading, In library and so on).

The number of days the sensors count is set under **Configure** (1 to 60 days, 7 by default).

## Install

### Option A: HACS (custom repository)
1. In HACS, open **⋮ > Custom repositories**.
2. Add `https://github.com/matyaash/Holyarrs_integration` with the category **Integration**.
3. Install **HolyArrs**, then restart Home Assistant.

[![Open in HACS](https://my.home-assistant.io/badges/hacs_repository.svg)](https://my.home-assistant.io/redirect/hacs_repository/?owner=matyaash&repository=Holyarrs_integration&category=integration)

### Option B: by hand
1. Copy `custom_components/holyarrs` into your Home Assistant `config/custom_components/` folder,
   so you end up with `config/custom_components/holyarrs/manifest.json`.
2. Restart Home Assistant.

## Set up

1. In HolyArrs, open **Settings > API > API keys** and make a key. The **read** scope is enough.
   Copy it right away, because it is shown only once. The key starts with `hak_`.
   (Don't use the Sonarr or Radarr side keys from the "Requests from Seerr" card. They don't work here.)
2. In Home Assistant, open **Settings > Devices & services > Add integration** and search for **HolyArrs**.
3. Enter:
   - **Address**: for example `http://192.168.1.10:6262`. If HolyArrs runs under a URL base
     behind a reverse proxy, include it, for example `https://example.com/holyarrs`.
   - **API key**: the key from step 1.
4. Submit. The calendars and sensors appear right away.

If HolyArrs later refuses the key (for example after you delete it, or after a
password change removes it), Home Assistant asks for a new one. To change the
address, use **⋮ > Reconfigure** on the integration.

## What the upcoming sensors are for

Each upcoming sensor's state is a number (for example `3` episodes in the next
7 days), so you can use it in conditions, badges and automations. Its attributes
carry the list itself:

- `items`: one entry per date, with `title`, `kind`, `start`, `all_day`,
  `poster` and `fanart` (picture addresses).
- `data`: the same list in the format of the
  [Upcoming Media Card](https://github.com/custom-cards/upcoming-media-card),
  with posters.

Pictures that HolyArrs keeps itself are passed through Home Assistant, because
HolyArrs only gives them out with the API key. Their addresses work from any
dashboard and change each time Home Assistant restarts.

### Entity picture

Each upcoming sensor's picture is the wide picture of the next episode, movie or
album (the poster when there is no wide one), looking up to 60 days ahead. It shows
wherever Home Assistant would show the sensor's icon. On a tile card, turn on
**Show entity picture**:

```yaml
type: tile
entity: sensor.holyarrs_upcoming_episodes
show_entity_picture: true
```

### Picture cards

The `image.holyarrs_next_…` entities show the next item's wide picture (the
episode still or poster when there is none). Their `title` attribute says what it is.

```yaml
type: picture-entity
entity: image.holyarrs_next_episode
show_state: false
```

```yaml
type: picture-glance
title: Next episode
image_entity: image.holyarrs_next_episode
entities:
  - sensor.holyarrs_upcoming_episodes
```

```yaml
type: picture
image_entity: image.holyarrs_next_movie
```

### Upcoming Media Card

Install **Upcoming Media Card** from HACS (Frontend), then add a card:

```yaml
type: custom:upcoming-media-card
entity: sensor.holyarrs_upcoming_episodes
title: Upcoming episodes
image_style: fanart   # or poster
max: 10
```

Use `sensor.holyarrs_upcoming_movies` or `sensor.holyarrs_upcoming_albums` the same way.
Items already in your library get the card's corner flag.

## Examples

Notify on the day an episode airs:

```yaml
automation:
  - alias: "New episode today"
    triggers:
      - trigger: calendar
        event: start
        entity_id: calendar.holyarrs_shows
    actions:
      - action: notify.notify
        data:
          message: "Airing now: {{ trigger.calendar_event.summary }}"
```

A Markdown card listing what's coming, with posters and without any extra card:

```yaml
type: markdown
content: >
  {% for i in state_attr('sensor.holyarrs_upcoming_episodes', 'items') or [] %}
  {% if i.poster %}<img src="{{ i.poster }}" width="60">{% endif %}
  **{{ as_datetime(i.start).strftime('%a %d %b') }}**: {{ i.title }}

  {% endfor %}
```

## How it works

Every 15 minutes the integration calls `GET /api/v1/calendar` on HolyArrs with
the `X-Api-Key` header, reading 60 days ahead for the sensors and the
"next event" state. When you open the Calendar panel, each calendar asks
HolyArrs for the exact range you are looking at.

## Troubleshooting

| Message | Fix |
|---|---|
| Could not reach HolyArrs | Check the address, the port (6262 by default), and the URL base. Home Assistant must be able to reach that address. |
| HolyArrs refused the API key | Make a new key in **Settings > API > API keys**. |
| The key cannot read the calendar | Give the key the **read** scope (or **all**). |
| SSL errors with a self-signed certificate | Untick **Verify SSL certificate**. |
