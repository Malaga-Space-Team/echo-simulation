"""Copy to algorithms/<name>_solver.py and replace solve()."""
from algorithms.api import Estimate

# Set to True only if your method works with RSSI, time and GNSS alone.
STUDIO = False


def solve(measurements):
    """Use a single station's history. No ground truth is supplied."""
    if len(measurements["t"]) < 3:
        return Estimate("warmup")
    # Example successful return: Estimate("candidate", lat_deg, lon_deg)
    return Estimate("not_implemented")
