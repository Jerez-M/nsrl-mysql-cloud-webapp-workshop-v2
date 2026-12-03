import unittest
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

import manage_users


class TestManageUsers(unittest.TestCase):
    def test_generate_password_length(self):
        pw = manage_users.generate_password(24)
        self.assertEqual(len(pw), 24)

    def test_build_user_sql_readonly_ssl(self):
        stmts = manage_users.build_user_sql("nsrl_app_user", "TestPass123!", "jj_nsrl", "readonly", require_x509=False)
        self.assertIn("REQUIRE SSL", stmts[0])
        self.assertIn("GRANT SELECT ON `jj_nsrl`.* TO 'nsrl_app_user'@'%'", stmts[2])

    def test_build_user_sql_x509(self):
        stmts = manage_users.build_user_sql("nsrl_loader_user", "TestPass123!", "jj_nsrl", "loader", require_x509=True)
        self.assertIn("REQUIRE X509", stmts[0])
        self.assertIn("CREATE VIEW", stmts[2])

    def test_reject_invalid_username(self):
        with self.assertRaises(ValueError):
            manage_users.build_user_sql("bad;user", "pw", "jj_nsrl", "readonly")


if __name__ == "__main__":
    unittest.main()
