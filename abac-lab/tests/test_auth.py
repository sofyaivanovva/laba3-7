import unittest
from app import create_app


class AuthenticationTests(unittest.TestCase):
    def setUp(self):
        self.client = create_app(db_config={}).test_client()

    def test_anonymous_api_is_denied(self):
        for path in ('/api/requests', '/api/requests/1'):
            response = self.client.get(path)
            self.assertEqual(response.status_code, 401)

    def test_anonymous_page_redirects_to_login(self):
        response = self.client.get('/')
        self.assertEqual(response.status_code, 302)
        self.assertTrue(response.location.endswith('/login'))

    def test_login_has_csrf_and_password_field(self):
        response = self.client.get('/login')
        self.assertEqual(response.status_code, 200)
        self.assertIn(b'name="csrf_token"', response.data)
        self.assertIn(b'type="password"', response.data)

    def test_non_ascii_csrf_is_denied(self):
        response = self.client.post('/login', data={'csrf_token': 'неверный'})
        self.assertEqual(response.status_code, 403)

    def test_login_and_logout_without_csrf_denied_before_database(self):
        self.assertEqual(self.client.post('/login', data={'username': 'manager_plumbing', 'password': 'demo12345'}).status_code, 403)
        self.assertEqual(self.client.post('/logout').status_code, 403)


if __name__ == '__main__':
    unittest.main()
