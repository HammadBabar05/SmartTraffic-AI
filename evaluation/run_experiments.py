"""
Experiment runner: runs any controller over scenarios and seeds and appends one
row per run to run_summary.csv (ROADMAP Day 7).

Usage (from repo root):
    # baselines (done by the same runners as run_batch.py, so the numbers are identical)
    python evaluation/run_experiments.py --controller baselines --scenario all --seed 101-105

    # a trained DQN, on the validation seeds, for the Day 8 gate
    python evaluation/run_experiments.py --controller dqn_a ^
        --checkpoint control/checkpoints/dqn_a_best.pth --scenario peak,sudden_surge --seed 21-25

    # try another checkpoint without touching the main results file
    python evaluation/run_experiments.py --controller dqn_a --checkpoint model.pth ^
        --label dqn_a_ep60 --results-dir results/dev --scenario all --seed 21-25 --decision-log

Controllers: fixed_time, max_pressure, baselines (both), dqn_a, dqn_b, dqn_c, dqn_d.
A DQN is played greedily (no exploration) through control/env.py until the network
is empty, exactly like the baselines, so its run_summary.csv row is comparable.
dqn_b, dqn_c and dqn_d use use_pred, which needs prediction/gru_v1.pth (team Drive).

Rows are keyed by (controller, scenario, grid, seed). Runs that already have a row are
skipped, so an interrupted experiment can be started again with the same command.
Use --label to keep several checkpoints of the same variant apart. The final test
rows must carry the plain controller name (dqn_a ...), so do not use --label for them.

After a DQN run the script prints the Day 8 gate table: average waiting time of the
DQN against Fixed-Time and MaxPressure per scenario.
"""

import argparse
import os
import sys
import time

import numpy as np

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
EVAL_DIR = os.path.join(ROOT, "evaluation")
for _p in (ROOT, EVAL_DIR):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import run_batch as batch  # noqa: E402  (plan, skipping, route files, baseline runs)
import run_fixedtime as fixedtime  # noqa: E402  (summary columns and writer)
from control.env import TrafficEnv  # noqa: E402

BASELINES = ["fixed_time", "max_pressure"]
# ROADMAP 7.4: which feature flags each DQN variant uses
DQN_FLAGS = {
    "dqn_a": {},
    "dqn_b": {"use_pred": True},
    "dqn_c": {"use_pred": True, "use_neighbor": True},
    "dqn_d": {"use_pred": True, "use_neighbor": True, "use_spill": True},
}
GATE_SCENARIOS = ["peak", "sudden_surge"]
VALIDATION_SEEDS = set(range(21, 26))


def load_agent(checkpoint, state_dim, hidden_dim):
    """Same construction as control/eval_dqn.py: DQNAgent(state_dim, 2) + load()."""
    try:
        from control.dqn_agent import DQNAgent
    except ImportError as err:
        raise SystemExit(
            f"Cannot load the DQN agent ({err}).\n"
            "It needs `pip install torch` and control/dqn_agent.py "
            "(Hanzala's PR must be merged into master first).")
    agent = DQNAgent(state_dim=state_dim, action_dim=2, hidden_dim=hidden_dim)
    agent.load(checkpoint)
    return agent


def run_dqn(agent_holder, args, label, scenario, seed):
    """One greedy DQN run until the network is empty. Returns (status, message)."""
    flags = DQN_FLAGS[args.controller]
    log_path = None
    if args.decision_log:
        log_path = os.path.join(batch.RESULTS_DIR, "decisions", f"{label}_{scenario}_seed{seed}.csv")
    env = TrafficEnv(scenario, seed, grid=args.grid, until_empty=True,
                     controller_name=label, decision_log=log_path, **flags)
    try:
        if agent_holder.get("agent") is None:
            agent_holder["agent"] = load_agent(args.checkpoint, env.state_size, args.hidden_dim)
        agent = agent_holder["agent"]

        obs = env.reset()
        done = env.done
        while not done:
            actions = {
                tls: int(agent.select_action(np.asarray(state, dtype=np.float32).reshape(-1),
                                             eval_mode=True))
                for tls, state in obs.items()
            }
            obs, _rewards, done, _info = env.step(actions)
        row = env.summary()
    finally:
        env.close()

    fixedtime.RESULTS_DIR = batch.RESULTS_DIR
    fixedtime.SUMMARY_CSV = batch.SUMMARY_CSV
    fixedtime.append_row(row)

    problems = []
    expected = batch.count_vehicles(batch.route_file(scenario, seed, args.grid))
    if int(row["vehicles_total"]) != expected:
        problems.append(f"vehicles_total {row['vehicles_total']} != {expected} in route file")
    if int(row["teleports"]) != 0:
        problems.append(f"teleports = {row['teleports']}")
    if problems:
        return "INVALID", "; ".join(problems)
    return "OK", f"wait {row['avg_waiting_time_s']} s, travel {row['avg_travel_time_s']} s"


