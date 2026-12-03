import unittest

from app import create_app, validate_request


class RequestValidationTests(unittest.TestCase):
    def test_valid_request_is_trimmed(self):
        self.assertEqual(
            validate_request({"title": "  Починить розетку  ", "work_type": "electrical", "district": "north"}),
            ("Починить розетку", "electrical", "north"),
        )

    def test_invalid_input_is_rejected(self):
        good = {"title": "Заменить кран", "work_type": "plumbing", "district": "central"}
        for field, value in [("title", "   "), ("title", "я" * 121), ("title", 42),
                             ("work_type", "anything"), ("district", "unknown")]:
            with self.subTest(field=field, value=value):
                with self.assertRaises(ValueError):
                    validate_request({**good, field: value})
        for data in [None, [], {}, "text", {**good, "unexpected": "field"}]:
            with self.subTest(data=data):
                with self.assertRaises(ValueError):
                    validate_request(data)


class HttpValidationTests(unittest.TestCase):
    def setUp(self):
        # Невалидные запросы должны отклоняться до обращения к БД.
        self.client = create_app({"host": "127.0.0.1", "port": 1, "dbname": "unused"}).test_client()

    def test_create_rejects_empty_title(self):
        response = self.client.post("/api/requests", json={"title": " ", "work_type": "plumbing", "district": "north"})
        self.assertEqual(response.status_code, 400)

    def test_status_rejects_unknown_value(self):
        response = self.client.patch("/api/requests/1/status", json={"status": "anything"})
        self.assertEqual(response.status_code, 400)

    def test_form_without_json_is_rejected(self):
        response = self.client.post("/api/requests", data={"title": "Заявка"})
        self.assertEqual(response.status_code, 415)


if __name__ == "__main__":
    unittest.main()
