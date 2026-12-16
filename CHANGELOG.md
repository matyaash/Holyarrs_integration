# Changelog

Each version here matches `version` in `custom_components/holyarrs/manifest.json`.
Raising that number and pushing to `main` publishes a GitHub release with the
notes below, and HACS then offers the update.

## 1.4.1

- Fixed: pictures showed only their top part. A picture arrives in several pieces,
  and only the first piece was kept; now the whole picture is read. This affected
  the Next episode, Next movie and Next album images and the HolyArrs pictures in
  the upcoming sensors.

## 1.4.0

- New image entities: **Next episode**, **Next movie** and **Next album**
  (`image.holyarrs_next_episode` and so on). Each shows the wide picture of the
  next item, falling back to the episode still or the poster, and says which item
  it is in its `title` and `start` attributes. Picture entity, picture glance and
  picture cards can show them.
- Pictures from other sites (such as TMDB) are fetched without the HolyArrs API key.

## 1.3.0

- Each upcoming sensor's entity picture is now the wide picture (fanart) of the
  next episode, movie or album, falling back to the episode still or the poster.
  Turn on **Show entity picture** on a tile card to show it. With nothing ahead,
  the normal icon is shown.

## 1.2.0

- The upcoming sensors now carry pictures: each entry in `items` has a `poster`
  and a `fanart` (wide picture) address that a dashboard can show.
- HolyArrs' own artwork needs the API key, so Home Assistant fetches it and passes
  it on. Only HolyArrs picture addresses can be fetched this way, and the address
  carries a random code that changes at each Home Assistant start.
- The upcoming sensors work with the Upcoming Media Card (HACS): they now have the
  `data` attribute that card reads, with title, episode, number, runtime, network,
  release date and pictures. Items already in your library get the card's flag.

## 1.1.0

- Fixed: the Shows, Movies and Music calendars were not created on newer
  Home Assistant versions ("'EntityDescription' object has no attribute 'initial_color'").
- Each calendar starts with its own colour in the Calendar panel: Shows blue,
  Movies red, Music purple. You can change them in the calendar's settings.
- The integration now shows the HolyArrs icon, on Home Assistant versions that
  read icons from the integration's own folder.

## 1.0.0

- First version: three calendars (shows, movies, music) and three upcoming sensors,
  set up with only the HolyArrs address and an API key.
