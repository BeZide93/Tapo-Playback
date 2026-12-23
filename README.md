# Tapo Playback

Browse and play recordings from a Tapo camera’s microSD card in your Home Assistant dashboard. Tap **Aufzeichnungen** (Recordings), choose a date, and select a clip. The list shows each clip’s start time, end time, and duration, with the newest recordings first.

Tapo Playback reuses the camera connection from [Tapo Camera Control](https://github.com/JurajNyiri/HomeAssistant-Tapo-Control). It pipes video through FFmpeg to your browser without saving video files on the Home Assistant server. If you have enabled media synchronization in Tapo Camera Control, that feature continues to download recordings independently.

> **Review camera permissions before installation.** Anyone with read access to a camera in Home Assistant can also view its recordings, including older clips while the live feed is paused.

## Requirements

- Home Assistant 2026.9 or later with `ffmpeg` available on the system path.
- A camera configured in Tapo Camera Control with accessible microSD recordings.
- A browser or WebView that supports MediaSource and H.264.

This integration uses internal interfaces from Tapo Camera Control 7.3.13 and pytapo 3.4.43. Compatibility may vary with other versions.

## Installation

### HACS custom repository

1. Open **HACS → Custom repositories**.
2. Add `https://github.com/BeZide93/Tapo-Playback` and select **Integration** as the repository type.
3. Download **Tapo Playback** and restart Home Assistant.
4. Continue with [Dashboard setup](#dashboard-setup).

### Manual installation

Copy the entire `custom_components/tapo_playback` directory, including `frontend` and `translations`, to `/config/custom_components/tapo_playback`. Restart Home Assistant and follow the dashboard setup instructions below.

### Dashboard setup

1. Go to **Settings → Devices & services → Add integration** and select **Tapo Playback**. You only need to do this once. The integration uses your existing camera credentials.
2. Open **Settings → Dashboards → Resources**. If the Resources menu is missing, enable **Advanced mode** in your user profile.
3. Add `/tapo_playback/tapo-playback.js` as a **JavaScript module**.
4. Reload the dashboard and add a **Manual** card. Replace `camera.example` with your Tapo Camera Control entity ID.

```yaml
type: custom:tapo-playback
entity: camera.example
name: Camera
```

You can place the card directly below the live feed. The setup dialog is available in English and German. The playback card currently uses German labels.

### Upgrading from the local 0.1.0 release

Back up the existing integration folder and the JavaScript file in `/config/www`. Install the new version and restart Home Assistant. Keep your existing integration entry and dashboard cards.

Edit the existing dashboard resource in place. Replace `/local/tapo-playback.js?v=0.1.0` with `/tapo_playback/tapo-playback.js`, then hard-refresh the dashboard. Register the module only once.

See the [changelog](CHANGELOG.md) for version history and the [roadmap](ROADMAP.md) for planned features.

## Event filters

Open **Aufzeichnungen** (Recordings) and pick a day. If the camera reports recognized detections, the filter bar shows the following controls.

| Button | What it shows |
| --- | --- |
| Alle | All recordings, including clips without event metadata |
| Bewegung | Motion |
| Person | People |
| Fahrzeug | Vehicles |
| Tier | Pets |

Select one or more categories. For example, selecting **Person** and **Tier** shows clips containing either event, including clips with both. Each recording appears once. Its icons identify all recognized categories for the clip. Tap a selected category again to remove it or tap **Alle** to reset the filters. Changing the date or refreshing the list also resets them.

Categories with no matches are disabled. The integration uses the camera’s detection metadata and matches events to overlapping recording intervals. It does not analyze video frames. If the camera or firmware does not return recognizable event types, the list still works and the filter bar stays hidden. A missing thumbnail does not prevent a recording from matching a filter.

Filters operate on the loaded list of up to 3,000 recent clips for the selected date. The card requests previews for visible results only. After updating from 0.2.0, restart Home Assistant and reload the dashboard. Keep the existing resource URL and card configuration.

## Recording thumbnails

Version 0.2.0 adds previews to the existing recording list. Existing cards need no YAML changes. After updating, restart Home Assistant and reload the dashboard.

The card requests previews one at a time for visible rows. For each clip, it looks up the first detection in the recording interval and requests the corresponding JPEG from the camera. Some firmware only supports a lookup by clip start time. Continuous recordings without detections and unsupported clips show a play icon. You can still select them.

Starting playback interrupts preview loading. Closing the dialog releases the browser’s preview URLs. The integration keeps up to 96 entries and 8 MiB of JPEG data in memory across cameras. It reuses images for up to five minutes and skips known missing images for 30 seconds. Expired entries are removed on the next lookup. This cache is independent of thumbnail settings in Tapo Camera Control.

## Playback and troubleshooting

- **Find a recording.** Use the arrows or date picker to select a day. If the list is empty, try another date and check the same day in the Tapo app.
- **Refresh an expired list.** Playback access expires after 30 minutes. Tap the refresh button to request a new list.
- **Camera busy.** Only one playback session can run per camera. Close any other playback sessions and try again.
- **Playback controls.** Video plays without audio. You can seek within the buffered portion of a clip. Closing the dialog or hiding the browser tab stops playback.
- **Video compatibility.** By default, the integration passes H.264 video through without re-encoding it. If your browser cannot play a stream, add `transcode: true` to the card configuration to force H.264 encoding with libx264. This increases CPU usage on the server.

Playback uses the authenticated Home Assistant connection and requires no additional network port. Keep tokens, private camera addresses, and recordings out of public [issue reports](https://github.com/BeZide93/Tapo-Playback/issues).

## Development

The local tests require Python 3.12 or later, FFmpeg with libx264, FFprobe, Playwright for Python, and Chromium. Run both commands from the repository root. Adjust the Chromium path for your system.

```sh
python -m unittest test_events test_thumbnails
SYNTHETIC_MEDIA=1 python smoke.py
CHROMIUM=/usr/bin/chromium python browser_test.py
```

The event tests cover detection types, overlapping intervals and pagination. The thumbnail tests cover event selection, cache limits, expiry, camera isolation and cancellation. The smoke test checks video passthrough, transcoding, and early cancellation. It writes a synthetic clip to `/tmp/test-fragment.mp4` for the browser test. The browser test uses a simulated Home Assistant connection to check multi-select filters, scrolling, missing previews, playback and cleanup. These tests run without a camera.

Tapo Playback is an independent Home Assistant community project. It is not affiliated with TP-Link.
