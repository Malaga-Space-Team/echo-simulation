import unittest

from algorithms import wls_solver


class WeightedLeastSquares(unittest.TestCase):
    def test_inverse_variance_and_floor(self):
        self.assertEqual(wls_solver.weights([0.1, 0.5, 1, 4]), [4, 4, 1, 1 / 16])

    def test_invalid_uncertainty(self):
        for sigma in [0, -1, float("nan"), float("inf")]:
            with self.subTest(sigma=sigma), self.assertRaises(ValueError):
                wls_solver.weights([sigma])
