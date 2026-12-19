"""
Sanity tests for control/env.py (Day 4).

Run from the repo root (needs the route file of the chosen scenario and seed):
    python simulation/make_scenarios.py --scenario normal --seed 1
    python control/env_sanity_test.py
    python control/env_sanity_test.py --scenario normal --seed 1 --summary results/run_summary.csv

Tests
  1. reset() returns valid observations for all four intersections
  2. env + MaxPressure rule == evaluation/run_maxpressure.py (exact same numbers)
  3. Fixed-Time-like behaviour (roadmap sanity test):
       a. switching at 40 s gives about the Fixed-Time result (green 42 s)
       b. "never switch" -> every green is cut by the safety layer at 60 s
  4. random policy: no teleports, every green lasts 10-60 s, run is reproducible
  5. training mode ends at 3600 s and returns all intersections
  6. variant flags are refused until they are implemented
"""

import argparse
import csv
import os
import sys

import numpy as np
import traci

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from control.env import STATE_SIZE, TrafficEnv  # noqa: E402
from control.max_pressure import MaxPressureController  # noqa: E402

COMPARE = ["vehicles_total", "throughput_3600s", "avg_travel_time_s", "avg_waiting_time_s",
           "avg_queue_per_step", "spillback_samples", "teleports", "sim_end_time_s"]
results = []


def check(name, ok, detail=""):
    results.append(ok)
    print(f"[{'PASS' if ok else 'FAIL'}] {name}" + (f"  ({detail})" if detail else ""))


def run_episode(env, policy):
    """Play one full episode; policy(env, ready_list) -> {tls: action}."""
    obs = env.reset()
    done = env.done
    while not done:
        obs, rewards, done, info = env.step(policy(env, list(env.ready)))
    return env.summary()


def never_switch(env, ready):
    return {tls: 0 for tls in ready}


def switch_after_40s(env, ready):
    """Fixed-Time-like: switch at the first decision once the green is 40 s old."""
    now = traci.simulation.getTime()
    return {tls: 1 if env.safety.elapsed(tls, now) >= 40 else 0 for tls in ready}


def make_random_policy(seed):
    rng = np.random.default_rng(seed)
    return lambda env, ready: {tls: int(rng.integers(0, 2)) for tls in ready}


def make_maxpressure_policy():
    holder = {}

    def policy(env, ready):
        if "mp" not in holder:                       # needs a running SUMO, so built lazily
            holder["mp"] = MaxPressureController(env.tls_ids)
        mp = holder["mp"]
        actions = {}
        for tls in ready:
            current = env.safety.state[tls]["phase"]
            other = [g for g in env.safety.green_phases[tls] if g != current][0]
            actions[tls] = 1 if mp.pressure(tls, other) > mp.pressure(tls, current) else 0
        return actions
    return policy


