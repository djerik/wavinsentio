import json
import struct
import unittest
from datetime import datetime, timedelta, timezone
from unittest.mock import patch

from wavinsentio.wavinsentio import WavinSentio, WavinSentioException


def frame(flags, obj):
    data = json.dumps(obj).encode()
    return struct.pack(">BI", flags, len(data)) + data


class HistoryTests(unittest.TestCase):
    def setUp(self):
        mock = patch("wavinsentio.wavinsentio.requests.post")
        self.post = mock.start()
        self.addCleanup(mock.stop)
        self.response = self.post.return_value
        self.response.status_code = 200
        self.response.json.return_value = {"idToken": "fake", "refreshToken": "fake"}
        self.client = WavinSentio("test@example.org", "dummy")
        self.post.reset_mock()
        self.start = datetime(2026, 12, 1, tzinfo=timezone(timedelta(hours=1)))
        self.end = self.start + timedelta(days=1)

    def history(self):
        return self.client.get_room_history("devices/test", 7, self.start, self.end)

    def test_readings(self):
        rows = [{"airTemperature": 0}, {"humidity": 42}]
        self.response.content = b"".join(frame(0, r) for r in rows) + frame(2, {})
        self.assertEqual(self.history(), rows)
        args, kwargs = self.post.call_args
        self.assertTrue(args[0].endswith("/GetSentioRoomTimeSeries"))
        data = kwargs["data"]
        self.assertEqual(struct.unpack(">BI", data[:5]), (0, len(data)-5))
        self.assertEqual(json.loads(data[5:]), {
            "deviceName": "devices/test", "roomId": "7", "bucketIntervalMinutes": "15",
            "startTime": "2026-11-30T23:00:00Z", "endTime": "2026-12-01T23:00:00Z"})

    def test_empty(self):
        self.response.content = frame(2, {})
        self.assertEqual(self.history(), [])

    def test_invalid_streams(self):
        for data in (b"", frame(0, {}), frame(2, {})[:-1], frame(1, {}),
                     frame(2, {"error": {"code": "denied"}}), frame(2, {}) + b"x",
                     struct.pack(">BI", 0, 1) + b"!"):
            with self.subTest(data=data), self.assertRaises(WavinSentioException):
                self.response.content = data
                self.history()

    def test_invalid_arguments(self):
        for start, interval in ((self.end, 5), (self.start, 6),
                                (self.start.replace(tzinfo=None), 15)):
            with self.assertRaises(ValueError):
                self.client.get_room_history("devices/test", 7, start, self.end, interval)
        self.post.assert_not_called()

    def test_list_devices(self):
        self.response.json.return_value = {"devices": []}
        self.assertEqual(self.client.get_devices(), [])
        self.assertEqual(self.post.call_args[1]["json"], {})
