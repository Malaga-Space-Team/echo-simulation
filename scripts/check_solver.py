"""Check a new solver against the team and optional Studio interfaces."""
import argparse

from algorithms import api
from scripts.simulate import ECHO_GS, generate, evaluate
from studio import plugins
from studio.experiment import METHODS
from algorithms.rssi_adapter import observations


def check(name):
    solver = api.load(name)
    measured, _, _ = generate(42, [ECHO_GS])
    m = measured[ECHO_GS.name]
    result, _ = evaluate(m, solver)
    print(f"CLI: {name} | {len(m['t'])} frames | {result.status}")
    if name not in plugins.studio_names():
        print("CLI only. Studio requires a top-level literal STUDIO = True.")
        return
    label = plugins.display_name(name)
    rows = observations(m)
    for count in (1, 8, len(rows)):
        status, _, _ = METHODS[label](rows[:count])
        print(f"Studio: {label} | {count} frames | {status}")
    print("Interface check only. Verify accuracy separately.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("method", choices=api.available())
    check(parser.parse_args().method)
