"""One solver per *_solver.py. Discovery does not import unselected modules."""
from dataclasses import dataclass
from importlib import import_module
from math import isfinite
from pathlib import Path


@dataclass(frozen=True)
class Estimate:
    status: str
    lat: float | None = None
    lon: float | None = None
    level_db: float | None = None

    def __post_init__(self):
        if self.level_db is not None and not isfinite(self.level_db):
            raise ValueError("Non-finite reference level")
        if not self.status:
            raise ValueError("A status is required")
        if self.status == "candidate":
            if (self.lat is None or self.lon is None or not isfinite(self.lat)
                    or not isfinite(self.lon) or abs(self.lat) > 90 or abs(self.lon) > 180):
                raise ValueError("Expected finite latitude and longitude in degrees")
        elif self.lat is not None or self.lon is not None:
            raise ValueError("Rejected fixes must not include coordinates")


def available():
    return sorted(p.stem.removesuffix("_solver")
                  for p in Path(__file__).parent.glob("*_solver.py")
                  if p.stem.isidentifier() and not p.stem.startswith("_"))


def load(name):
    if name not in available():
        raise ValueError(f"Unknown algorithm: {name}")
    return import_module(f"algorithms.{name}_solver").solve
