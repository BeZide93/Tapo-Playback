"""Match Tapo detection metadata to recording intervals in camera time."""
import asyncio
from bisect import bisect_left

CATEGORIES = ("motion", "person", "vehicle", "pet")
# searchDetectionList alarm types. Recording type 2 only means event-triggered.
ALARMS = {"2": "motion", "6": "person", "8": "vehicle", "9": "pet"}
PAGE_SIZE = 1000


def categories(event):
    result = set()
    for field in ("alarm_type", "cls_type", "detection_type", "event_type"):
        raw = event.get(field)
        for value in raw if isinstance(raw, list) else [raw]:
            label = str(value).strip().lower()
            if field == "alarm_type":
                label = ALARMS.get(label, label)
            if label in CATEGORIES:
                result.add(label)
    return result


def detection_records(page):
    for event in page:
        if not isinstance(event, dict):
            continue
        try:
            start = int(event["start_time"])
            end = int(event.get("end_time") or 0)
        except (KeyError, ValueError, TypeError, OverflowError):
            continue
        # Treat point detections and unfinished events as one second.
        for kind in categories(event):
            yield start, max(start + 1, end), kind


def match_clips(rows, records):
    """Match half-open intervals even when events span multiple clips."""
    by_kind = {kind: ([], []) for kind in CATEGORIES}
    for start, end, kind in sorted(records):
        starts, max_ends = by_kind[kind]
        starts.append(start)
        max_ends.append(max(end, max_ends[-1]) if max_ends else end)
    matches = {}
    for start, end in rows:
        kinds = []
        for kind, (starts, max_ends) in by_kind.items():
            pos = bisect_left(starts, end)
            if pos and max_ends[pos - 1] > start:
                kinds.append(kind)
        matches[start, end] = kinds
    return matches


async def clip_categories(hass, controller, rows):
    """Fetch metadata once per list, never on a client-side filter change."""
    if not rows:
        return {}
    first = min(start for start, end in rows)
    last = max(end for start, end in rows)
    records = set()
    previous = None
    # Some cameras ignore pagination. Bound the total work and the wait.
    async with asyncio.timeout(8):
        for index in range(0, 10000, PAGE_SIZE):
            response = await hass.async_add_executor_job(
                controller.executeFunction, "searchDetectionList",
                {"playback": {"search_detection_list": {
                    "start_index": index, "end_index": index + PAGE_SIZE - 1,
                    "channel": 0, "start_time": first, "end_time": last,
                }}},
            )
            page = response["playback"]["search_detection_list"]
            if not isinstance(page, list) or not page or page == previous:
                break
            records.update(detection_records(page))
            if len(page) < PAGE_SIZE:
                break
            previous = page
    return match_clips(rows, records)
