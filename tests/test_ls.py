import unittest

from algorithms import ls_solver
from scripts.reference import simulate


class LeastSquares(unittest.TestCase):
    def test_quality_labels_do_not_change_solution(self):
        rows, _ = simulate("calibrated", 0)
        keys = ("t", "ball_lat", "ball_lon", "ball_alt", "rssi_dbm", "sigma_db")
        inputs = dict(zip(keys, zip(*(r[1:] for r in rows))))
        baseline = ls_solver.solve(inputs)
        self.assertEqual(baseline.status, "candidate")
        inputs["sigma_db"] = [5 - s for s in inputs["sigma_db"]]
        self.assertEqual(baseline, ls_solver.solve(inputs))
