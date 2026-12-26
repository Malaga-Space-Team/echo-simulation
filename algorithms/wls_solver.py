"""Inverse-variance weighted nonlinear least squares for RSSI."""
from math import isfinite

from .rssi_adapter import solve_rssi

STUDIO = True

SIGMA_FLOOR_DB = 0.5


def weights(sigma_db):
    """Limit excessive influence from unrealistically small uncertainties."""
    if not all(isfinite(s) and s > 0 for s in sigma_db):
        raise ValueError("RSSI uncertainties must be positive and finite")
    return [1.0 / max(SIGMA_FLOOR_DB, float(s)) ** 2 for s in sigma_db]


def solve(measurements):
    """Return one candidate or rejection status for one station history."""
    return solve_rssi(measurements, weights=weights)
