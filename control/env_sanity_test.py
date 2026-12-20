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
  6. use_pred is refused until Day 8
  7. state length depends only on the flags (19 / 23 / 27)
  8. geometry: neighbours and lane directions are correct, grid edges are zero-padded
  9. neighbour queues and downstream occupancy equal the values measured in SUMO
 10. the extra features do not change the simulation (same result as flags off)
 11. on a congested scenario the new features carry signal (not always 0)
"""

import argparse
import csv
import os
import sys

import numpy as np
import traci

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from control.env import DIRECTIONS, NEIGHBOUR_NORM, STATE_SIZE, TrafficEnv  # noqa: E402
from control import env as env_module  # noqa: E402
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

    # 6. use_pred is not available yet
    try:
        TrafficEnv(sc, sd, use_pred=True)
        refused = False
    except NotImplementedError:
        refused = True
    check("6. use_pred is refused for now (Day 8)", refused)

    # 7. state length depends only on the flags
    sizes = [TrafficEnv(sc, sd, **kw).state_size for kw in
             ({}, {"use_neighbor": True}, {"use_spill": True},
              {"use_neighbor": True, "use_spill": True})]
    check("7. state length is 19 / 23 / 23 / 27 for the flag combinations",
          sizes == [19, 23, 23, 27], f"got {sizes}")

    # 8 + 9. geometry and feature values, measured at a busy moment
    env = TrafficEnv(sc, sd, use_neighbor=True, use_spill=True, until_empty=True)
    obs = env.reset()
    done = env.done
    while not done and traci.simulation.getTime() < 400:
        obs, rewards, done, info = env.step(never_switch(env, list(env.ready)))
    expected = {"A0": {"N": "A1", "E": "B0", "S": None, "W": None},
                "A1": {"N": None, "E": "B1", "S": "A0", "W": None},
                "B0": {"N": "B1", "E": None, "S": None, "W": "A0"},
                "B1": {"N": None, "E": None, "S": "B0", "W": "A1"}}
    two_each = all(sorted(env.lane_dir[t].count(d) for d in DIRECTIONS) == [2, 2, 2, 2] for t in env.tls_ids)
    check("8. neighbours of A0, A1, B0, B1 are right, grid edges are None, 2 lanes per direction",
          env.neighbour == expected and two_each)

    ok, shown = True, ""
    for tls, o in obs.items():
        assert o.shape == (27,)
        nb_block, occ_block = o[19:23], o[23:27]
        for i, d in enumerate(DIRECTIONS):
            nb = expected[tls][d]
            if nb is None:
                ok = ok and nb_block[i] == 0.0                       # zero-padding
            else:
                q = sum(traci.lane.getLastStepHaltingNumber(l) for l in env.lanes[nb])
                ok = ok and abs(nb_block[i] - min(q / NEIGHBOUR_NORM, 1.0)) < 1e-6
        # outgoing roads of A0: north = A0A1, east = A0B0, south = A0bottom0, west = A0left0
        if tls == "A0":
            for i, edge in enumerate(["A0A1", "A0B0", "A0bottom0", "A0left0"]):
                occ = np.mean([traci.lane.getLastStepOccupancy(f"{edge}_{k}") for k in (0, 1)])
                ok = ok and abs(occ_block[i] - min(occ, 1.0)) < 1e-6
            shown = (f"t={int(traci.simulation.getTime())} s, A0 neighbour block "
                     f"{[round(float(v), 3) for v in nb_block]}, occupancy block "
                     f"{[round(float(v), 3) for v in occ_block]}")
    check("9. neighbour queues and downstream occupancy match SUMO; missing neighbours are 0", ok, shown)
    env.close()

    # 10. features must not change the simulation
    env = TrafficEnv(sc, sd, until_empty=True, controller_name="max_pressure",
                     use_neighbor=True, use_spill=True)
    row_on = run_episode(env, make_maxpressure_policy())
    env.close()
    env = TrafficEnv(sc, sd, until_empty=True, controller_name="max_pressure")
    row_off = run_episode(env, make_maxpressure_policy())
    env.close()
    check("10. flags on gives exactly the same run as flags off (features are read-only)",
          row_on == row_off, f"wait {row_on['avg_waiting_time_s']} vs {row_off['avg_waiting_time_s']}")

    # 11. congested scenario: the features must carry signal
    peak_routes = env_module.base.find_routes("peak", sd)
    if not os.path.exists(peak_routes):
        print(f"[SKIP] 11. needs {peak_routes} (python simulation/make_scenarios.py --scenario peak --seed {sd})")
    else:
        env = TrafficEnv("peak", sd, use_neighbor=True, use_spill=True, episode_length=1500)
        obs = env.reset()
        done, policy = env.done, make_maxpressure_policy()
        max_nb = max_occ = 0.0
        in_range = True
        while not done:
            obs, rewards, done, info = env.step(policy(env, list(env.ready)))
            for o in obs.values():
                max_nb, max_occ = max(max_nb, o[19:23].max()), max(max_occ, o[23:27].max())
                in_range = in_range and bool(np.isfinite(o).all() and o.min() >= 0 and o.max() <= 1)
        check("11. on 'peak' neighbour queues and occupancy become non-zero and stay in [0,1]",
              in_range and max_nb > 0.1 and max_occ > 0.1,
              f"largest neighbour value {max_nb:.2f}, largest occupancy {max_occ:.2f}")
        env.close()

    print(f"\n{sum(results)}/{len(results)} checks passed")
    sys.exit(0 if all(results) else 1)


if __name__ == "__main__":
    main()