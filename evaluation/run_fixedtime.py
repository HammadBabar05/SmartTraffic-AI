"""
Fixed-Time baseline.

Runs SUMO with its default fixed signal timer (no control from us) on one
traffic scenario and saves:
    results/run_summary.csv                          (one row per run, appended)
    results/traffic_data_<controller>_<scenario>.csv (time-series, shared schema)

Usage (from repo root):
    python evaluation/run_fixedtime.py --scenario normal
    python evaluation/run_fixedtime.py --scenario low
    python evaluation/run_fixedtime.py --scenario high
    python evaluation/run_fixedtime.py --scenario peak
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
SUMMARY_CSV = os.path.join(RESULTS_DIR, "run_summary.csv")

CONTROLLER = "fixed_time"
GRID = 2                 # only the 2x2 network exists so far (3x3 comes later)
# TraCI occupancy is a FRACTION (0-1) of lane length covered by vehicle bodies.
# Stopped cars with 2.5 m gaps cannot exceed ~0.67, and in 2x2 baseline runs the
# maximum seen was 0.42 (Fixed-Time, peak). The roadmap value 0.8 can never be
# reached, so 0.3 is used (Fixed-Time peak: 56 of 380 samples, MaxPressure: 0).
SPILLBACK_OCC = 0.3

# The 4 real intersections of the 2x2 grid. netgenerate also put (useless)
# traffic lights on the 8 boundary nodes; those are switched off at start.
INNER_TLS = ["A0", "A1", "B0", "B1"]
DEMAND_END = 3600      # vehicles are inserted during the first 3600 s
MAX_STEPS = 7200       # safety cap so the run can never loop forever

FIELDS = [
    "controller",
    "scenario",
    "grid",
    "seed",
    "vehicles_total",
    "throughput_3600s",
    "avg_travel_time_s",
    "avg_waiting_time_s",
    "avg_queue_per_step",
    "spillback_samples",
    "teleports",
    "sim_end_time_s",
]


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


def disable_boundary_lights():
    """Switch off the traffic lights on boundary nodes (keep only INNER_TLS)."""
    for tls_id in traci.trafficlight.getIDList():
        if tls_id not in INNER_TLS:
            traci.trafficlight.setProgram(tls_id, "off")


def get_incoming_lanes():
    """Unique incoming lanes of the 4 real intersections."""
    lanes = []
    for tls_id in INNER_TLS:
        lanes.extend(traci.trafficlight.getControlledLanes(tls_id))
    return list(dict.fromkeys(lanes))


def run_tag(scenario, seed):
    """Suffix shared by every output file so different seeds never overwrite each other."""
    return f"{scenario}_seed{seed}"


def find_routes(scenario, seed):
    """Per-seed route file. Only seed 42 may fall back to the Day 1 file."""
    per_seed = os.path.join(ROUTES_DIR, f"{scenario}_seed{seed}.rou.xml")
    if os.path.exists(per_seed) or seed != 42:
        return per_seed
    return os.path.join(ROUTES_DIR, f"{scenario}.rou.xml")


def get_internal_lanes():
    """Lanes that run between two controlled intersections (spillback is measured here)."""
    incoming = set()
    for tls in INNER_TLS:
        incoming.update(traci.trafficlight.getControlledLanes(tls))
    internal = []
    for lane in sorted(incoming):
        edge = traci.lane.getEdgeID(lane)
        # edge id looks like "A1A0": from-node + to-node; both inner => internal road
        if len(edge) == 4 and edge[:2] in INNER_TLS and edge[2:] in INNER_TLS:
            internal.append(lane)
    return internal


def spillback_in_sample(internal_lanes):
    """True if any internal lane has occupancy >= SPILLBACK_OCC (fraction) right now."""
    return any(traci.lane.getLastStepOccupancy(l) >= SPILLBACK_OCC for l in internal_lanes)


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


TRAFFIC_FIELDS = [
    "time",
    "intersection_id",
    "approach",
    "vehicle_count",
    "queue",
    "avg_speed",
    "waiting_time",
]
LOG_INTERVAL = 10  # seconds between samples


class TrafficLogger:
    """
    Writes the shared time-series schema every LOG_INTERVAL seconds.

    Column definitions:
      time            simulation time in seconds
      intersection_id traffic light id (A0, A1, B0, B1)
      approach        incoming lane id (e.g. A1A0_0)
      vehicle_count   vehicles on the lane at that moment
      queue           halting vehicles (speed < 0.1 m/s) on the lane
      avg_speed       mean speed in m/s; empty lane -> lane speed limit
      waiting_time    SUMO lane waiting time: sum of the current waiting times
                      of all vehicles on the lane (seconds)
    """

    def __init__(self, path, interval=LOG_INTERVAL):
        self.interval = interval
        self.lanes = {}
        self.free_speed = {}
        for tls in INNER_TLS:
            lanes = list(dict.fromkeys(traci.trafficlight.getControlledLanes(tls)))
            self.lanes[tls] = lanes
            for lane in lanes:
                self.free_speed[lane] = traci.lane.getMaxSpeed(lane)

        os.makedirs(os.path.dirname(path), exist_ok=True)
        self.path = path
        self.file = open(path, "w", newline="")
        self.writer = csv.writer(self.file)
        self.writer.writerow(TRAFFIC_FIELDS)

    def sample(self, step):
        if step % self.interval != 0:
            return
        now = traci.simulation.getTime()
        for tls, lanes in self.lanes.items():
            for lane in lanes:
                count = traci.lane.getLastStepVehicleNumber(lane)
                queue = traci.lane.getLastStepHaltingNumber(lane)
                if count > 0:
                    speed = traci.lane.getLastStepMeanSpeed(lane)
                else:
                    speed = self.free_speed[lane]
                wait = traci.lane.getWaitingTime(lane)
                self.writer.writerow(
                    [now, tls, lane, count, queue, round(speed, 2), round(wait, 2)]
                )

    def close(self):
        self.file.close()


def append_row(row):
    os.makedirs(RESULTS_DIR, exist_ok=True)
    new_file = not os.path.exists(SUMMARY_CSV)
    with open(SUMMARY_CSV, "a", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=FIELDS)
        if new_file:
            writer.writeheader()
        writer.writerow(row)


def main():
    global ROUTES_DIR, RESULTS_DIR, RAW_DIR, SUMMARY_CSV

    args = parse_args()

    if args.routes_dir:
        ROUTES_DIR = os.path.abspath(args.routes_dir)

    if args.results_dir:
        RESULTS_DIR = os.path.abspath(args.results_dir)

    RAW_DIR = os.path.join(RESULTS_DIR, "raw")
    SUMMARY_CSV = os.path.join(RESULTS_DIR, "run_summary.csv")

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

    # Run until every vehicle has finished (or the safety cap is reached)
    while traci.simulation.getMinExpectedNumber() > 0 and steps < MAX_STEPS:
        traci.simulationStep()
        steps += 1

        logger.sample(steps)
        if steps % LOG_INTERVAL == 0 and spillback_in_sample(internal_lanes):
            spillback_samples += 1
        queue_sum += sum(traci.lane.getLastStepHaltingNumber(l) for l in lanes)
        teleports += traci.simulation.getStartingTeleportNumber()

        arrived = traci.simulation.getArrivedNumber()
        if steps <= DEMAND_END:
            arrived_by_demand_end += arrived

    end_time = traci.simulation.getTime()
    traci.close()  # tripinfo file is completed on close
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
    print(f"\nSaved summary to {SUMMARY_CSV}")
    print(f"Saved time-series to {traffic_csv}")


if __name__ == "__main__":
    main()