def baseline_row(path, controller, scenario, seed):
    if not os.path.exists(path):
        return None
    with open(path, newline="") as f:
        for row in csv.DictReader(f):
            if (row["controller"] == controller and row["scenario"] == scenario
                    and row["seed"] == str(seed) and str(row.get("grid") or 2) == "2"):
                return row
    return None


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--scenario", default="normal")
    p.add_argument("--seed", type=int, default=1)
    p.add_argument("--summary", default=os.path.join(ROOT, "results", "run_summary.csv"))
    args = p.parse_args()
    sc, sd = args.scenario, args.seed

    # 1. reset and observations
    env = TrafficEnv(sc, sd, until_empty=True)
    obs = env.reset()
    ok = (sorted(obs) == sorted(env.tls_ids)
          and all(o.shape == (STATE_SIZE,) for o in obs.values())
          and all(np.isfinite(o).all() and o.min() >= 0 and o.max() <= 1 for o in obs.values())
          and all(abs(o[16:18].sum() - 1) < 1e-6 for o in obs.values()))
    check("1. reset(): 4 observations, length 19, finite, in [0,1], one phase active", ok,
          f"first decision at t={env.steps} s")
    env.close()

    # 2. env + MaxPressure rule must equal the MaxPressure baseline
    env = TrafficEnv(sc, sd, until_empty=True, controller_name="max_pressure")
    row = run_episode(env, make_maxpressure_policy())
    base_row = baseline_row(args.summary, "max_pressure", sc, sd)
    if base_row is None:
        check("2. env + MaxPressure rule == MaxPressure baseline", False,
              f"no max_pressure/{sc}/seed {sd} row in {args.summary}")
    else:
        diffs = {k: (row[k], base_row[k]) for k in COMPARE if float(row[k]) != float(base_row[k])}
        check("2. env + MaxPressure rule == MaxPressure baseline (exact)", not diffs,
              f"wait {row['avg_waiting_time_s']} vs {base_row['avg_waiting_time_s']}, "
              f"travel {row['avg_travel_time_s']} vs {base_row['avg_travel_time_s']}"
              + (f"; differences: {diffs}" if diffs else ""))
    env.close()

    # 3. Fixed-Time-like behaviour
    fixed = baseline_row(args.summary, "fixed_time", sc, sd)
    env = TrafficEnv(sc, sd, until_empty=True, controller_name="switch_40s")
    row = run_episode(env, switch_after_40s)
    greens = env.safety.switch_elapsed
    ok = row["teleports"] == 0 and all(abs(g - 40) < 1e-6 for g in greens)
    detail = f"wait {row['avg_waiting_time_s']} s"
    if fixed:
        ratio = row["avg_waiting_time_s"] / float(fixed["avg_waiting_time_s"])
        ok = ok and 0.8 <= ratio <= 1.2
        detail += f" vs Fixed-Time {fixed['avg_waiting_time_s']} s (ratio {ratio:.2f}, accepted 0.8-1.2)"
    check("3a. switching every 40 s (Fixed-Time has 42 s) reproduces Fixed-Time", ok, detail)
    env.close()

    env = TrafficEnv(sc, sd, until_empty=True, controller_name="never_switch")
    row = run_episode(env, never_switch)
    greens = env.safety.switch_elapsed
    ok = row["teleports"] == 0 and all(abs(g - 60) < 1e-6 for g in greens)
    detail = f"every green forced to end at 60 s; wait {row['avg_waiting_time_s']} s"
    if fixed:
        detail += (f" vs Fixed-Time {fixed['avg_waiting_time_s']} s "
                   f"(ratio {row['avg_waiting_time_s'] / float(fixed['avg_waiting_time_s']):.2f}, "
                   f"higher because the 60 s green makes the cycle longer than 42 s)")
    check("3b. 'never switch' policy: greens end exactly at max green (60 s)", ok, detail)
    env.close()

    # 4. random policy: safe and reproducible
    rows, greens = [], []
    for _ in range(2):
        env = TrafficEnv(sc, sd, until_empty=True, controller_name="random")
        rows.append(run_episode(env, make_random_policy(0)))
        greens += env.safety.switch_elapsed
        env.close()
    check("4a. random policy: 0 teleports, all vehicles finished",
          rows[0]["teleports"] == 0 and rows[0]["vehicles_total"] == rows[1]["vehicles_total"] > 0)
    check("4b. every green lasts between 10 and 60 s", min(greens) >= 10 and max(greens) <= 60,
          f"min {min(greens):.0f} s, max {max(greens):.0f} s over {len(greens)} switches")
    check("4c. same seed + same actions -> identical results", rows[0] == rows[1])

    # 5. training mode
    env = TrafficEnv(sc, sd, until_empty=False, episode_length=3600)
    obs = env.reset()
    done, n_decisions, info = env.done, 0, {}
    rewards_ok = True
    while not done:
        obs, rewards, done, info = env.step(never_switch(env, list(env.ready)))
        n_decisions += len(rewards)
        rewards_ok = rewards_ok and all(np.isfinite(r) and r <= 0 for r in rewards.values())
    ok = done and info["time"] == 3600 and sorted(obs) == sorted(env.tls_ids) and rewards_ok
    check("5. training mode ends at 3600 s, returns all 4 intersections, rewards <= 0", ok,
          f"{n_decisions} decisions in total")
    env.close()

    # 6. flags
    refused = 0
    for flag in ("use_pred", "use_neighbor", "use_spill"):
        try:
            TrafficEnv(sc, sd, **{flag: True})
        except NotImplementedError:
            refused += 1
    check("6. use_pred / use_neighbor / use_spill are refused for now", refused == 3)

    print(f"\n{sum(results)}/{len(results)} checks passed")
    sys.exit(0 if all(results) else 1)


if __name__ == "__main__":
    main()