def gate_report(label, scenarios, seeds, grid):
    """Average waiting time of `label` against Fixed-Time and MaxPressure (Day 8 gate)."""
    rows = batch.read_summary()

    def mean_wait(controller, scenario):
        vals = [float(r["avg_waiting_time_s"]) for r in rows
                if r["controller"] == controller and r["scenario"] == scenario
                and str(r.get("grid") or 2) == str(grid) and int(r["seed"]) in seeds]
        return sum(vals) / len(vals) if len(vals) == len(seeds) else None

    print(f"\nAverage waiting time (s) over seeds {sorted(seeds)}:")
    print(f"  {'scenario':13s} {label:>14s} {'fixed_time':>12s} {'max_pressure':>13s}")
    gate = {}
    for sc in scenarios:
        mine, fixed, mp = (mean_wait(label, sc), mean_wait("fixed_time", sc), mean_wait("max_pressure", sc))
        show = lambda v: f"{v:.2f}" if v is not None else "-"
        print(f"  {sc:13s} {show(mine):>14s} {show(fixed):>12s} {show(mp):>13s}")
        gate[sc] = (mine, fixed)

    if set(seeds) != VALIDATION_SEEDS or not all(s in scenarios for s in GATE_SCENARIOS):
        print("\nGate verdict needs the validation seeds 21-25 and the scenarios peak and sudden_surge.")
        return
    if any(None in gate[s] for s in GATE_SCENARIOS):
        print("\nGate verdict not possible: Fixed-Time rows for these seeds are missing in run_summary.csv.")
        return
    passed = all(gate[s][0] < gate[s][1] for s in GATE_SCENARIOS)
    detail = ", ".join(f"{s}: {gate[s][0]:.2f} vs {gate[s][1]:.2f}" for s in GATE_SCENARIOS)
    print(f"\nGate (lower waiting time than Fixed-Time on peak AND sudden_surge): "
          f"{'PASS' if passed else 'FAIL'}  ({detail})")


def parse_scenarios(text):
    if text == "all":
        return list(batch.SCENARIOS)
    names = [s.strip() for s in text.split(",") if s.strip()]
    unknown = [s for s in names if s not in batch.SCENARIOS]
    if unknown:
        raise SystemExit(f"Unknown scenario(s) {unknown}. Choose from: all, {', '.join(batch.SCENARIOS)}")
    return names


