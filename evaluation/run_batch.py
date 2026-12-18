"""
Batch runner: runs controllers over scenarios and seed ranges.

Usage (from repo root):
    python evaluation/run_batch.py --controller all --scenario all --seed 1-10
    python evaluation/run_batch.py --controller max_pressure --scenario peak --seed 11-20
    python evaluation/run_batch.py --scenario all --seed 1-10 --dry-run

Every run is done by the controller's own runner (run_fixedtime.py,
run_maxpressure.py), so a batch run gives exactly the same result as running
the runner by hand. After each run this script:
  - checks the new row in results/run_summary.csv: vehicles_total must equal the
    number of vehicles in the route file and teleports must be 0
  - moves the traffic time-series CSV to results/runs/<controller>/

Runs that already have a row in run_summary.csv are skipped, so an interrupted
batch can simply be started again with the same command (use --no-skip to
force a rerun; then delete the old row by hand, otherwise it appears twice).

Seeds are the outer loop, so an interrupted batch always has complete seeds.
"""

import argparse
import csv
import os
import subprocess
import sys
import time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
EVAL_DIR = os.path.join(ROOT, "evaluation")
ROUTES_DIR = os.path.join(ROOT, "simulation", "routes")
RESULTS_DIR = os.path.join(ROOT, "results")
RUNS_DIR = os.path.join(RESULTS_DIR, "runs")
SUMMARY_CSV = os.path.join(RESULTS_DIR, "run_summary.csv")

RUNNERS = {
    "fixed_time": "run_fixedtime.py",
    "max_pressure": "run_maxpressure.py",
}
SCENARIOS = ["low", "normal", "high", "peak",
             "morning_peak", "sudden_surge", "imbalance"]


def parse_seeds(text):
    """'1-10' or '1,5,21-25' -> list of ints."""
    seeds = []
    for part in text.split(","):
        first, _, last = part.strip().partition("-")
        seeds.extend(range(int(first), int(last or first) + 1))
    return sorted(set(seeds))


def read_summary():
    if not os.path.exists(SUMMARY_CSV):
        return []
    with open(SUMMARY_CSV, newline="") as f:
        return list(csv.DictReader(f))


def run_key(controller, scenario, grid, seed):
    return (controller, scenario, str(grid), str(seed))


def finished_runs():
    return {run_key(r["controller"], r["scenario"], r.get("grid") or 2, r["seed"])
            for r in read_summary()}


def route_file(scenario, seed, grid):
    suffix = "" if grid == 2 else f"_grid{grid}"
    return os.path.join(ROUTES_DIR, f"{scenario}_seed{seed}{suffix}.rou.xml")


def count_vehicles(path):
    with open(path, encoding="utf-8", errors="ignore") as f:
        return f.read().count("<vehicle ")


def move_traffic_csv(controller, scenario, seed):
    name = f"traffic_data_{controller}_{scenario}_seed{seed}.csv"
    src = os.path.join(RESULTS_DIR, name)
    dest_dir = os.path.join(RUNS_DIR, controller)
    dest = os.path.join(dest_dir, name)

    if not os.path.isfile(src):
        return False
    if os.path.exists(dest):
        return False

    os.makedirs(dest_dir, exist_ok=True)
    os.rename(src, dest)
    return True


def run_one(controller, scenario, seed, grid):
    """Returns (status, message). status: OK, INVALID or FAILED."""
    cmd = [
        sys.executable,
        os.path.join(EVAL_DIR, RUNNERS[controller]),
        "--scenario", scenario,
        "--seed", str(seed),
        "--routes-dir", ROUTES_DIR,
        "--results-dir", RESULTS_DIR,
    ]
    if grid != 2:
        cmd += ["--grid", str(grid)]
    proc = subprocess.run(cmd, cwd=ROOT, capture_output=True, text=True)
    if proc.returncode != 0:
        tail = (proc.stderr or proc.stdout).strip().splitlines()[-3:]
        return "FAILED", " | ".join(tail)

    rows = read_summary()
    last = rows[-1] if rows else None
    if (not last or last["controller"] != controller
            or last["scenario"] != scenario
            or str(last["seed"]) != str(seed)
            or str(last.get("grid") or 2) != str(grid)):
        return "FAILED", "runner finished but no matching row in selected summary file"

    problems = []
    expected = count_vehicles(route_file(scenario, seed, grid))

    if int(last["vehicles_total"]) != expected:
        problems.append(
            f"vehicles_total {last['vehicles_total']} != {expected} in route file"
        )
    if int(last["teleports"]) != 0:
        problems.append(f"teleports = {last['teleports']}")

    if not move_traffic_csv(controller, scenario, seed):
        problems.append("traffic CSV missing or destination already exists")

    if problems:
        return "INVALID", "; ".join(problems)
    return "OK", f"wait {last['avg_waiting_time_s']} s, travel {last['avg_travel_time_s']} s"


