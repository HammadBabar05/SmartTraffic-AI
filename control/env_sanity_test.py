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
  6. use_pred: lane history and GRU prediction equal the offline pipeline on the traffic CSV
  7. state length depends only on the flags (19 / 27 / 23 / 23 / 35)
  8. geometry: neighbours and lane directions are correct, grid edges are zero-padded
  9. neighbour queues and downstream occupancy equal the values measured in SUMO
 10. the extra features do not change the simulation (same result as flags off)
 11. on a congested scenario the new features carry signal (not always 0)
 12. decision log: right columns, values equal what SUMO shows at the decision, explain.py can read it
 13. decision log of variant A leaves the neighbour and downstream columns empty
 14. writing the log does not change the run; one row per decision
"""

import argparse
import csv
import glob
import os
import shutil
import subprocess
import sys
import tempfile

import numpy as np
import pandas as pd
import traci

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from analysis.explain import explain_log, parse_dirs  # noqa: E402
from control.env import DIRECTIONS, LOG_COLUMNS, NEIGHBOUR_NORM, STATE_SIZE, TrafficEnv  # noqa: E402
from control import env as env_module  # noqa: E402
from prediction.dataset import load_traffic_csv  # noqa: E402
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

    # 6. use_pred: the env must feed the GRU exactly what it was trained on
    tmp = tempfile.mkdtemp(prefix="envpred_")
    subprocess.run([sys.executable, os.path.join(ROOT, "evaluation", "run_maxpressure.py"),
                    "--scenario", sc, "--seed", str(sd), "--results-dir", tmp],
                   check=True, capture_output=True)
    traffic = glob.glob(os.path.join(tmp, "traffic_data_*.csv"))[0]
    tensor, order = load_traffic_csv(traffic)              # (samples, 32, 4), alphabetical lanes
    env = TrafficEnv(sc, sd, use_pred=True, until_empty=True)
    obs, policy = env.reset(), make_maxpressure_policy()
    done, compared, same = env.done, 0, order == env.pred_lanes
    while not done and traci.simulation.getTime() < 900:
        n = int(traci.simulation.getTime()) // 10          # samples taken so far
        window = tensor[max(n - 12, 0):n]
        window = np.concatenate([np.repeat(window[:1], 12 - len(window), axis=0), window])
        offline = dict(zip(order, np.maximum(env.predictor.predict(window), 0.0)))
        same = same and np.allclose(np.array(env.history, dtype=np.float32), tensor[max(n - 12, 0):n])
        for tls, o in obs.items():
            expect = np.clip([offline[l] / 25.0 for l in env.lanes[tls]], 0, 1)
            same = same and o.shape == (27,) and np.allclose(o[19:27], expect, atol=1e-5)
            compared += 1
        obs, rewards, done, info = env.step(policy(env, list(env.ready)))
    check("6. use_pred: history and predictions equal the offline CSV pipeline (lane order right)",
          same and compared > 0, f"{compared} observations compared")
    env.close()
    shutil.rmtree(tmp, ignore_errors=True)

    # 7. state length depends only on the flags
    sizes = [TrafficEnv(sc, sd, **kw).state_size for kw in
             ({}, {"use_pred": True}, {"use_neighbor": True}, {"use_spill": True},
              {"use_pred": True, "use_neighbor": True, "use_spill": True})]
    check("7. state length is 19 / 27 / 23 / 23 / 35 for the flag combinations",
          sizes == [19, 27, 23, 23, 35], f"got {sizes}")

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

    # 12 - 14. decision log
    tmpdir = tempfile.mkdtemp(prefix="envlog_")
    log_path = os.path.join(tmpdir, "decision_log.csv")
    env = TrafficEnv(sc, sd, use_neighbor=True, use_spill=True, episode_length=600,
                     decision_log=log_path)
    env.reset()
    done, policy, expected_rows = env.done, make_maxpressure_policy(), []
    while not done:
        ready = list(env.ready)
        actions = policy(env, ready)
        for tls in ready:                       # measured independently, before the action
            halting = [traci.lane.getLastStepHaltingNumber(l) for l in env.lanes[tls]]
            q = {d: sum(h for h, ld in zip(halting, env.lane_dir[tls]) if ld == d) for d in DIRECTIONS}
            expected_rows.append((tls, q, actions[tls], env.safety.state[tls]["phase"]))
        obs, rewards, done, info = env.step(actions)
    env.close()
    df = pd.read_csv(log_path)
    ok = list(df.columns) == LOG_COLUMNS and len(df) == len(expected_rows) > 0
    if ok:
        for (tls, q, action, phase), row in zip(expected_rows, df.itertuples()):
            ok = ok and (row.intersection_id == tls and row.action == action and row.phase_before == phase
                         and row.phase_after == phase + action and phase in (0, 2)
                         and parse_dirs(row.queues) == q)
    nb_keys_ok = all(sorted(parse_dirs(r.neighbour_queues)) ==
                     sorted(d for d, n in expected[r.intersection_id].items() if n is not None)
                     for r in df.itertuples())
    occ_ok = all(sorted(parse_dirs(r.downstream_occupancy)) == sorted(DIRECTIONS)
                 and all(0 <= v <= 1 for v in parse_dirs(r.downstream_occupancy).values())
                 for r in df.itertuples())
    check("12a. log has the 9 columns, one row per decision, queues/phases equal SUMO at decision time",
          ok, f"{len(df)} decisions in 600 s")
    check("12b. neighbour_queues leaves out grid edges, downstream_occupancy has all 4 roads, predicted_demand empty",
          nb_keys_ok and occ_ok and df["predicted_demand"].isna().all())
    explained = explain_log(df)
    switched = explained[(explained["action"] == 1) & (explained["time"] >= 300)]
    sample = (switched.iloc[0] if len(switched) else explained.iloc[-1])
    check("12c. analysis/explain.py turns every row into a sentence",
          not explained["explanation"].str.startswith("No logged values").any(),
          f"t={sample['time']} {sample['intersection_id']}: {sample['explanation']}")

    log_a = os.path.join(tmpdir, "variant_a.csv")
    env = TrafficEnv(sc, sd, episode_length=200, decision_log=log_a)
    run_episode(env, never_switch)
    env.close()
    a = pd.read_csv(log_a)
    check("13. variant A log: neighbour and downstream columns are empty, queues are filled",
          len(a) > 0 and a["neighbour_queues"].isna().all() and a["downstream_occupancy"].isna().all()
          and a["queues"].notna().all())

    log_full = os.path.join(tmpdir, "full_log.csv")
    counter = {"n": 0}
    base_policy = make_maxpressure_policy()

    def counting(env_, ready):
        counter["n"] += len(ready)
        return base_policy(env_, ready)

    env = TrafficEnv(sc, sd, until_empty=True, controller_name="max_pressure",
                     use_neighbor=True, use_spill=True, decision_log=log_full)
    row_logged = run_episode(env, counting)
    env.close()
    full = pd.read_csv(log_full)
    check("14. full run with decision log == run without it; one row per decision",
          row_logged == row_off and len(full) == counter["n"],
          f"{len(full)} rows, wait {row_logged['avg_waiting_time_s']} s")
    shutil.rmtree(tmpdir, ignore_errors=True)

    print(f"\n{sum(results)}/{len(results)} checks passed")
    sys.exit(0 if all(results) else 1)


if __name__ == "__main__":
    main()