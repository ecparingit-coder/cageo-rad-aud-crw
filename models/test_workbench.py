"""Regression checks for the browser-to-Python estimator, using the bundled manuscript data."""
import csv
import json
from pathlib import Path
import unittest

from workbench import DEFAULTS, run_configuration

HERE = Path(__file__).resolve().parent


class WorkbenchTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.records = json.loads((HERE / "observations.json").read_text(encoding="utf-8"))
        with (HERE / "outputs" / "model_scores_with_profiled_crw.csv").open() as source:
            cls.targets = {r["model"]: r for r in csv.DictReader(source)}

    def fit(self, models, scheme="Balanced", rows=None, **choices):
        return run_configuration({"observations": self.records if rows is None else rows, "settings": {
            **DEFAULTS, "models": models, "scheme": scheme, **choices}})

    def test_shared_kernels_reproduce_balanced_scores(self):
        run = self.fit(DEFAULTS["models"])
        self.assertEqual(run["unavailable"], [])
        for model in run["models"]:
            ref = "crw_5_200_600_km" if model["key"] == "crw_profile" else model["key"]
            self.assertAlmostEqual(model["rms_m"], float(self.targets[ref]["Balanced"]), places=7)
            self.assertEqual(sorted(p["row"] for p in model["predictions"]), list(range(38)))
            for p in model["predictions"]:
                station = self.records[p["row"]]
                self.assertNotEqual(p["fold"][-1], station["group"])
                self.assertAlmostEqual(station["dx"] - p["predicted_x_m"], p["residual_x_m"])
        self.assertEqual(run_configuration(run), run)

    def test_holdouts_cannot_choose_their_own_wavelength(self):
        changed = [dict(s, dx=s["dx"]+1000) if s["group"] == "B" else s for s in self.records]
        base = self.fit(["crw_profile"], search="100-1000")["models"][0]
        other = self.fit(["crw_profile"], search="100-1000", rows=changed)["models"][0]
        self.assertAlmostEqual(base["rms_m"], float(self.targets["crw_5_100_1000_km_sensitivity"]["Balanced"]), places=7)
        self.assertEqual(base["folds"][0]["parameters"], other["folds"][0]["parameters"])
        self.assertNotEqual(base["folds"][0]["test_rms_m"], other["folds"][0]["test_rms_m"])

    def test_exploratory_fixed_wavelength_and_invalid_geometry(self):
        run = self.fit(["crw", "full"], fixed_km=325)
        for m in run["models"]:
            self.assertNotAlmostEqual(m["rms_m"], float(self.targets[m["key"]]["Balanced"]))
            self.assertTrue(all(f["parameters"]["lambda_km"] == 325 for f in m["folds"]))
        flat = [dict(s, y=0.) for s in self.records]
        result = self.fit(["none", "rad"], rows=flat)
        self.assertEqual([m["key"] for m in result["models"]], ["none"])
        self.assertEqual(result["unavailable"][0]["key"], "rad")


if __name__ == "__main__":
    unittest.main()
