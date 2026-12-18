"""
MaxPressure runner.

Runs the same scenarios as run_fixedtime.py, but the signals are controlled
by control/max_pressure.py. Results are appended to results/run_summary.csv in
exactly the same format, so controllers can be compared directly.

Usage (from repo root):
    python evaluation/run_maxpressure.py --scenario normal
    python evaluation/run_maxpressure.py --scenario peak
    python evaluation/run_maxpressure.py --scenario peak --gui
"""

import argparse
import os
import sys

import traci

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

# Reuse helpers and settings from the Fixed-Time runner (same folder)
import run_fixedtime as fixedtime  # noqa: E402

from run_fixedtime import (  # noqa: E402
    DEMAND_END,
    INNER_TLS,
    MAX_STEPS,
    NET,
    RAW_DIR,
    RESULTS_DIR,
    ROUTES_DIR,
    SUMMARY_CSV,
    LOG_INTERVAL,
    GRID,
    TrafficLogger,
    append_row,
    disable_boundary_lights,
    find_routes,
    get_incoming_lanes,
    get_internal_lanes,
    parse_tripinfo,
    run_tag,
    spillback_in_sample,
)
from control.max_pressure import MaxPressureController  # noqa: E402

CONTROLLER = "max_pressure"


def parse_args():
    p = argparse.ArgumentParser()
    p.add_argument("--scenario", default="normal")
    p.add_argument("--seed", type=int, default=42)
    p.add_argument("--gui", action="store_true", help="show SUMO GUI")
    p.add_argument("--routes-dir", default=None,
                   help="optional directory containing route files")
    p.add_argument("--results-dir", default=None,
                   help="optional directory for this experiment's results")
    return p.parse_args()


def main():
    global ROUTES_DIR, RESULTS_DIR, RAW_DIR, SUMMARY_CSV

    args = parse_args()

    if args.routes_dir:
        fixedtime.ROUTES_DIR = os.path.abspath(args.routes_dir)

    if args.results_dir:
        fixedtime.RESULTS_DIR = os.path.abspath(args.results_dir)

    fixedtime.RAW_DIR = os.path.join(fixedtime.RESULTS_DIR, "raw")
    fixedtime.SUMMARY_CSV = os.path.join(
        fixedtime.RESULTS_DIR, "run_summary.csv"
    )

    # Synchronize imported path variables used by this runner.
    ROUTES_DIR = fixedtime.ROUTES_DIR
    RESULTS_DIR = fixedtime.RESULTS_DIR
    RAW_DIR = fixedtime.RAW_DIR
    SUMMARY_CSV = fixedtime.SUMMARY_CSV

    routes = find_routes(args.scenario, args.seed)
    if not os.path.exists(routes):
        raise SystemExit(f"Route file not found: {routes}")

    os.makedirs(RAW_DIR, exist_ok=True)
    tag = run_tag(args.scenario, args.seed)
    tripinfo = os.path.join(RAW_DIR, f"{CONTROLLER}_{tag}.tripinfo.xml")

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
    disable_boundary_lights()

    controller = MaxPressureController(INNER_TLS, min_green=10, max_green=60)
    traffic_csv = os.path.join(
        RESULTS_DIR, f"traffic_data_{CONTROLLER}_{tag}.csv"
    )
    logger = TrafficLogger(traffic_csv)
    lanes = get_incoming_lanes()
    internal_lanes = get_internal_lanes()
    spillback_samples = 0

    queue_sum = 0
    steps = 0
    arrived_by_demand_end = 0
    teleports = 0

    while traci.simulation.getMinExpectedNumber() > 0 and steps < MAX_STEPS:
        traci.simulationStep()
        steps += 1

        controller.step()  # our controller decides the signals here
        logger.sample(steps)
        if steps % LOG_INTERVAL == 0 and spillback_in_sample(internal_lanes):
            spillback_samples += 1

        queue_sum += sum(traci.lane.getLastStepHaltingNumber(l) for l in lanes)
        teleports += traci.simulation.getStartingTeleportNumber()

        arrived = traci.simulation.getArrivedNumber()
        if steps <= DEMAND_END:
            arrived_by_demand_end += arrived

    end_time = traci.simulation.getTime()
    traci.close()
    logger.close()

    n_trips, avg_travel, avg_wait = parse_tripinfo(tripinfo)

    row = {
        "controller": CONTROLLER,
        "scenario": args.scenario,
        "grid": GRID,
        "seed": args.seed,
        "vehicles_total": n_trips,
        "throughput_3600s": arrived_by_demand_end,
        "avg_travel_time_s": round(avg_travel, 2),
        "avg_waiting_time_s": round(avg_wait, 2),
        "avg_queue_per_step": round(queue_sum / max(steps, 1), 2),
        "spillback_samples": spillback_samples,
        "teleports": teleports,
        "sim_end_time_s": end_time,
    }
    append_row(row)

    print("\n--- RESULT ---")
    for k, v in row.items():
        print(f"{k}: {v}")
    print(f"\nPhase switches made by controller: {controller.switches}")
    print(f"Saved summary to {SUMMARY_CSV}")
    print(f"Saved time-series to {traffic_csv}")


if __name__ == "__main__":
    main()