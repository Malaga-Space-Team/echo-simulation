"""Copy to algorithms/<name>_solver.py and replace solve()."""
from algorithms.api import Estimate

# Set False for phase or attitude inputs. See docs/guide.md.
STUDIO = True


def solve(measurements):
    """Use a single station's history. No ground truth is supplied."""
    if len(measurements["t"]) < 3:
        return Estimate("warmup")
    # Example successful return: Estimate("candidate", lat_deg, lon_deg)
    return Estimate("not_implemented")
