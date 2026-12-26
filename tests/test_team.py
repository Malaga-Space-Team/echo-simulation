import tempfile
import unittest
from pathlib import Path

import numpy as np

from algorithms.api import Estimate, available
from scripts.simulate import evaluate, generate, run, ECHO_GS
from algorithms.rssi_core import load_rows


class TeamTests(unittest.TestCase):
    def test_seed_and_input_contract(self):
        a, _, _ = generate(7, [ECHO_GS])
        b, _, _ = generate(7, [ECHO_GS])
        def probe(m):
            self.assertNotIn("lat", m)
            self.assertIn("dphi_rad", m)
            with self.assertRaises(ValueError):
                m["t"][0] = 100
            return Estimate("warmup")
        for key in a[ECHO_GS.name]:
            np.testing.assert_array_equal(a[ECHO_GS.name][key], b[ECHO_GS.name][key])
        self.assertEqual(evaluate(a[ECHO_GS.name], probe)[0].status, "warmup")

    def test_empty_and_invalid(self):
        self.assertEqual(evaluate({"t": []}, None)[0].status, "no_data")
        with self.assertRaises(ValueError):
            Estimate("candidate", float("nan"), 0)

    def test_studio_replay(self):
        self.assertTrue({"ls", "wls"} <= set(available()))
        with tempfile.TemporaryDirectory() as folder:
            out = Path(folder) / "trial"
            run(out, 42, [ECHO_GS], ["ls", "wls"])
            rows = load_rows(out / "replay.csv")[ECHO_GS.name]
            with np.load(out / "station_000.npz") as saved:
                self.assertEqual(len(rows), len(saved["dphi_rad"]))
            with self.assertRaises(FileExistsError):
                run(out, 42, [ECHO_GS], ["ls"])
