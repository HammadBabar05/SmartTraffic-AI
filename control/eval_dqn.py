import argparse
import os
import numpy as np
import traci
from control.dqn_agent import DQNAgent
from control.env import TrafficEnv
from control.max_pressure import MaxPressureController


def _mean_lane_wait() -> float:
    lanes = traci.lane.getIDList()
    if not lanes:
        return 0.0
    return float(sum(traci.lane.getWaitingTime(l) for l in lanes))


def run_episode_dqn(env: TrafficEnv, agent: DQNAgent, scenario: str, seed: int):
    obs = env.reset(scenario=scenario, seed=seed)
    ep_reward = 0.0
    waits = []
    done = False
    while not done:
        actions = {
            tls_id: agent.select_action(np.asarray(state, dtype=np.float32).reshape(-1), eval_mode=True)
            for tls_id, state in obs.items()
        }
        obs, rewards, done, _info = env.step(actions)
        ep_reward += sum(float(r) for r in rewards.values())
        if not done: waits.append(_mean_lane_wait())
    return ep_reward, float(np.mean(waits)) if waits else 0.0


def run_episode_max_pressure(env: TrafficEnv, scenario: str, seed: int):
    obs = env.reset(scenario=scenario, seed=seed)
    tls_ids = sorted(env.tls_ids) if hasattr(env, "tls_ids") else sorted(traci.trafficlight.getIDList())
    mp = MaxPressureController(tls_ids=tls_ids)
    ep_reward = 0.0
    waits = []
    done = False
    while not done:
        actions = {}
        for tls_id in obs.keys():
            cur_phase = traci.trafficlight.getPhase(tls_id)
            if cur_phase in (0, 2):
                other_phase = 2 if cur_phase == 0 else 0
                p_cur = mp.pressure(tls_id, cur_phase)
                p_other = mp.pressure(tls_id, other_phase)
                actions[tls_id] = 1 if p_other > p_cur else 0
            else:
                actions[tls_id] = 0
        obs, rewards, done, _info = env.step(actions)
        ep_reward += sum(float(r) for r in rewards.values())
        if not done: waits.append(_mean_lane_wait())
    return ep_reward, float(np.mean(waits)) if waits else 0.0


def main():
    parser = argparse.ArgumentParser(description="Benchmark DQN checkpoints vs Max Pressure (reward & avg wait)")
    parser.add_argument("--scenarios", nargs="+", default=["peak", "sudden_surge", "normal", "morning_peak", "high"])
    parser.add_argument("--seeds", nargs="+", type=int, default=[21, 22, 23, 24, 25])
    parser.add_argument(
        "--ckpts",
        nargs="+",
        default=["control/checkpoints/dqn_a_best.pth", "control/checkpoints/dqn_a_final.pth"],
    )
    parser.add_argument("--grid", type=int, default=2)
    args = parser.parse_args()

    env = TrafficEnv(scenario=args.scenarios[0], seed=args.seeds[0], grid=args.grid)
    obs = env.reset(scenario=args.scenarios[0], seed=args.seeds[0])
    state_dim = int(np.asarray(next(iter(obs.values()))).size)

    print(f"Benchmarking on scenarios={args.scenarios} | seeds={args.seeds} | state_dim={state_dim}\n")

    results_r, results_w = {"MaxPressure": {}}, {"MaxPressure": {}}
    for sc in args.scenarios:
        pairs = [run_episode_max_pressure(env, sc, s) for s in args.seeds]
        rs, ws = [p[0] for p in pairs], [p[1] for p in pairs]
        results_r["MaxPressure"][sc] = float(np.mean(rs))
        results_w["MaxPressure"][sc] = float(np.mean(ws))
        print(f"[MaxPressure] {sc:12s} | reward={np.mean(rs):9.2f} | avg_wait={np.mean(ws):7.2f}s", flush=True)

    for ckpt in args.ckpts:
        if not os.path.exists(ckpt):
            print(f"[SKIP] Missing checkpoint: {ckpt}")
            continue
        name = os.path.basename(ckpt).replace(".pth", "")
        agent = DQNAgent(state_dim=state_dim, action_dim=2)
        agent.load(ckpt)
        results_r[name], results_w[name] = {}, {}
        print()
        for sc in args.scenarios:
            pairs = [run_episode_dqn(env, agent, sc, s) for s in args.seeds]
            rs, ws = [p[0] for p in pairs], [p[1] for p in pairs]
            results_r[name][sc] = float(np.mean(rs))
            results_w[name][sc] = float(np.mean(ws))
            print(f"[{name:11s}] {sc:12s} | reward={np.mean(rs):9.2f} | avg_wait={np.mean(ws):7.2f}s", flush=True)

    print("\n=== Mean Total Reward (higher is better) ===")
    header = f"{'Controller':14s}" + "".join(f" | {sc:>12s}" for sc in args.scenarios) + " |      Overall"
    print(header)
    print("-" * len(header))
    for name, sc_map in results_r.items():
        vals = [sc_map[sc] for sc in args.scenarios]
        print(f"{name:14s}" + "".join(f" | {v:12.2f}" for v in vals) + f" | {np.mean(vals):12.2f}")

    print("\n=== Mean Waiting Time per Step (lower is better) ===")
    print(header)
    print("-" * len(header))
    for name, sc_map in results_w.items():
        vals = [sc_map[sc] for sc in args.scenarios]
        print(f"{name:14s}" + "".join(f" | {v:11.2f}s" for v in vals) + f" | {np.mean(vals):11.2f}s")


if __name__ == "__main__":
    main()

