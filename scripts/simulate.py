"""Compare team algorithms on the same simulated measurements."""
import argparse
import csv
from dataclasses import asdict
import json
from pathlib import Path
import time
from types import MappingProxyType

import numpy as np

from algorithms.api import Estimate, available, load
from algorithms.rssi_adapter import observations
from algorithms.rssi_core import FIELDS
from utils.balloon import AttitudeModel, Balloon, FlightProfile
from utils.geo import ground_distance
from utils.groundstation import ECHO_GS, load_stations
from utils.sensors import SensorConfig, simulate_measurements

ROOT = Path(__file__).resolve().parents[1]


def generate(seed, stations):
    # The upstream models use scipy.stats with NumPy's global RNG.
    previous = np.random.get_state()
    try:
        np.random.seed(seed)
        profile = FlightProfile()
        attitude = AttitudeModel()
        sensors = SensorConfig()
        flight = Balloon(profile).simulate()
        m, truth = simulate_measurements(flight, attitude.simulate(flight.t), stations, sensors)
    finally:
        np.random.set_state(previous)
    for columns in m.values():
        columns["sigma_db"] = np.full(len(columns["t"]), sensors.rssi_error_db[1])
    settings = dict(profile=asdict(profile), attitude=asdict(attitude), sensors=asdict(sensors))
    return m, truth, settings


def evaluate(columns, solver):
    if len(columns["t"]) == 0:
        return Estimate("no_data"), 0.0
    inputs = {k: v.copy() for k, v in columns.items()}
    for v in inputs.values():
        v.setflags(write=False)
    start = time.perf_counter_ns()
    result = solver(MappingProxyType(inputs))
    elapsed = (time.perf_counter_ns() - start) / 1e6
    if not isinstance(result, Estimate):
        raise TypeError("solve() must return algorithms.api.Estimate")
    return result, elapsed


def run(out, seed, stations, names):
    solvers = {name: load(name) for name in names}
    measured, truth, settings = generate(seed, stations)
    out.mkdir(exist_ok=False, parents=True)
    metadata = dict(seed=seed, algorithms=list(solvers), stations=[asdict(s) for s in stations],
                    **settings)
    (out / "config.json").write_text(json.dumps(metadata, indent=2, default=lambda a: a.tolist()),
                                     encoding="utf-8")
    with (out / "results.csv").open("w", newline="", encoding="utf-8") as scores, \
         (out / "replay.csv").open("w", newline="", encoding="utf-8") as replay:
        writer, obs = csv.writer(scores), csv.writer(replay)
        writer.writerow(["station", "method", "frames", "status", "lat_deg", "lon_deg",
                         "error_m", "wall_ms"])
        obs.writerow(FIELDS)
        for index, (station, columns) in enumerate(measured.items()):
            # Preserve phase, attitude and GNSS together for other algorithms.
            np.savez_compressed(out / f"station_{index:03}.npz", station=station, **columns)
            obs.writerows((station, *row[1:]) for row in observations(columns))
            for name, solver in solvers.items():
                result, ms = evaluate(columns, solver)
                error = None
                if result.status == "candidate":
                    ref = truth[station]
                    error = ground_distance(result.lat, result.lon, ref["lat"], ref["lon"])
                writer.writerow([station, name, len(columns["t"]), result.status,
                                 result.lat, result.lon, error, ms])
    return out


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--out", type=Path)
    parser.add_argument("--methods", nargs="+", choices=available(), default=["ls", "wls"])
    parser.add_argument("--stations", nargs="+", help="Station names. Default: whole catalogue")
    args = parser.parse_args()
    stations = [ECHO_GS, *load_stations(ROOT / "data" / "groundstations.csv")]
    if args.stations:
        unknown = set(args.stations) - {s.name for s in stations}
        if unknown:
            parser.error(f"Unknown stations: {sorted(unknown)}")
        stations = [s for s in stations if s.name in args.stations]
    folder = args.out or ROOT / "runs" / f"seed-{args.seed}"
    if folder.exists():
        parser.error(f"{folder} already exists. Specify a new --out directory.")
    print(run(folder, args.seed, stations, args.methods))
