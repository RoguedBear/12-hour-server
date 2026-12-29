"""Offline checks for the scheduling logic, without running the server loop."""

import logging
import unittest
from datetime import timedelta
from unittest.mock import patch

# The script sets up terminal output and log files at import time.
with patch("colorama.init"), patch(
    "logging.handlers.TimedRotatingFileHandler", return_value=logging.NullHandler()
), patch("logging.getLogger", return_value=logging.Logger("schedule-tests")):
    import smart_sleep


class ScheduleTests(unittest.TestCase):
    def setUp(self):
        logger = patch.object(smart_sleep, "logger")
        logger.start()
        self.addCleanup(logger.stop)

    def test_parse_clock_times_and_yaml_minutes(self):
        expected = {
            "start time": timedelta(hours=23, minutes=30),
            "end time": timedelta(hours=1, minutes=15),
        }
        for start, end in [("23:30", "01:15"), (1410, 75)]:
            with self.subTest(start=start):
                raw = {"start time": start, "end time": end}
                self.assertEqual(smart_sleep.parse_time(raw), expected)
                self.assertEqual(raw["start time"], start)

    def test_invalid_clock_time_identifies_the_field(self):
        with self.assertRaisesRegex(TypeError, "end time"):
            smart_sleep.parse_time({"start time": "09:00", "end time": "25:00"})

    def check_range(self, start, end, cases):
        phase = smart_sleep.parse_time({"start time": start, "end time": end})
        for now, expected in cases:
            with self.subTest(now=now), patch.object(
                smart_sleep, "get_current_time_delta", return_value=now
            ):
                self.assertIs(smart_sleep.current_time_within_time_range(phase), expected)

    def test_daytime_includes_start_and_excludes_end(self):
        self.check_range(
            "06:00",
            "08:00",
            [
                (timedelta(hours=6, seconds=-1), False),
                (timedelta(hours=6), True),
                (timedelta(hours=8, seconds=-1), True),
                (timedelta(hours=8), False),
            ],
        )

    def test_overnight_includes_both_sides_of_midnight(self):
        self.check_range(
            "23:00",
            "01:00",
            [
                (timedelta(hours=23, seconds=-1), False),
                (timedelta(hours=23), True),
                (timedelta(days=1, seconds=-1), True),
                (timedelta(), True),
                (timedelta(hours=1), False),
                (timedelta(hours=12), False),
            ],
        )

    def test_equal_start_and_end_is_empty(self):
        self.check_range(
            "07:00", "07:00", [(timedelta(hours=7), False), (timedelta(), False)]
        )

    def test_next_phase_in_the_two_gaps(self):
        morning = {"name": "morning", "start time": timedelta(hours=6),
                   "end time": timedelta(hours=8)}
        night = {"name": "night", "start time": timedelta(hours=22),
                 "end time": timedelta(hours=23)}
        for hour, expected in [(0, "morning"), (8, "night"), (23, "morning")]:
            with self.subTest(hour=hour), patch.object(
                smart_sleep, "get_current_time_delta", return_value=timedelta(hours=hour)
            ):
                name, _ = smart_sleep.get_nearest_phaseV2(morning, night)
                self.assertEqual(name, expected)