def main():
    p = argparse.ArgumentParser(description="Run controllers over scenarios and seeds.")
    p.add_argument("--controller", default="all", choices=["all", *RUNNERS])
    p.add_argument("--scenario", default="all", choices=["all", *SCENARIOS])
    p.add_argument("--seed", default="1", help="e.g. 1, 1-10 or 1,5,21-25")
    p.add_argument("--grid", type=int, default=2, choices=[2, 3])
    p.add_argument("--routes-dir", default=None,
                   help="optional directory containing route files")
    p.add_argument("--results-dir", default=None,
                   help="optional directory for this experiment's results")
    p.add_argument("--no-skip", action="store_true",
                   help="rerun even if the run is already in run_summary.csv")
    p.add_argument("--dry-run", action="store_true", help="only list what would run")
    args = p.parse_args()

    global ROUTES_DIR, RESULTS_DIR, RUNS_DIR, SUMMARY_CSV

    if args.routes_dir:
        ROUTES_DIR = os.path.abspath(args.routes_dir)

    if args.results_dir:
        RESULTS_DIR = os.path.abspath(args.results_dir)

    RUNS_DIR = os.path.join(RESULTS_DIR, "runs")
    SUMMARY_CSV = os.path.join(RESULTS_DIR, "run_summary.csv")

    controllers = list(RUNNERS) if args.controller == "all" else [args.controller]
    scenarios = SCENARIOS if args.scenario == "all" else [args.scenario]
    seeds = parse_seeds(args.seed)

    missing = [route_file(s, sd, args.grid) for sd in seeds for s in scenarios
               if not os.path.exists(route_file(s, sd, args.grid))]
    if missing:
        print(f"ERROR: {len(missing)} route file(s) missing, for example:\n  {missing[0]}")
        print("Create them first, e.g.:\n"
              f"  python simulation/make_scenarios.py --scenario all --seed {args.seed}"
              f" --grid {args.grid}")
        sys.exit(2)

    done = set() if args.no_skip else finished_runs()
    plan, skipped = [], 0
    for seed in seeds:
        for scenario in scenarios:
            for controller in controllers:
                if run_key(controller, scenario, args.grid, seed) in done:
                    skipped += 1
                else:
                    plan.append((controller, scenario, seed))

    print(f"{len(plan)} run(s) to do, {skipped} already in run_summary.csv (skipped)")
    if args.dry_run:
        for controller, scenario, seed in plan:
            print(f"  {controller:13s} {scenario:13s} seed {seed}")
        return

    problems, started = [], time.time()
    for i, (controller, scenario, seed) in enumerate(plan, 1):
        t0 = time.time()
        status, msg = run_one(controller, scenario, seed, args.grid)
        print(f"[{i}/{len(plan)}] {controller:13s} {scenario:13s} seed {seed:<4d} "
              f"{status:7s} {time.time() - t0:5.0f}s  {msg}", flush=True)
        if status != "OK":
            problems.append((controller, scenario, seed, status, msg))

    minutes = (time.time() - started) / 60
    print(f"\nFinished {len(plan)} run(s) in {minutes:.1f} min, {len(problems)} problem(s).")
    for controller, scenario, seed, status, msg in problems:
        print(f"  {status}: {controller} {scenario} seed {seed}: {msg}")
    if problems:
        sys.exit(1)


if __name__ == "__main__":
    main()