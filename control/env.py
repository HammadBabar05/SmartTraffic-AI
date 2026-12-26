"""
TrafficEnv v1: reinforcement-learning environment for the 2x2 SUMO grid.

Interface (ROADMAP section 9)
-----------------------------
    env = TrafficEnv(scenario, seed, grid=2, use_pred=False,
                     use_neighbor=False, use_spill=False)
    obs = env.reset()                       # dict {tls_id: np.ndarray(19)}
    obs, rewards, done, info = env.step(actions)   # actions: dict {tls_id: 0 or 1}
    row = env.summary()                     # run_summary.csv row, after done

Variants (the flags only append features, they never change the ones before):
  flags off                    variant A, state length 19
  use_neighbor=True            + 4 neighbour queues            (variant C part)
  use_spill=True               + 4 downstream occupancies      (variant D part)
  use_pred=True                + 8 predicted vehicle counts (variant B part)
The state length depends only on the flags, never on the grid size.

Decision timing (same as MaxPressure, so the comparison is fair)
----------------------------------------------------------------
Every intersection decides at 10, 20, ... 60 s after its own green started.
Intersections therefore do not decide at the same moment. `reset()` and
`step()` return the observation, and later the reward, only for the
intersections that are ready to decide now (`info["ready"]`). `step()` needs
exactly one action for each of them. At the end of the episode (`done`) all
four intersections are returned once.

Safety layer (independent of the learning algorithm)
----------------------------------------------------
  - a green phase is never changed before 10 s (min green)
  - at 60 s the phase is switched automatically (max green); the agent is not asked
  - every switch passes through the yellow phase of the SUMO program
Action 0 = keep the current green, 1 = switch to the other green.

State per intersection (variant A), length 19
---------------------------------------------
  index  0-7   vehicle count of incoming lane 0..7   / 25  (capped at 1)
  index  8-15  queue (halting vehicles) of lane 0..7 / 25  (capped at 1)
  index 16-17  current green phase, one-hot: [North-South, East-West]
               (all zeros while the light is yellow; only at the end of an episode)
  index 18     elapsed green time / 60 s
The 8 lanes are the controlled lanes of the intersection, in the order
returned by SUMO (same order as the `approach` column of the traffic CSV).
Extra blocks, appended in this fixed order when their flag is on
(directions are always in the order N, E, S, W, found from the network geometry):
  [use_pred]          8 predicted vehicle counts (mean of the next 60 s), one per incoming
                      lane, same lane order as index 0-7, / 25 (capped to 0-1).
                      The GRU (prediction/gru_v1.pth) sees the last 12 samples, one every
                      10 s, of all 32 lanes in ALPHABETICAL lane order (the order it was
                      trained with). During the first 120 s the oldest sample is repeated.
  [use_neighbor]      4 values: total queue (halting vehicles on all 8 incoming
                      lanes) of the neighbouring intersection in direction N, E, S, W,
                      divided by 100 and capped at 1. No neighbour (grid edge) -> 0.
  [use_spill]         4 values: occupancy (0-1, fraction of the road length covered
                      by vehicles) of the outgoing road in direction N, E, S, W,
                      mean of its 2 lanes. Roads that leave the network are real
                      roads and are measured too, they are simply almost always empty.
With use_neighbor and use_spill on, the length is 19 + 4 + 4 = 27.
use_spill also adds the spillback penalty to the reward (variant D, see Reward).

Reward (per intersection, per decision interval)
------------------------------------------------
    reward = -mean over the seconds of the interval of
             (alpha * queue + beta * waiting_time)
over the intersection's incoming lanes, with alpha = 1.0 and beta = 0.05.
With use_spill, SPILL_PENALTY (lambda = 5.0) is added inside the brackets for every
second and every outgoing internal lane (towards another intersection) whose
occupancy is >= 0.3, the same threshold as the spillback_samples metric.
`queue` and `waiting_time` are defined exactly as in the traffic CSV
(halting vehicles; sum of the current waiting times of the vehicles on the lanes).

Episode end
-----------
  until_empty=False (training):   done at `episode_length` seconds (default 3600)
  until_empty=True  (evaluation): done when the network is empty (cap 7200 s),
                                  like the baseline runners, so `summary()` is
                                  comparable with Fixed-Time and MaxPressure.

Decision log (ROADMAP 7.6)
--------------------------
TrafficEnv(..., decision_log="results/decision_log.csv") writes one row for every
decision the agent takes (forced max-green switches are not decisions and are not
logged). The file is rewritten at every reset(). Columns, read by
analysis/explain.py and the dashboard Decisions page:
    time, intersection_id, phase_before, action, phase_after,
    queues, predicted_demand, neighbour_queues, downstream_occupancy
phase_before / phase_after are SUMO phase numbers (0 = North-South green, 2 = East-West
green); a switch ends in the yellow phase, so phase_after = phase_before + 1.
The four value columns use the compact form "N:6;E:14;S:5;W:9":
  queues                halting vehicles on the road coming from N, E, S, W (2 lanes added)
  neighbour_queues      raw total queue of the neighbouring intersection; a direction
                        without neighbour is left out. Filled only with use_neighbor.
  downstream_occupancy  occupancy (0-1) of the outgoing road. Filled only with use_spill.
  predicted_demand      predicted vehicles on the road coming from N, E, S, W. Filled only with use_pred.
Only values the agent could see are logged, so variant A has empty neighbour and
downstream columns. Values are those at the moment of the decision, before the action.

One environment per Python process (TraCI keeps one global connection).
"""

