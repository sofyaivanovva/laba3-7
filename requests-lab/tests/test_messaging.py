import json
import unittest
from uuid import UUID
from messaging import make_event, parse_event


class MessageTests(unittest.TestCase):
    def setUp(self):
        self.row = {"id": 7, "title": "Заменить кран", "work_type": "plumbing", "district": "central"}

    def test_round_trip_and_unique_id(self):
        event = make_event(self.row)
        self.assertEqual(str(UUID(event["event_id"])), event["event_id"])
        self.assertEqual(event["request_id"], 7)
        self.assertEqual(parse_event(json.dumps(event).encode()), event)
        self.assertNotEqual(event["event_id"], make_event(self.row)["event_id"])

    def test_invalid_payloads_rejected(self):
        event = make_event(self.row)
        invalid = [b"not json", b"[]", b"{}", b"null", bytes(16385)]
        for key, value in (("event_id", "bad"), ("request_id", True), ("request_id", 0),
                           ("title", " "), ("title", "a" * 121), ("work_type", "unknown"),
                           ("district", []), ("type", "other"), ("version", True), ("version", 2)):
            invalid.append(json.dumps(dict(event, **{key: value})).encode())
        invalid.append(json.dumps(dict(event, role="manager")).encode())
        for body in invalid:
            with self.subTest(body=body[:60]):
                with self.assertRaises(ValueError):
                    parse_event(body)


if __name__ == "__main__":
    unittest.main()
