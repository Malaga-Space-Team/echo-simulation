"""Ordinary nonlinear least squares for a stationary RSSI transmitter."""
from .rssi_adapter import solve_rssi

STUDIO = True


def weights(sigma_db):
    """Ignore quality labels. Each frame has the same influence."""
    return [1.0] * len(sigma_db)


def solve(measurements):
    """Return one candidate or rejection status for one station history."""
    return solve_rssi(measurements, weights=weights)
