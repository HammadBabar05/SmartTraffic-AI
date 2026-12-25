import argparse
import csv
import os
import numpy as np
from control.dqn_agent import DQNAgent
from control.env import TrafficEnv


def evaluate_on_val(env: TrafficEnv, agent: DQNAgent, scenarios, val_seeds) -> float:
    """Evaluate agent deterministically across scenarios x val_seeds. Returns mean total reward."""
    returns = []
    for sc in scenarios:
        for seed in val_seeds:
            obs = env.reset(scenario=sc, seed=seed)
            ep_reward = 0.0
            done = False
            while not done:
                actions = {
                    tls_id: agent.select_action(
                        np.asarray(state, dtype=np.float32).reshape(-1),
                        eval_mode=True,
                    )
                    for tls_id, state in obs.items()
                }
                obs, rewards, done, _info = env.step(actions)
                ep_reward += sum(float(r) for r in rewards.values())
            returns.append(ep_reward)
    return float(np.mean(returns)) if returns else float("-inf")


def main():
    parser = argparse.ArgumentParser(description="Train shared-parameter DQN on 2x2 SUMO network")
    parser.add_argument(
        "--scenarios",
        nargs="+",
        default=["normal", "morning_peak", "high", "low", "peak", "sudden_surge", "imbalance"],
    )
    parser.add_argument("--episodes", type=int, default=70)
    parser.add_argument("--seed-start", type=int, default=1)
    parser.add_argument("--num-seeds", type=int, default=20)
    parser.add_argument("--eval-every", type=int, default=10)
    parser.add_argument("--val-seeds", nargs="+", type=int, default=[21, 22, 23, 24, 25])
    parser.add_argument(
        "--val-scenarios",
        nargs="+",
        default=["peak", "sudden_surge"],
        help="Scenarios used during periodic validation checkpoint selection",
    )
    parser.add_argument("--grid", type=int, default=2)
    parser.add_argument("--use-pred", action="store_true")
    parser.add_argument("--use-neighbor", action="store_true")
    parser.add_argument("--use-spill", action="store_true")
    parser.add_argument("--lr", type=float, default=1e-3)
    parser.add_argument("--gamma", type=float, default=0.95)
    parser.add_argument("--batch-size", type=int, default=64)
    parser.add_argument("--hidden-dim", type=int, default=128)
    parser.add_argument("--target-update", type=int, default=500)
    parser.add_argument("--eps-start", type=float, default=1.0)
    parser.add_argument("--eps-end", type=float, default=0.05)
    parser.add_argument("--eps-decay", type=float, default=0.95)
    parser.add_argument("--save-dir", default="control/checkpoints")
    parser.add_argument("--tag", default="dqn_a")
    args = parser.parse_args()

    os.makedirs(args.save_dir, exist_ok=True)
    log_path = os.path.join(args.save_dir, f"{args.tag}_train_log.csv")
    val_log_path = os.path.join(args.save_dir, f"{args.tag}_val_log.csv")
    best_path = os.path.join(args.save_dir, f"{args.tag}_best.pth")
    final_path = os.path.join(args.save_dir, f"{args.tag}_final.pth")

    # Initialize env on first scenario/seed to infer state_dim dynamically
    init_sc = args.scenarios[0]
    env = TrafficEnv(
        scenario=init_sc,
        seed=args.seed_start,
        grid=args.grid,
        use_pred=args.use_pred,
        use_neighbor=args.use_neighbor,
        use_spill=args.use_spill,
    )
    obs = env.reset(scenario=init_sc, seed=args.seed_start)
    sample_obs = next(iter(obs.values()))
    state_dim = int(np.asarray(sample_obs).size)
    action_dim = 2  # 0 = keep green, 1 = switch

    agent = DQNAgent(
        state_dim=state_dim,
        action_dim=action_dim,
        hidden_dim=args.hidden_dim,
        lr=args.lr,
        gamma=args.gamma,
        batch_size=args.batch_size,
        eps_start=args.eps_start,
        eps_end=args.eps_end,
        eps_decay=args.eps_decay,
        target_update_freq=args.target_update,
    )
    print(
        f"[{args.tag}] state_dim={state_dim} | action_dim={action_dim} | device={agent.device} | "
        f"gamma={args.gamma} | target_update={args.target_update} | "
        f"scenarios={args.scenarios} | seeds={args.seed_start}..{args.seed_start + args.num_seeds - 1}"
    )

    best_val_return = float("-inf")
    with open(log_path, "w", newline="") as f, open(val_log_path, "w", newline="") as vf:
        writer = csv.writer(f)
        writer.writerow(["episode", "scenario", "seed", "total_reward", "avg_loss", "eps", "steps"])

        val_writer = csv.writer(vf)
        val_writer.writerow(["episode", "val_mean_reward", "val_scenarios", "val_seeds"])

        for ep in range(1, args.episodes + 1):
            sc = args.scenarios[(ep - 1) % len(args.scenarios)]
            seed = args.seed_start + ((ep - 1) % args.num_seeds)

            obs = env.reset(scenario=sc, seed=seed)
            pending = {}  # tls_id -> (prev_state, prev_action)
            ep_reward = 0.0
            losses = []
            steps = 0
            done = False

            while not done:
                actions = {}
                for tls_id, state in obs.items():
                    s_flat = np.asarray(state, dtype=np.float32).reshape(-1)
                    action = agent.select_action(s_flat)
                    actions[tls_id] = action
                    pending[tls_id] = (s_flat, action)

                next_obs, rewards, done, _info = env.step(actions)
                steps += 1

                for tls_id, r in rewards.items():
                    ep_reward += float(r)
                    if tls_id in pending:
                        prev_s, prev_a = pending.pop(tls_id)
                        if tls_id in next_obs:
                            ns_flat = np.asarray(next_obs[tls_id], dtype=np.float32).reshape(-1)
                            # 3600s cutoff is a time-limit truncation, not a terminal state
                            agent.store_transition(prev_s, prev_a, r, ns_flat, False)
                        elif done:
                            agent.store_transition(prev_s, prev_a, r, prev_s, False)

                    loss = agent.update()
                    if loss is not None:
                        losses.append(loss)

                obs = next_obs

            agent.decay_epsilon()
            avg_loss = float(np.mean(losses)) if losses else 0.0
            writer.writerow([ep, sc, seed, f"{ep_reward:.4f}", f"{avg_loss:.6f}", f"{agent.eps:.4f}", steps])
            f.flush()

            print(
                f"Ep {ep:03d}/{args.episodes:03d} [{sc:12s} s={seed:02d}] | "
                f"Reward: {ep_reward:10.2f} | Loss: {avg_loss:.4f} | "
                f"Eps: {agent.eps:.3f} | Steps: {steps}",
                flush=True,
            )

            if args.eval_every > 0 and (ep % args.eval_every == 0 or ep == args.episodes):
                val_score = evaluate_on_val(env, agent, args.val_scenarios, args.val_seeds)
                val_writer.writerow([ep, f"{val_score:.4f}", ";".join(args.val_scenarios), ";".join(map(str, args.val_seeds))])
                vf.flush()

                marker = ""
                if val_score > best_val_return:
                    best_val_return = val_score
                    agent.save(best_path)
                    marker = "  <-- new best (val)"

                print(
                    f"  [VAL @ Ep {ep:03d}] mean_reward={val_score:10.2f} "
                    f"on {args.val_scenarios} seeds={args.val_seeds}{marker}",
                    flush=True,
                )

    agent.save(final_path)
    print(f"\nDone. Best val mean reward: {best_val_return:.2f}")
    print(f"Saved best:    {best_path}")
    print(f"Saved final:   {final_path}")
    print(f"Saved log:     {log_path}")
    print(f"Saved val log: {val_log_path}")


if __name__ == "__main__":
    main()
