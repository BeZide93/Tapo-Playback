# Tapo Playback roadmap

This roadmap tracks the planned order of features. Camera firmware and the recording format determine which features are available.

## 0.2.0 — Recording thumbnails

- [x] Request JPEG previews from the camera for visible recordings.
- [x] Reuse previews in a bounded memory cache without writing image files.
- [x] Keep clips playable when the camera has no preview.

## 0.3.0 — Event filters

- [x] Read motion, person, vehicle and pet detections where supported.
- [x] Add selectable icons with accessible labels.
- [x] Allow multiple filters at once.

## 0.4.0 — Interactive timeline

- [ ] Add a horizontally scrollable 24-hour timeline.
- [ ] Show color-coded events and support zooming.
- [ ] Jump to the recording at a selected time.

## 0.5.0 — Audio playback

- [ ] Add a mute toggle and support camera audio formats.
- [ ] Keep audio and video synchronized.

## 0.6.0 — Seeking beyond the buffer

- [ ] Seek to arbitrary positions within a recording.
- [ ] Restart the camera stream at the requested position when needed.
