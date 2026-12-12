"""
Fixed-Time baseline.

Runs SUMO with its default fixed signal timer (no control from us) on one
traffic scenario and saves summary metrics to results/summary.csv.

Usage (from repo root):
    python evaluation/run_fixedtime.py --scenario normal
    python evaluation/run_fixedtime.py --scenario low
    python evaluation/run_fixedtime.py --scenario high
    python evaluation/run_fixedtime.py --scenario normal --gui
"""

import argparse
import csv
import os
import xml.etree.ElementTree as ET

import traci

# ---------- Paths (relative to repo root) ----------
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
NET = os.path.join(ROOT, "simulation", "network", "grid.net.xml")
ROUTES_DIR = os.path.join(ROOT, "simulation", "routes")
RESULTS_DIR = os.path.join(ROOT, "results")
RAW_DIR = os.path.join(RESULTS_DIR, "raw")
SUMMARY_CSV = os.path.join(RESULTS_DIR, "summary.csv")

CONTROLLER = "fixed_time"
DEMAND_END = 3600      # vehicles are inserted during the first 3600 s
MAX_STEPS = 7200       # safety cap so the run can never loop forever

FIELDS = [
    "controller",
    "scenario",
    "seed",
    "vehicles_total",
    "throughput_3600s",
    "avg_travel_time_s",
    "avg_waiting_time_s",
    "avg_queue_per_step",
    "teleports",
    "sim_end_time_s",
]


def parse_args():
    p = argparse.ArgumentParser()
    p.add_argument("--scenario", default="normal", choices=["low", "normal", "high", "peak"])
    p.add_argument("--seed", type=int, default=42)
    p.add_argument("--gui", action="store_true", help="show SUMO GUI")
    return p.parse_args()


def get_incoming_lanes():
    """Unique incoming lanes of all traffic lights."""
    lanes = []
    for tls_id in traci.trafficlight.getIDList():
        lanes.extend(traci.trafficlight.getControlledLanes(tls_id))
    return list(dict.fromkeys(lanes))


def parse_tripinfo(path):
    """Average travel time and waiting time over all finished trips."""
    root = ET.parse(path).getroot()
    trips = root.findall("tripinfo")
    if not trips:
        return 0, 0.0, 0.0
    durations = [float(t.get("duration")) for t in trips]
    waits = [float(t.get("waitingTime")) for t in trips]
    n = len(trips)
    return n, sum(durations) / n, sum(waits) / n


def append_row(row):
    os.makedirs(RESULTS_DIR, exist_ok=True)
    new_file = not os.path.exists(SUMMARY_CSV)
    with open(SUMMARY_CSV, "a", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=FIELDS)
        if new_file:
            writer.writeheader()
        writer.writerow(row)


def main():
    args = parse_args()
    routes = os.path.join(ROUTES_DIR, f"{args.scenario}.rou.xml")
    if not os.path.exists(routes):
        raise SystemExit(f"Route file not found: {routes}")

    os.makedirs(RAW_DIR, exist_ok=True)
    tripinfo = os.path.join(RAW_DIR, f"{CONTROLLER}_{args.scenario}.tripinfo.xml")

    sumo_bin = "sumo-gui" if args.gui else "sumo"
    cmd = [
        sumo_bin,
        "-n", NET,
        "-r", routes,
        "--seed", str(args.seed),
        "--tripinfo-output", tripinfo,
        "--no-step-log", "true",
        "--no-warnings", "true",
    ]
    if args.gui:
        cmd += ["--delay", "50", "--start"]

    print(f"Running {CONTROLLER} on '{args.scenario}' traffic (seed {args.seed})...")
    traci.start(cmd)

    lanes = get_incoming_lanes()
    queue_sum = 0
    steps = 0
    arrived_by_demand_end = 0
    teleports = 0

    # Run until every vehicle has finished (or the safety cap is reached)
    while traci.simulation.getMinExpectedNumber() > 0 and steps < MAX_STEPS:
        traci.simulationStep()
        steps += 1

        queue_sum += sum(traci.lane.getLastStepHaltingNumber(l) for l in lanes)
        teleports += traci.simulation.getStartingTeleportNumber()

        arrived = traci.simulation.getArrivedNumber()
        if steps <= DEMAND_END:
            arrived_by_demand_end += arrived

    end_time = traci.simulation.getTime()
    traci.close()  # tripinfo file is completed on close

    n_trips, avg_travel, avg_wait = parse_tripinfo(tripinfo)

    row = {
        "controller": CONTROLLER,
        "scenario": args.scenario,
        "seed": args.seed,
        "vehicles_total": n_trips,
        "throughput_3600s": arrived_by_demand_end,
        "avg_travel_time_s": round(avg_travel, 2),
        "avg_waiting_time_s": round(avg_wait, 2),
        "avg_queue_per_step": round(queue_sum / max(steps, 1), 2),
        "teleports": teleports,
        "sim_end_time_s": end_time,
    }
    append_row(row)

    print("\n--- RESULT ---")
    for k, v in row.items():
        print(f"{k}: {v}")
    print(f"\nSaved to {SUMMARY_CSV}")


if __name__ == "__main__":
    main()