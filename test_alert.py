"""Exercise wake-up notifications without network, file logs or system sleep."""

import datetime
import logging
import unittest
from unittest.mock import patch

import requests

with patch(
    "logging.handlers.TimedRotatingFileHandler", return_value=logging.NullHandler()
):
    import smart_sleep


class TestWakeAlert(unittest.TestCase):
    def setUp(self):
        night = {
            "start time": datetime.timedelta(hours=23),
            "end time": datetime.timedelta(hours=1),
        }
        for name, value in (
            ("NIGHT_PHASE", night),
            ("BOT_TOKEN", "test"),
            ("CHAT_ID", "test"),
        ):
            replacement = patch.object(smart_sleep, name, value)
            replacement.start()
            self.addCleanup(replacement.stop)

        for name in ("sleep", "get_current_time_delta", "suspend_thread_until"):
            replacement = patch.object(smart_sleep, name)
            setattr(self, name, replacement.start())
            self.addCleanup(replacement.stop)
        self.day = datetime.timedelta(hours=12)
        self.night = night["start time"]

    @patch("smart_sleep.requests.get")
    def test_retry_in_daytime(self, get):
        self.get_current_time_delta.return_value = self.day
        get.side_effect = [requests.ConnectionError(), requests.Response()]
        smart_sleep.notify_and_wait_until_night("awake")
        self.assertEqual(get.call_count, 2)
        self.assertGreater(get.call_args.kwargs["timeout"], 0)
        self.sleep.assert_called_once_with(5)
        self.suspend_thread_until.assert_called_once_with(self.night)

    @patch("smart_sleep.requests.get")
    def test_night_starts_during_retry_delay(self, get):
        self.get_current_time_delta.side_effect = [self.day, self.day, self.night]
        get.side_effect = requests.Timeout()
        smart_sleep.notify_and_wait_until_night("awake")
        get.assert_called_once()
        self.sleep.assert_called_once_with(5)
        self.suspend_thread_until.assert_not_called()

    @patch("smart_sleep.requests.get")
    def test_night_starts_during_request(self, get):
        self.get_current_time_delta.side_effect = [self.day, self.night]
        smart_sleep.notify_and_wait_until_night("awake")
        get.assert_called_once()
        self.suspend_thread_until.assert_not_called()

    @patch("smart_sleep.requests.get")
    def test_already_in_night_phase(self, get):
        self.get_current_time_delta.return_value = datetime.timedelta(minutes=30)
        smart_sleep.notify_and_wait_until_night("awake")
        get.assert_not_called()
        self.suspend_thread_until.assert_not_called()
