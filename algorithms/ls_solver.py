from .rssi_adapter import solve_rssi


def solve(measurements):
    return solve_rssi(measurements, weighted=False)