def main(argv=None):
    p = argparse.ArgumentParser(description="Run any controller over scenarios and seeds.")
    p.add_argument("--controller", required=True, choices=[*BASELINES, "baselines", *DQN_FLAGS])
    p.add_argument("--checkpoint", help="saved DQN model (.pth), needed for dqn_*")
    p.add_argument("--label", help="controller name written to run_summary.csv (default: the controller)")
    p.add_argument("--scenario", default="all", help="all, or a comma list such as peak,sudden_surge")
    p.add_argument("--seed", required=True, help="e.g. 21-25 or 101-105 or 1,5,21-25")
    p.add_argument("--grid", type=int, default=2, choices=[2, 3])
    p.add_argument("--hidden-dim", type=int, default=128, help="hidden size of the DQN (default as in dqn_agent.py)")
    p.add_argument("--routes-dir", default=None)
    p.add_argument("--results-dir", default=None,
                   help="folder of run_summary.csv (default: results/); use e.g. results/dev for trials")
    p.add_argument("--decision-log", action="store_true",
                   help="DQN only: also write results/decisions/<label>_<scenario>_seed<N>.csv")
    p.add_argument("--no-skip", action="store_true", help="rerun even if the run is already in run_summary.csv")
    p.add_argument("--dry-run", action="store_true", help="only list what would run")
    args = p.parse_args(argv)

    is_dqn = args.controller in DQN_FLAGS
    if is_dqn:
        if not args.dry_run and not (args.checkpoint and os.path.isfile(args.checkpoint)):
            print(f"ERROR: --checkpoint must be an existing model file for {args.controller}"
                  f" (got {args.checkpoint!r}).")
            sys.exit(2)
        try:
            TrafficEnv("normal", 1, grid=args.grid, **DQN_FLAGS[args.controller])   # flags check only
        except NotImplementedError as err:
            print(f"ERROR: {args.controller} cannot run yet: {err}")
            sys.exit(2)
        label = args.label or args.controller
        controllers = [label]
    else:
        if args.checkpoint or args.label or args.decision_log:
            print("ERROR: --checkpoint, --label and --decision-log are only for dqn_* controllers.")
            sys.exit(2)
        controllers = BASELINES if args.controller == "baselines" else [args.controller]

    if args.routes_dir:
        batch.ROUTES_DIR = os.path.abspath(args.routes_dir)
    if args.results_dir:
        batch.RESULTS_DIR = os.path.abspath(args.results_dir)
    batch.RUNS_DIR = os.path.join(batch.RESULTS_DIR, "runs")
    batch.SUMMARY_CSV = os.path.join(batch.RESULTS_DIR, "run_summary.csv")
    fixedtime.ROUTES_DIR = batch.ROUTES_DIR

    scenarios = parse_scenarios(args.scenario)
    seeds = batch.parse_seeds(args.seed)

    missing = [batch.route_file(s, sd, args.grid) for sd in seeds for s in scenarios
               if not os.path.exists(batch.route_file(s, sd, args.grid))]
    if missing:
        print(f"ERROR: {len(missing)} route file(s) missing, for example:\n  {missing[0]}")
        print(f"Create them first, e.g.:\n  python simulation/make_scenarios.py --scenario all "
              f"--seed {args.seed} --grid {args.grid}")
        sys.exit(2)

    done = set() if args.no_skip else batch.finished_runs()
    plan, skipped = [], 0
    for seed in seeds:
        for scenario in scenarios:
            for controller in controllers:
                if batch.run_key(controller, scenario, args.grid, seed) in done:
                    skipped += 1
                else:
                    plan.append((controller, scenario, seed))

    print(f"{len(plan)} run(s) to do, {skipped} already in run_summary.csv (skipped)")
    if args.dry_run:
        for controller, scenario, seed in plan:
            print(f"  {controller:13s} {scenario:13s} seed {seed}")
        return

    problems, started, agent_holder = [], time.time(), {}
    for i, (controller, scenario, seed) in enumerate(plan, 1):
        t0 = time.time()
        try:
            if is_dqn:
                status, msg = run_dqn(agent_holder, args, controller, scenario, seed)
            else:
                status, msg = batch.run_one(controller, scenario, seed, args.grid)
        except Exception as err:   # keep the batch going, report at the end
            status, msg = "FAILED", f"{type(err).__name__}: {err}"
        print(f"[{i}/{len(plan)}] {controller:13s} {scenario:13s} seed {seed:<4d} "
              f"{status:7s} {time.time() - t0:5.0f}s  {msg}", flush=True)
        if status != "OK":
            problems.append((controller, scenario, seed, status, msg))

    minutes = (time.time() - started) / 60
    print(f"\nFinished {len(plan)} run(s) in {minutes:.1f} min, {len(problems)} problem(s).")
    for controller, scenario, seed, status, msg in problems:
        print(f"  {status}: {controller} {scenario} seed {seed}: {msg}")

    if is_dqn:
        gate_report(controllers[0], scenarios, set(seeds), args.grid)
    if problems:
        sys.exit(1)


if __name__ == "__main__":
    main()