# Changelog

## 0.3.0

- Filter recordings by motion, person, vehicle and pet detections. Select multiple categories to match any of them.
- Show a clip once with an icon for each matching event type, even if several events overlap.
- Keep unclassified clips available under **Alle** (All). If the camera returns no supported categories, the full list remains available without the filter bar.
- Filter the loaded list locally and request thumbnails only for visible results. Existing cards require no configuration changes.

## 0.2.0

- Show camera-provided thumbnails for visible recordings in the playback dialog.
- Limit the thumbnail cache to 96 entries and 8 MiB of JPEG data in RAM.
- Prioritize playback over image requests and retain the play button when a preview is unavailable.
- Keep existing card configuration and resource URLs unchanged.

## 0.1.1

- Bundled the dashboard card with the integration so HACS can update both together.
- Changed the dashboard resource URL to `/tapo_playback/tapo-playback.js`. If you installed 0.1.0 manually, follow the [upgrade instructions](README.md#upgrading-from-the-local-010-release).
- Added HACS metadata, a Home Assistant icon, and English and German setup translations.

## 0.1.0

- Introduced the first local version of Tapo Playback. Users can browse microSD recordings by date and play video without audio in the Home Assistant dashboard.
