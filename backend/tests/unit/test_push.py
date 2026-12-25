import unittest
from unittest.mock import patch

from pydantic import ValidationError

from backend.app.services.push import Subscription, public_key


class Push(unittest.TestCase):
    def test_allowlisted_service(self):
        keys = dict(p256dh="x" * 87, auth="x" * 22)
        Subscription(endpoint="https://fcm.googleapis.com/test", keys=keys)
        for invalid in [
            "http://fcm.googleapis.com/test",
            "https://example.org/test",
            "https://fcm.googleapis.com@example.org/test",
            "https://127.0.0.1/test",
        ]:
            with self.assertRaises(ValidationError):
                Subscription(endpoint=invalid, keys=keys)

    def test_incomplete_configuration(self):
        with patch.dict("os.environ", {"VAPID_PUBLIC_KEY": "key"}, clear=True):
            self.assertIsNone(public_key())
