"""Adapt the team's per-station columns to the RSSI reference implementation."""
from . import rssi_core
from .api import Estimate


def observations(m):
    keys = ("t", "ball_lat", "ball_lon", "ball_alt", "rssi_dbm", "sigma_db")
    return [("station", *map(float, row))
            for row in zip(*(m[k] for k in keys), strict=True)]


def solve_rssi(m, *, weighted):
    status, point, _ = rssi_core.fit(observations(m), weighted)
    if point is None:
        return Estimate(status)
    return Estimate(status, *rssi_core.geo(*point))
