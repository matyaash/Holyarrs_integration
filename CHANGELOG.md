# Changelog

Each version here matches `version` in `custom_components/holyarrs/manifest.json`.
Raising that number and pushing to `main` publishes a GitHub release with the
notes below, and HACS then offers the update.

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
