"""
Sanity tests for evaluation/run_experiments.py (Day 7).

Run from the repo root (needs the route file normal_seed1 and a run_summary.csv with the
Fixed-Time row of normal, seed 1):
    python simulation/make_scenarios.py --scenario normal --seed 1
    python evaluation/experiments_sanity_test.py

A fake agent that always answers "keep" replaces the trained DQN (no torch needed), so
the whole path is tested: env -> run_summary row -> skipping -> decision log -> gate table.

Tests
  1. baseline through run_experiments == the Fixed-Time row in run_summary.csv (exact)
  2. DQN path: row == the same policy played directly in the env (exact), right columns
  3. a finished run is skipped when the command is repeated
  4. --decision-log writes the log of the run
  5. --label keeps another checkpoint apart (new row, own name)
  6. wrong usage is refused with a clear message (dqn_b, no checkpoint, missing routes)
  7. gate table: PASS, FAIL and "no verdict" cases
"""

import argparse
import contextlib
import csv
import io
import os
import shutil
import sys
import tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, "evaluation"))

import run_experiments as rx  # noqa: E402
from control.env import LOG_COLUMNS, TrafficEnv  # noqa: E402

COMPARE = ["vehicles_total", "throughput_3600s", "avg_travel_time_s", "avg_waiting_time_s",
           "avg_queue_per_step", "spillback_samples", "teleports", "sim_end_time_s"]
results = []


def check(name, ok, detail=""):
    results.append(ok)
    print(f"[{'PASS' if ok else 'FAIL'}] {name}" + (f"  ({detail})" if detail else ""))


def run_cli(argv):
    """Run main() like the command line; returns (exit code, printed text)."""
    out, code = io.StringIO(), 0
    with contextlib.redirect_stdout(out):
        try:
            rx.main(argv)
        except SystemExit as exit_:
            code = exit_.code if isinstance(exit_.code, int) else 1
    return code, out.getvalue()


def read_rows(path):
    with open(path, newline="") as f:
        return list(csv.DictReader(f))


def find(rows, controller, scenario, seed):
    for r in rows:
        if r["controller"] == controller and r["scenario"] == scenario and r["seed"] == str(seed):
            return r
    return None