import csv
import os
import shutil
import sys
import tempfile

import numpy as np
import sumolib
import traci

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
for _p in (ROOT, os.path.join(ROOT, "evaluation")):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import run_fixedtime as base  # noqa: E402  (paths, helpers and run_summary fields)

LANES_PER_TLS = 8
STATE_SIZE = 2 * LANES_PER_TLS + 2 + 1    # counts + queues + phase one-hot + elapsed
LANE_NORM = 25.0                          # ~ vehicles that fit on a 200 m lane
NEIGHBOUR_NORM = 100.0                    # a neighbour's total queue is divided by this
SPILL_PENALTY = 5.0                       # lambda: reward penalty per spilled outgoing lane (variant D)
HISTORY_STEPS = 12                        # GRU input: 12 samples, one every base.LOG_INTERVAL s
_PREDICTOR = None                         # loaded once, on first use_pred environment


def _load_predictor():
    """The trained GRU. torch is only imported when use_pred is on."""
    global _PREDICTOR
    if _PREDICTOR is None:
        from prediction.inference import TrafficPredictor
        ckpt = os.path.join(ROOT, "prediction", "gru_v1.pth")
        if not os.path.exists(ckpt):
            raise FileNotFoundError(f"use_pred needs {ckpt} (download it from the team Drive)")
        _PREDICTOR = TrafficPredictor(
            ckpt_path=ckpt, norm_path=os.path.join(ROOT, "prediction", "normalizer.npz"),
            device="cpu")
    return _PREDICTOR
DIRECTIONS = ("N", "E", "S", "W")
LOG_COLUMNS = ["time", "intersection_id", "phase_before", "action", "phase_after",
               "queues", "predicted_demand", "neighbour_queues", "downstream_occupancy"]
_NET_CACHE = {}


def _compact(values):
    """{'N': 6, 'E': 14} -> 'N:6;E:14' (the order N, E, S, W is kept)."""
    return ";".join(f"{d}:{values[d]:g}" for d in DIRECTIONS if d in values)


def _direction(dx, dy):
    """Direction of a point at offset (dx, dy) from an intersection (y points north)."""
    if abs(dy) >= abs(dx):
        return "N" if dy > 0 else "S"
    return "E" if dx > 0 else "W"


