from pathlib import Path
import tempfile
import unittest

import start


class SecretPreparationTests(unittest.TestCase):
    def test_missing_password_with_existing_database_stops_without_new_secrets(self):
        with tempfile.TemporaryDirectory() as temporary:
            folder = Path(temporary) / ".secrets"
            with self.assertRaisesRegex(SystemExit, "пароль"):
                start.prepare_secrets(folder, database_exists=True)
            self.assertFalse(folder.exists())

    def test_restart_preserves_password(self):
        with tempfile.TemporaryDirectory() as temporary:
            folder = Path(temporary) / ".secrets"
            start.prepare_secrets(folder, database_exists=False)
            password = (folder / "db-password").read_text()
            self.assertGreaterEqual(len(password), 32)
            start.prepare_secrets(folder, database_exists=True)
            self.assertEqual((folder / "db-password").read_text(), password)


if __name__ == "__main__":
    unittest.main()
