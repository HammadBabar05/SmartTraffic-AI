"""
Writes one route file per (scenario, seed) for the seven scenarios in ROADMAP 7.2.

Usage (from repo root):
    python simulation/make_scenarios.py --scenario morning_peak --seed 1 --grid 2
    python simulation/make_scenarios.py --scenario all --seed 1-25,101-105
"""

import argparse
import os
import random
import subprocess
import sys

import sumolib

SIM_DIR = os.path.dirname(os.path.abspath(__file__))
NETWORK_DIR = os.path.join(SIM_DIR, "network")
ROUTES_DIR = os.path.join(SIM_DIR, "routes")
DURATION = 3600
WEST_SHARE = 0.75

# Vehicles per hour in equal time slices of the 3600 s run.
DEMAND = {
    "low": [720],
    "normal": [1200],
    "high": [2400],
    "peak": [4800],
    "morning_peak": [600, 1500, 2400, 2400, 1500, 600],      # 10-min slices
    "sudden_surge": [1200] * 5 + [4800] * 2 + [1200] * 5,    # 5-min slices
    "imbalance": [1500],
}


def network_path(grid):
    name = "grid.net.xml" if grid == 2 else f"grid{grid}.net.xml"
    return os.path.join(NETWORK_DIR, name)


def route_path(scenario, seed, grid, output_dir=None):
    suffix = "" if grid == 2 else f"_grid{grid}"
    directory = output_dir or ROUTES_DIR
    return os.path.join(directory, f"{scenario}_seed{seed}{suffix}.rou.xml")


def random_trips(net, trips, routes, scenario, seed):
    tool = os.path.join(os.environ["SUMO_HOME"], "tools", "randomTrips.py")
    periods = [str(3600 / vph) for vph in DEMAND[scenario]]
    subprocess.run(
        [sys.executable, tool, "-n", net, "-o", trips, "-r", routes,
         "-b", "0", "-e", str(DURATION), "-p", *periods,
         "--seed", str(seed), "--fringe-factor", "10"],
        check=True,
    )


def imbalance_trips(net, trips, routes, seed):
    """Exactly 75 % of trips enter from the west boundary, the rest from N, E, S."""
    rng = random.Random(seed)
    edges = sumolib.net.readNet(net).getEdges()
    # boundary nodes have no traffic light (their type is "priority")
    entries = [e for e in edges if e.getFromNode().getType() != "traffic_light"]
    exits = [e for e in edges if e.getToNode().getType() != "traffic_light"]
    min_x = min(e.getFromNode().getCoord()[0] for e in entries)
    west = [e for e in entries if e.getFromNode().getCoord()[0] == min_x]
    other = [e for e in entries if e not in west]

    count = DEMAND["imbalance"][0] * DURATION // 3600
    n_west = round(count * WEST_SHARE)
    origins = [rng.choice(west) for _ in range(n_west)]
    origins += [rng.choice(other) for _ in range(count - n_west)]
    rng.shuffle(origins)

    with open(trips, "w") as f:
        f.write("<routes>\n")
        for i, origin in enumerate(origins):
            # no trip back out of the road it came in on
            dest = rng.choice(
                [e for e in exits if e.getToNode() != origin.getFromNode()])
            f.write(f'    <trip id="{i}" depart="{i * DURATION / count:.2f}" '
                    f'from="{origin.getID()}" to="{dest.getID()}"/>\n')
        f.write("</routes>\n")
    subprocess.run(["duarouter", "-n", net, "--route-files", trips, "-o", routes],
                   check=True)


def generate(scenario, seed, grid, output_dir=None):
    net = network_path(grid)
    if not os.path.exists(net):
        raise SystemExit(f"Network not found: {net} (run make_network.py first)")

    directory = output_dir or ROUTES_DIR
    os.makedirs(directory, exist_ok=True)
    routes = route_path(scenario, seed, grid, directory)
    trips = routes.replace(".rou.xml", ".trips.xml")

    if os.path.exists(routes) or os.path.exists(trips):
        raise SystemExit(
            f"Refusing to overwrite existing output: {routes} or {trips}"
        )
    if scenario == "imbalance":
        imbalance_trips(net, trips, routes, seed)
    else:
        random_trips(net, trips, routes, scenario, seed)
    print(f"Written: {routes}")


def parse_seeds(text):
    seeds = []
    for part in text.split(","):
        first, _, last = part.partition("-")
        seeds.extend(range(int(first), int(last or first) + 1))
    return seeds


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--scenario", default="all", choices=["all", *DEMAND])
    p.add_argument("--seed", default="1", help="e.g. 1 or 1-25,101-105")
    p.add_argument("--grid", type=int, default=2, choices=[2, 3])
    p.add_argument(
        "--output-dir",
        default=None,
        help="Optional route output directory (default: simulation/routes)",
    )
    args = p.parse_args()

    scenarios = list(DEMAND) if args.scenario == "all" else [args.scenario]
    for scenario in scenarios:
        for seed in parse_seeds(args.seed):
            generate(scenario, seed, args.grid, args.output_dir)


if __name__ == "__main__":
    main()