def read_geometry(tls_ids):
    """
    From the network file: for every intersection
      in_dir[tls][lane]        direction the lane comes from
      neighbour[tls][d]        neighbouring intersection in direction d, or None at the grid edge
      out_lanes[tls][d]        lanes of the road that leaves the intersection towards d
    """
    net = _NET_CACHE.get(base.NET)
    if net is None:
        net = _NET_CACHE[base.NET] = sumolib.net.readNet(base.NET)
    in_dir, neighbour, out_lanes = {}, {}, {}
    for tls in tls_ids:
        node = net.getNode(tls)
        x, y = node.getCoord()
        in_dir[tls], neighbour[tls], out_lanes[tls] = {}, {d: None for d in DIRECTIONS}, {}
        for edge in node.getIncoming():
            fx, fy = edge.getFromNode().getCoord()
            d = _direction(fx - x, fy - y)
            for lane in edge.getLanes():
                in_dir[tls][lane.getID()] = d
            if edge.getFromNode().getID() in tls_ids:
                neighbour[tls][d] = edge.getFromNode().getID()
        for edge in node.getOutgoing():
            tx, ty = edge.getToNode().getCoord()
            out_lanes[tls][_direction(tx - x, ty - y)] = [l.getID() for l in edge.getLanes()]
        if sorted(set(in_dir[tls].values())) != sorted(DIRECTIONS) or sorted(out_lanes[tls]) != sorted(DIRECTIONS):
            raise RuntimeError(f"{tls}: expected incoming and outgoing roads in all 4 directions")
    return in_dir, neighbour, out_lanes


class SafetyLayer:
    """
    Min green, max green, yellow and the 10-s decision clock.
    Same rules as control/max_pressure.py, but the keep/switch choice comes
    from the caller instead of from pressure.
    """

    def __init__(self, tls_ids, min_green=10, max_green=60, decision_interval=10):
        self.tls_ids = list(tls_ids)
        self.min_green = min_green
        self.max_green = max_green
        self.decision_interval = decision_interval
        self.green_phases = {}
        self.state = {}               # tls -> {"phase": green index or None, "start": s}
        self.switch_elapsed = []      # green time at every switch (used by the tests)
        self.forced_switches = 0

        for tls in self.tls_ids:
            phases = traci.trafficlight.getAllProgramLogics(tls)[0].phases
            greens = [
                i for i, p in enumerate(phases)
                if "y" not in p.state.lower() and any(c in "Gg" for c in p.state)
            ]
            if len(greens) != 2:
                raise RuntimeError(f"{tls}: expected 2 green phases, found {len(greens)}")
            for g in greens:
                if "y" not in phases[(g + 1) % len(phases)].state.lower():
                    raise RuntimeError(f"{tls}: phase {g + 1} is not a yellow phase")
            self.green_phases[tls] = greens
            self.state[tls] = {"phase": None, "start": 0.0}

    def elapsed(self, tls, now):
        st = self.state[tls]
        return 0.0 if st["phase"] is None else now - st["start"]

    def switch(self, tls):
        """Go to the yellow phase that follows the current green."""
        now = traci.simulation.getTime()
        self.switch_elapsed.append(now - self.state[tls]["start"])
        traci.trafficlight.setPhase(tls, self.state[tls]["phase"] + 1)

    def update(self, now):
        """Call once after every simulation step. Returns the intersections that must decide."""
        ready = []
        for tls in self.tls_ids:
            st = self.state[tls]
            phase = traci.trafficlight.getPhase(tls)

            if phase not in self.green_phases[tls]:      # yellow: SUMO continues by itself
                st["phase"] = None
                continue
            if phase != st["phase"]:                     # a new green has just started
                st["phase"] = phase
                st["start"] = now
                traci.trafficlight.setPhaseDuration(tls, 10000)   # hold until we switch

            elapsed = now - st["start"]
            if elapsed < self.min_green or elapsed % self.decision_interval != 0:
                continue
            if elapsed >= self.max_green:                # forced switch, agent not asked
                self.switch(tls)
                self.forced_switches += 1
            else:
                ready.append(tls)
        return ready


