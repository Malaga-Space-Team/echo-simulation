"""Optional Studio adapters for trusted team solvers with RSSI-only inputs."""
import ast
import math
from pathlib import Path
from types import MappingProxyType

from algorithms import api, rssi_core


def studio_names():
    """Read literal opt-in flags without importing teammates' unfinished modules."""
    for name in api.available():
        path = Path(api.__file__).with_name(name + "_solver.py")
        try:
            statements = ast.parse(path.read_text(encoding="utf-8-sig")).body
        except SyntaxError:
            continue
        for item in statements:
            if (isinstance(item, ast.Assign) and isinstance(item.value, ast.Constant)
                    and item.value.value is True
                    and any(isinstance(t, ast.Name) and t.id == "STUDIO" for t in item.targets)):
                yield name
                break


def adapt(solver):
    def run(rows):
        import numpy as np
        names = ("t", "ball_lat", "ball_lon", "ball_alt", "rssi_dbm", "sigma_db")
        inputs = {k: np.array([r[i] for r in rows], dtype=float)
                  for i, k in enumerate(names, 1)}
        for arr in inputs.values():
            arr.setflags(write=False)
        fix = solver(MappingProxyType(inputs))
        if not isinstance(fix, api.Estimate):
            raise TypeError("Return an Estimate from solve()")
        if fix.status != "candidate":
            return fix.status, None, None
        x = (fix.lon - rssi_core.LON) * 111500 * math.cos(math.radians(rssi_core.LAT))
        y = (fix.lat - rssi_core.LAT) * 111500
        return fix.status, (x, y), fix.level_db
    return run


def display_name(name):
    # Preserve the labels used in existing saved scenarios.
    return name.upper() if name in ("ls", "wls") else name


def register(methods):
    from functools import lru_cache

    @lru_cache(maxsize=None)
    def selected(key):
        return adapt(api.load(key))

    for name in studio_names():
        def lazy(rows, key=name):
            return selected(key)(rows)
        methods[display_name(name)] = lazy
