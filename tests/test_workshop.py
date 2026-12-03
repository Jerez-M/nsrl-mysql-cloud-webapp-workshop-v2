import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "app"))
sys.path.insert(0, str(ROOT / "scripts"))

import server
import workshop


class TestCloudWorkshop(unittest.TestCase):
    def test_cloud_webapp_template_exists(self):
        self.assertTrue((ROOT / "infra" / "cloud-webapp.yaml").exists())
        self.assertTrue((ROOT / "infra" / "jenkins-host.yaml").exists())

    def test_sql_and_data_files_exist(self):
        for rel in ["sql/nsrl_mysql_schema.sql", "sql/queries.sql", "sql/create_users_ssl.sql",
                    "data/file.csv", "data/pkg.csv", "data/os.csv", "data/mfg.csv", "data/manifest.json"]:
            self.assertTrue((ROOT / rel).exists(), f"Missing {rel}")

    def test_flask_app_initialized(self):
        self.assertIsNotNone(server.app)

    def test_workshop_module_loaded(self):
        self.assertIsNotNone(workshop.__file__)


if __name__ == "__main__":
    unittest.main()