class TrafficEnv:
    def __init__(self, scenario, seed, grid=2, use_pred=False, use_neighbor=False,
                 use_spill=False, episode_length=3600, until_empty=False,
                 alpha=1.0, beta=0.05, gui=False, controller_name="env",
                 decision_log=None):
        if grid != 2:
            raise NotImplementedError("the 3x3 network is added on Day 6")
        self.scenario = scenario
        self.seed = seed
        self.grid = grid
        self.episode_length = episode_length
        self.until_empty = until_empty
        self.alpha = alpha
        self.beta = beta
        self.gui = gui
        self.controller_name = controller_name
        self.tls_ids = list(base.INNER_TLS)
        self.use_pred = bool(use_pred)
        self.predictor = _load_predictor() if self.use_pred else None
        self.use_neighbor = bool(use_neighbor)
        self.use_spill = bool(use_spill)
        self.state_size = STATE_SIZE + LANES_PER_TLS * self.use_pred + 4 * self.use_neighbor + 4 * self.use_spill
        self.decision_log = decision_log
        self._log_file = None
        self._log_writer = None
        self._running = False
        self._tmp = None
        self._summary = None
        self.ready = []
        self.done = False

    # ------------------------------------------------------------------ API
    def reset(self, scenario=None, seed=None):
        """Start a new episode (optionally another scenario or seed) and return the first observations."""
        self.close()
        if scenario is not None:
            self.scenario = scenario
        if seed is not None:
            self.seed = seed

        routes = base.find_routes(self.scenario, self.seed)
        if not os.path.exists(routes):
            raise FileNotFoundError(
                f"Route file not found: {routes}\n"
                f"Create it with: python simulation/make_scenarios.py "
                f"--scenario {self.scenario} --seed {self.seed}")

        self._tmp = tempfile.mkdtemp(prefix="smarttraffic_env_")
        self._tripinfo = os.path.join(self._tmp, "tripinfo.xml")
        cmd = [
            "sumo-gui" if self.gui else "sumo",
            "-n", base.NET, "-r", routes,
            "--seed", str(self.seed),
            "--tripinfo-output", self._tripinfo,
            "--no-step-log", "true", "--no-warnings", "true",
        ]
        if self.gui:
            cmd += ["--delay", "50", "--start"]
        traci.start(cmd)
        self._running = True
        base.disable_boundary_lights()

        self.lanes = {
            tls: list(dict.fromkeys(traci.trafficlight.getControlledLanes(tls)))
            for tls in self.tls_ids
        }
        for tls, lanes in self.lanes.items():
            if len(lanes) != LANES_PER_TLS:
                raise RuntimeError(f"{tls}: expected {LANES_PER_TLS} lanes, found {len(lanes)}")
        in_dir, self.neighbour, self.out_lanes = read_geometry(self.tls_ids)
        self.lane_dir = {tls: [in_dir[tls][l] for l in self.lanes[tls]] for tls in self.tls_ids}
        self.all_lanes = base.get_incoming_lanes()
        self.internal_lanes = base.get_internal_lanes()
        self.safety = SafetyLayer(self.tls_ids)
        self.pred_lanes = sorted(l for lanes in self.lanes.values() for l in lanes)
        self.free_speed = {l: traci.lane.getMaxSpeed(l) for l in self.pred_lanes}
        self.history = []             # last HISTORY_STEPS samples, each (32 lanes, 4 features)
        self._prediction = None

        if self.decision_log:
            os.makedirs(os.path.dirname(os.path.abspath(self.decision_log)), exist_ok=True)
            self._log_file = open(self.decision_log, "w", newline="", encoding="utf-8")
            self._log_writer = csv.writer(self._log_file)
            self._log_writer.writerow(LOG_COLUMNS)

        # run metrics (same definitions as evaluation/run_fixedtime.py)
        self.steps = 0
        self.queue_sum = 0
        self.spillback_samples = 0
        self.teleports = 0
        self.arrived_by_demand_end = 0
        self.end_time = 0.0
        self._acc = {tls: 0.0 for tls in self.tls_ids}
        self._acc_n = {tls: 0 for tls in self.tls_ids}
        self._summary = None
        self.done = False

        self._advance()
        who = self.tls_ids if self.done else self.ready
        obs = {tls: self._observe(tls) for tls in who}
        if self.done:
            self._finish()
        return obs

    def step(self, actions):
        """Apply one action per ready intersection, then run until the next decision."""
        if not self._running or self.done:
            raise RuntimeError("call reset() before step()")
        if set(actions) != set(self.ready):
            raise ValueError(f"expected actions for {sorted(self.ready)}, got {sorted(actions)}")
        for tls, action in actions.items():
            if action not in (0, 1):
                raise ValueError(f"{tls}: action must be 0 or 1, got {action!r}")
        if self._log_writer:
            self._log_decisions(actions)
        for tls, action in actions.items():
            if action == 1:
                self.safety.switch(tls)

        self._advance()
        who = self.tls_ids if self.done else self.ready
        obs = {tls: self._observe(tls) for tls in who}
        rewards = {}
        for tls in who:
            n = self._acc_n[tls]
            rewards[tls] = -self._acc[tls] / n if n else 0.0
            self._acc[tls] = 0.0
            self._acc_n[tls] = 0
        info = {
            "time": traci.simulation.getTime(),
            "ready": list(who),
            "phase": {tls: self.safety.state[tls]["phase"] for tls in who},
            "elapsed": {tls: self.safety.elapsed(tls, traci.simulation.getTime()) for tls in who},
            "queues": {tls: [traci.lane.getLastStepHaltingNumber(l) for l in self.lanes[tls]]
                       for tls in who},
            "forced_switches": self.safety.forced_switches,
        }
        if self.done:
            self._finish()
        return obs, rewards, self.done, info

    def summary(self):
        """One run_summary.csv row (available after the episode is done)."""
        if self._summary is None:
            raise RuntimeError("summary() is available once the episode is done")
        return dict(self._summary)

    def close(self):
        self._close_log()
        if self._running:
            traci.close()
            self._running = False
        if self._tmp:
            shutil.rmtree(self._tmp, ignore_errors=True)
            self._tmp = None

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        self.close()

    # ------------------------------------------------------------- internals
    def _advance(self):
        """Run one simulation second at a time until some intersection must decide, or the episode ends."""
        while True:
            traci.simulationStep()
            self.steps += 1
            now = traci.simulation.getTime()

            self.queue_sum += sum(traci.lane.getLastStepHaltingNumber(l) for l in self.all_lanes)
            if self.steps % base.LOG_INTERVAL == 0 and base.spillback_in_sample(self.internal_lanes):
                self.spillback_samples += 1
            self.teleports += traci.simulation.getStartingTeleportNumber()
            arrived = traci.simulation.getArrivedNumber()
            if self.steps <= base.DEMAND_END:
                self.arrived_by_demand_end += arrived

            if self.use_pred and self.steps % base.LOG_INTERVAL == 0:
                self._record_history()

            for tls, lanes in self.lanes.items():
                queue = sum(traci.lane.getLastStepHaltingNumber(l) for l in lanes)
                wait = sum(traci.lane.getWaitingTime(l) for l in lanes)
                self._acc[tls] += self.alpha * queue + self.beta * wait
                if self.use_spill:
                    self._acc[tls] += SPILL_PENALTY * self._spilled_lanes(tls)
                self._acc_n[tls] += 1

            self.ready = self.safety.update(now)

            if self.until_empty:
                self.done = (traci.simulation.getMinExpectedNumber() == 0
                             or self.steps >= base.MAX_STEPS)
            else:
                self.done = now >= self.episode_length
            if self.done:
                self.end_time = now
                self.ready = []
                return
            if self.ready:
                return

    def _observe(self, tls):
        lanes = self.lanes[tls]
        counts = np.array([traci.lane.getLastStepVehicleNumber(l) for l in lanes], dtype=np.float32)
        queues = np.array([traci.lane.getLastStepHaltingNumber(l) for l in lanes], dtype=np.float32)
        st = self.safety.state[tls]
        one_hot = np.zeros(2, dtype=np.float32)
        elapsed = 0.0
        if st["phase"] is not None:
            one_hot[self.safety.green_phases[tls].index(st["phase"])] = 1.0
            elapsed = (traci.simulation.getTime() - st["start"]) / self.safety.max_green
        parts = [
            np.minimum(counts / LANE_NORM, 1.0),
            np.minimum(queues / LANE_NORM, 1.0),
            one_hot,
            np.array([elapsed], dtype=np.float32),
        ]
        if self.use_pred:
            predicted = self._predicted(tls)
            parts.append(np.clip(predicted / LANE_NORM, 0.0, 1.0))
        if self.use_neighbor:
            parts.append(self._neighbour_block(tls))
        if self.use_spill:
            parts.append(self._downstream_block(tls))
        return np.concatenate(parts).astype(np.float32)

    def _record_history(self):
        """One sample, defined exactly like a row of the traffic CSV the GRU was trained on."""
        sample = []
        for lane in self.pred_lanes:
            count = traci.lane.getLastStepVehicleNumber(lane)
            speed = traci.lane.getLastStepMeanSpeed(lane) if count > 0 else self.free_speed[lane]
            sample.append([count, traci.lane.getLastStepHaltingNumber(lane),
                           round(speed, 2), round(traci.lane.getWaitingTime(lane), 2)])
        self.history = (self.history + [sample])[-HISTORY_STEPS:]
        self._prediction = None

    def _predicted(self, tls):
        """Predicted vehicle counts of the 8 lanes of tls, in the order of self.lanes[tls]."""
        if self._prediction is None:           # computed at most once per sample
            padded = [self.history[0]] * (HISTORY_STEPS - len(self.history)) + self.history
            out = self.predictor.predict(np.array(padded, dtype=np.float32))
            self._prediction = dict(zip(self.pred_lanes, np.maximum(out, 0.0)))
        return np.array([self._prediction[l] for l in self.lanes[tls]], dtype=np.float32)

    def _neighbour_block(self, tls):
        """Total queue of the neighbouring intersection in direction N, E, S, W (0 if none)."""
        out = np.zeros(4, dtype=np.float32)
        for i, d in enumerate(DIRECTIONS):
            nb = self.neighbour[tls][d]
            if nb is not None:
                queue = sum(traci.lane.getLastStepHaltingNumber(l) for l in self.lanes[nb])
                out[i] = min(queue / NEIGHBOUR_NORM, 1.0)
        return out

    def _spilled_lanes(self, tls):
        """Outgoing internal lanes of tls that are spilling back right now."""
        return sum(traci.lane.getLastStepOccupancy(l) >= base.SPILLBACK_OCC
                   for lanes in self.out_lanes[tls].values() for l in lanes
                   if l in self.internal_lanes)

    def _downstream_block(self, tls):
        """Occupancy (0-1) of the outgoing road in direction N, E, S, W."""
        out = np.zeros(4, dtype=np.float32)
        for i, d in enumerate(DIRECTIONS):
            lanes = self.out_lanes[tls][d]
            out[i] = min(sum(traci.lane.getLastStepOccupancy(l) for l in lanes) / len(lanes), 1.0)
        return out

    def _log_decisions(self, actions):
        """Write one decision-log row per ready intersection (values before the action)."""
        now = int(traci.simulation.getTime())
        for tls, action in actions.items():
            before = self.safety.state[tls]["phase"]
            halting = [traci.lane.getLastStepHaltingNumber(l) for l in self.lanes[tls]]
            queues = {d: sum(h for h, ld in zip(halting, self.lane_dir[tls]) if ld == d)
                      for d in DIRECTIONS}
            demand = ""
            if self.use_pred:
                predicted = self._predicted(tls)
                demand = _compact({
                    d: round(float(sum(p for p, ld in zip(predicted, self.lane_dir[tls]) if ld == d)), 2)
                    for d in DIRECTIONS})
            neighbour = ""
            if self.use_neighbor:
                neighbour = _compact({
                    d: sum(traci.lane.getLastStepHaltingNumber(l) for l in self.lanes[nb])
                    for d, nb in self.neighbour[tls].items() if nb is not None})
            downstream = ""
            if self.use_spill:
                downstream = _compact({
                    d: round(sum(traci.lane.getLastStepOccupancy(l) for l in lanes) / len(lanes), 3)
                    for d, lanes in self.out_lanes[tls].items()})
            self._log_writer.writerow([
                now, tls, before, action, before + 1 if action == 1 else before,
                _compact(queues), demand, neighbour, downstream])
        self._log_file.flush()

    def _close_log(self):
        if self._log_file:
            self._log_file.close()
            self._log_file = None
            self._log_writer = None

    def _finish(self):
        """Close SUMO (this completes the tripinfo file) and build the run_summary row."""
        self._close_log()
        traci.close()
        self._running = False
        n_trips, avg_travel, avg_wait = base.parse_tripinfo(self._tripinfo)
        self._summary = {
            "controller": self.controller_name,
            "scenario": self.scenario,
            "grid": self.grid,
            "seed": self.seed,
            "vehicles_total": n_trips,
            "throughput_3600s": self.arrived_by_demand_end,
            "avg_travel_time_s": round(avg_travel, 2),
            "avg_waiting_time_s": round(avg_wait, 2),
            "avg_queue_per_step": round(self.queue_sum / max(self.steps, 1), 2),
            "spillback_samples": self.spillback_samples,
            "teleports": self.teleports,
            "sim_end_time_s": self.end_time,
        }
        shutil.rmtree(self._tmp, ignore_errors=True)
        self._tmp = None