import base64
import json
import shutil
import tempfile
import unittest
from pathlib import Path

import numpy as np
from scipy.stats import pearsonr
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

        figure = json.loads(app.get("plotly_chart")[-1].proto.spec)
        trend = next(trace for trace in figure["data"] if trace.get("mode") == "lines")

        def values(array):
            if isinstance(array, dict):
                return np.frombuffer(base64.b64decode(array["bdata"]), dtype=array["dtype"])
            return np.asarray(array)

        markers = [trace for trace in figure["data"] if trace.get("mode") == "markers"]
        x = np.concatenate([values(trace["x"]) for trace in markers])
        y = np.concatenate([values(trace["y"]) for trace in markers])
        self.assertEqual(len(x), 98)
        self.assertLessEqual(x.max(), 3716.651)
        self.assertLessEqual(y.max(), 0.90052)
        line_x, line_y = values(trend["x"]), values(trend["y"])
        np.testing.assert_allclose(line_x, [x.min(), x.max()])
        residuals = y - np.interp(x, line_x, line_y)
        # OLS residuals must have zero mean and no correlation with distance.
        self.assertAlmostEqual(float(residuals.mean()), 0, places=10)
        self.assertAlmostEqual(float(np.mean((x - x.mean()) * residuals)), 0, places=8)
        self.assertTrue(any("Pearson r =" in caption.value for caption in app.caption))
        expected_p = pearsonr(x, y).pvalue
        self.assertAlmostEqual(float(expected_p), 0.017722055947410057, places=10)
        self.assertTrue(any(f"Two-sided p = {expected_p:.4g}" in caption.value for caption in app.caption))

        app.checkbox[0].uncheck().run(timeout=30)
        self.assertFalse(app.exception)
        unfiltered = json.loads(app.get("plotly_chart")[-1].proto.spec)
        count = sum(len(values(trace["x"])) for trace in unfiltered["data"] if trace.get("mode") == "markers")
        self.assertEqual(count, 100)
        self.assertTrue(any("Two-sided p = 0.005149" in caption.value for caption in app.caption))


if __name__ == "__main__":
    unittest.main()
