"""Camera-free tests for Tapo detection metadata."""
import importlib.util
from pathlib import Path
import unittest
from unittest.mock import AsyncMock, Mock, patch

spec = importlib.util.spec_from_file_location(
    "events", Path(__file__).parent / "custom_components/tapo_playback/events.py"
)
events = importlib.util.module_from_spec(spec)
spec.loader.exec_module(events)


def page(*rows):
    return {"playback": {"search_detection_list": list(rows)}}


class DetectionTests(unittest.IsolatedAsyncioTestCase):
    def test_numeric_and_named_types(self):
        for number, name in [(2, "motion"), (6, "person"), (8, "vehicle"), (9, "pet")]:
            for record in ({"alarm_type": number}, {"alarm_type": str(number)},
                           {"cls_type": name.upper()}, {"detection_type": name}):
                self.assertEqual(events.categories(record), {name})
        self.assertEqual(events.categories({"alarm_type": 2, "cls_type": "person"}),
                         {"motion", "person"})
        self.assertFalse(events.categories({"video_type": 2, "alarm_type": 7, "event_type": 2}))

    def test_overlapping_and_adjacent(self):
        rows = [(0, 10), (10, 20), (20, 30), (30, 40)]
        data = [
            {"start_time": 9, "end_time": 10, "alarm_type": "8"},
            {"start_time": "10", "end_time": "25", "alarm_type": 6},
            {"start_time": 12, "end_time": 15, "alarm_type": 6},
            {"start_time": 20, "alarm_type": 9},
            {"start_time": 30, "end_time": 0, "alarm_type": 3},
            None, {"start_time": "bad"}, {},
        ]
        self.assertEqual(events.match_clips(rows, events.detection_records(data)), {
            (0, 10): ["vehicle"], (10, 20): ["person"],
            (20, 30): ["person", "pet"], (30, 40): [],
        })

    async def test_pagination_and_duplicate_page(self):
        hass = AsyncMock()
        first = page({"alarm_type": 2, "start_time": 5})
        second = page({"alarm_type": 6, "start_time": 20})
        hass.async_add_executor_job.side_effect = [first, second, second]
        with patch.object(events, "PAGE_SIZE", 1):
            result = await events.clip_categories(hass, Mock(), [(18, 30), (4, 8)])
        self.assertEqual(result, {(4, 8): ["motion"], (18, 30): ["person"]})
        calls = hass.async_add_executor_job.await_args_list
        self.assertEqual(len(calls), 3)
        query = calls[1].args[2]["playback"]["search_detection_list"]
        self.assertEqual((query["start_index"], query["start_time"], query["end_time"]), (1, 4, 30))

    async def test_empty(self):
        hass = AsyncMock()
        self.assertEqual(await events.clip_categories(hass, Mock(), []), {})
        hass.async_add_executor_job.assert_not_called()
        hass.async_add_executor_job.return_value = page()
        self.assertEqual(await events.clip_categories(hass, Mock(), [(10, 20)]), {(10, 20): []})


if __name__ == "__main__":
    unittest.main()