class KeepAgent:
    """Stands in for a trained DQN: always action 0 (keep the green)."""
    def select_action(self, state, eval_mode=True):
        assert eval_mode and state.ndim == 1
        return 0


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--summary", default=os.path.join(ROOT, "results", "run_summary.csv"))
    args = p.parse_args()
    sc, sd = "normal", 1
    tmp = tempfile.mkdtemp(prefix="exp_test_")
    res_dir = os.path.join(tmp, "res")
    summary = os.path.join(res_dir, "run_summary.csv")
    ckpt = os.path.join(tmp, "model.pth")
    open(ckpt, "w").write("fake")
    rx.load_agent = lambda checkpoint, state_dim, hidden_dim: KeepAgent()
    common = ["--scenario", sc, "--seed", str(sd), "--results-dir", res_dir]

    # 1. baseline through run_experiments
    code, text = run_cli(["--controller", "fixed_time", *common])
    ref = find(read_rows(args.summary), "fixed_time", sc, sd) if os.path.exists(args.summary) else None
    row = find(read_rows(summary), "fixed_time", sc, sd) if os.path.exists(summary) else None
    if ref is None or row is None:
        check("1. baseline via run_experiments == Fixed-Time row in run_summary.csv", False,
              f"exit {code}; reference row found: {ref is not None}\n{text}")
    else:
        diffs = {k: (row[k], ref[k]) for k in COMPARE if float(row[k]) != float(ref[k])}
        check("1. baseline via run_experiments == Fixed-Time row in run_summary.csv (exact)",
              code == 0 and not diffs, f"wait {row['avg_waiting_time_s']} vs {ref['avg_waiting_time_s']}"
              + (f"; differences {diffs}" if diffs else ""))

    # 2. DQN path (fake agent) == the same policy played directly in the env
    code, text = run_cli(["--controller", "dqn_a", "--checkpoint", ckpt, *common])
    rows = read_rows(summary)
    dqn_row = find(rows, "dqn_a", sc, sd)
    env = TrafficEnv(sc, sd, until_empty=True, controller_name="dqn_a")
    obs = env.reset()
    done = env.done
    while not done:
        obs, _r, done, _i = env.step({tls: 0 for tls in env.ready})
    direct = env.summary()
    env.close()
    ok = (code == 0 and dqn_row is not None
          and all(float(dqn_row[k]) == float(direct[k]) for k in COMPARE)
          and list(rows[0].keys()) == rx.fixedtime.FIELDS)
    check("2. DQN path: row equals the same policy played in the env, columns as in the baselines", ok,
          f"wait {dqn_row['avg_waiting_time_s'] if dqn_row else '-'} vs {direct['avg_waiting_time_s']}")

    # 3. skipping
    code, text = run_cli(["--controller", "dqn_a", "--checkpoint", ckpt, *common])
    check("3. repeating the command skips the finished run, no duplicate row",
          code == 0 and "0 run(s) to do, 1 already" in text and len(read_rows(summary)) == 2,
          text.strip().splitlines()[0] if text.strip() else "")

    # 4. decision log + 5. label (one run: new label with --decision-log)
    code, text = run_cli(["--controller", "dqn_a", "--checkpoint", ckpt, "--label", "dqn_a_ep60",
                          "--decision-log", *common])
    log = os.path.join(res_dir, "decisions", f"dqn_a_ep60_{sc}_seed{sd}.csv")
    log_rows = read_rows(log) if os.path.exists(log) else []
    check("4. --decision-log writes the log of the run (9 columns, one row per decision)",
          code == 0 and len(log_rows) > 0 and list(log_rows[0].keys()) == LOG_COLUMNS,
          f"{len(log_rows)} rows")
    rows = read_rows(summary)
    check("5. --label gives a separate row with its own name",
          find(rows, "dqn_a_ep60", sc, sd) is not None and find(rows, "dqn_a", sc, sd) is not None
          and len(rows) == 3)

    # 6. wrong usage
    c1, t1 = run_cli(["--controller", "dqn_b", "--checkpoint", ckpt, *common])
    c2, t2 = run_cli(["--controller", "dqn_a", *common])
    c3, t3 = run_cli(["--controller", "fixed_time", "--scenario", sc, "--seed", "9999", "--results-dir", res_dir])
    c4, t4 = run_cli(["--controller", "fixed_time", "--checkpoint", ckpt, *common])
    check("6. dqn_b (needs use_pred), missing checkpoint, missing routes and a misplaced --checkpoint are refused",
          (c1, c2, c3, c4) == (2, 2, 2, 2) and "use_pred" in t1 and "--checkpoint" in t2
          and "route file" in t3 and "only for dqn" in t4)

    # 7. gate table on made-up rows
    def gate_text(case, dqn_peak, dqn_surge, seeds):
        d = os.path.join(tmp, f"gate_{case}")
        os.makedirs(d)
        with open(os.path.join(d, "run_summary.csv"), "w", newline="") as f:
            w = csv.DictWriter(f, fieldnames=rx.fixedtime.FIELDS)
            w.writeheader()
            for s in seeds:
                for scen, fixed, mp, dqn in (("peak", 40, 20, dqn_peak), ("sudden_surge", 27, 12, dqn_surge)):
                    for name, wait in (("fixed_time", fixed), ("max_pressure", mp), ("dqn_a", dqn)):
                        w.writerow({"controller": name, "scenario": scen, "grid": 2, "seed": s,
                                    "vehicles_total": 1, "throughput_3600s": 1, "avg_travel_time_s": 1,
                                    "avg_waiting_time_s": wait, "avg_queue_per_step": 1,
                                    "spillback_samples": 0, "teleports": 0, "sim_end_time_s": 1})
        rx.batch.SUMMARY_CSV = os.path.join(d, "run_summary.csv")
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            rx.gate_report("dqn_a", ["peak", "sudden_surge"], set(seeds), 2)
        return out.getvalue()

    t_pass = gate_text("pass", 30, 20, range(21, 26))
    t_fail = gate_text("fail", 30, 28, range(21, 26))
    t_none = gate_text("none", 30, 20, range(101, 106))
    check("7. gate table: PASS when below Fixed-Time on both scenarios, FAIL when not, no verdict on other seeds",
          "PASS" in t_pass and "FAIL" in t_fail and "Gate verdict needs" in t_none
          and "PASS" not in t_none and "FAIL" not in t_none)

    shutil.rmtree(tmp, ignore_errors=True)
    print(f"\n{sum(results)}/{len(results)} checks passed")
    sys.exit(0 if all(results) else 1)


if __name__ == "__main__":
    main()
