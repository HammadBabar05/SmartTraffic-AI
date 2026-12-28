"""Extra baseline: every signal switches as soon as it may (10 s green), no AI.

    python evaluation/run_fixed_cycle.py

Runs the seven scenarios on test seeds 101-105 through the same environment and
safety layer as DQN, and writes results/fixed_cycle_10s.csv. It shows how much
of the gain over Fixed-Time (42 s green) comes from a short cycle alone.
Runs already in the file are skipped.
"""
import csv
import os
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from control.env import TrafficEnv  # noqa: E402

SCENARIOS = ["low", "normal", "high", "peak", "morning_peak", "sudden_surge", "imbalance"]
SEEDS = range(101, 106)
OUT = os.path.join(ROOT, "results", "fixed_cycle_10s.csv")
FIELDS = ["scenario", "seed", "avg_waiting_time_s", "avg_travel_time_s", "teleports"]


def main():
    rows = []
    if os.path.exists(OUT):
        with open(OUT, newline="") as f:
            rows = list(csv.DictReader(f))
    done = {(r["scenario"], int(r["seed"])) for r in rows}
    for scenario in SCENARIOS:
        for seed in SEEDS:
            if (scenario, seed) in done:
                continue
            route = os.path.join(ROOT, "simulation", "routes", f"{scenario}_seed{seed}.rou.xml")
            if not os.path.exists(route):
                subprocess.run([sys.executable, os.path.join(ROOT, "simulation", "make_scenarios.py"),
                                "--scenario", scenario, "--seed", str(seed)], check=True)
            env = TrafficEnv(scenario, seed, until_empty=True)
            env.reset()
            while not env.done:
                env.step({tls: 1 for tls in env.ready})
            summary = env.summary()
            env.close()
            rows.append({k: summary[k] for k in FIELDS})
            with open(OUT, "w", newline="") as f:
                w = csv.DictWriter(f, FIELDS)
                w.writeheader()
                w.writerows(rows)
    wait = sum(float(r["avg_waiting_time_s"]) for r in rows) / len(rows)
    travel = sum(float(r["avg_travel_time_s"]) for r in rows) / len(rows)
    print(f"{len(rows)} runs: average waiting {wait:.2f} s, average travel {travel:.2f} s")


if __name__ == "__main__":
    main()
