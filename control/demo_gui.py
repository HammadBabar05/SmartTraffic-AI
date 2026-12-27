"""Live demo: watch a trained controller drive the signals in the SUMO window.

    python control/demo_gui.py                                   # DQN-A, sudden_surge, seed 101
    python control/demo_gui.py --controller dqn_c --scenario peak

DQN checkpoints are read from control/checkpoints/<controller>_best.pth.
This only shows a run; it writes nothing into results/.
"""
import argparse
import os
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from control.env import TrafficEnv  # noqa: E402

FLAGS = {
    "dqn_a": {},
    "dqn_b": {"use_pred": True},
    "dqn_c": {"use_pred": True, "use_neighbor": True},
    "dqn_d": {"use_pred": True, "use_neighbor": True, "use_spill": True},
}


def main():
    p = argparse.ArgumentParser(description="Show a controller in sumo-gui")
    p.add_argument("--controller", default="dqn_a", choices=[*FLAGS, "max_pressure"])
    p.add_argument("--scenario", default="sudden_surge")
    p.add_argument("--seed", type=int, default=101)
    p.add_argument("--checkpoint", help="default: control/checkpoints/<controller>_best.pth")
    p.add_argument("--no-gui", action="store_true", help="quick check without the window")
    args = p.parse_args()

    ckpt = args.checkpoint or os.path.join(ROOT, "control", "checkpoints", f"{args.controller}_best.pth")
    if args.controller != "max_pressure" and not os.path.exists(ckpt):
        sys.exit(f"Model not found: {ckpt} (download it from the team Drive)")

    route = os.path.join(ROOT, "simulation", "routes", f"{args.scenario}_seed{args.seed}.rou.xml")
    if not os.path.exists(route):
        subprocess.run([sys.executable, os.path.join(ROOT, "simulation", "make_scenarios.py"),
                        "--scenario", args.scenario, "--seed", str(args.seed)], check=True)

    env = TrafficEnv(args.scenario, args.seed, gui=not args.no_gui, until_empty=True,
                     **FLAGS.get(args.controller, {}))
    obs = env.reset()
    if args.controller == "max_pressure":
        from control.env_sanity_test import make_maxpressure_policy
        policy = make_maxpressure_policy()

        def act(o):
            return policy(env, list(env.ready))
    else:
        from control.dqn_agent import DQNAgent
        agent = DQNAgent(state_dim=len(next(iter(obs.values()))), action_dim=2)
        agent.load(ckpt)

        def act(o):
            return {t: agent.select_action(s, eval_mode=True) for t, s in o.items()}

    while not env.done:
        obs, _, _, _ = env.step(act(obs))
    r = env.summary()
    env.close()
    print(f"{args.controller} on {args.scenario} (seed {args.seed}): "
          f"average waiting {r['avg_waiting_time_s']} s, average travel {r['avg_travel_time_s']} s")


if __name__ == "__main__":
    main()
