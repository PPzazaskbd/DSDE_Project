import json
import shutil
import tempfile
import unittest
from pathlib import Path

from streamlit.testing.v1 import AppTest


DASHBOARD_DIR = Path(__file__).resolve().parents[1] / "dashboard"


class DashboardTests(unittest.TestCase):
    def test_scatterplot_renders_without_rail_overlay(self):
        with tempfile.TemporaryDirectory() as folder:
            app_dir = Path(folder)
            shutil.copy2(DASHBOARD_DIR / "dashboard.py", app_dir / "dashboard.py")
            shutil.copytree(DASHBOARD_DIR / "data" / "gold", app_dir / "data" / "gold")
            app = AppTest.from_file(str(app_dir / "dashboard.py")).run(timeout=30)
            self.assertFalse(app.exception)
            self.assertFalse(app.error)
            self.assertIn("4. Rail Distance vs Taxi Activity", [s.value for s in app.subheader])
            self.assertEqual(len(app.get("plotly_chart")), 2)

    def test_bundled_rail_overlay_and_scatterplot(self):
        overlay = json.loads((DASHBOARD_DIR / "data" / "rail_lines.geojson").read_text(encoding="utf-8"))
        self.assertEqual(overlay["type"], "FeatureCollection")
        self.assertTrue(overlay["features"])
        app = AppTest.from_file(str(DASHBOARD_DIR / "dashboard.py")).run(timeout=30)
        self.assertFalse(app.exception)
        self.assertFalse(app.error)
        self.assertEqual(len(app.get("plotly_chart")), 2)


if __name__ == "__main__":
    unittest.main()
