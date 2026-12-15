"""
MaxPressure controller (rule-based, no learning).

Idea: for every intersection, each green phase has a "pressure":
    pressure = sum over served movements of (vehicles on incoming lane
                                             - vehicles on outgoing lane)
The controller gives green to the phase with the highest pressure.

Safety rules (enforced here, not by the algorithm):
    - decisions only every `decision_interval` seconds (default 10 s)
    - minimum green time before a phase may be changed
    - maximum green time so no direction is starved
    - every switch goes through the yellow phase of the SUMO program

Assumption (true for our netgenerate grid): each traffic light program has
exactly 2 green phases, each followed by its own yellow phase
(0 green, 1 yellow, 2 green, 3 yellow).
"""

import traci


class MaxPressureController:
    def __init__(self, tls_ids, min_green=10, max_green=60, decision_interval=10):
        self.decision_interval = decision_interval
        self.min_green = min_green
        self.max_green = max_green

        self.tls_ids = list(tls_ids)

        # All incoming lanes of all traffic lights. A lane that is incoming
        # for one light and outgoing for another is an "internal" lane.
        self.all_incoming = set()
        for tls in self.tls_ids:
            self.all_incoming.update(traci.trafficlight.getControlledLanes(tls))

        self.green_phases = {}   # tls -> list of green phase indices
        self.movements = {}      # tls -> {phase: [(in_lane, out_lane), ...]}
        self.state = {}          # tls -> dict(phase, start)
        self.switches = 0

        for tls in self.tls_ids:
            phases = traci.trafficlight.getAllProgramLogics(tls)[0].phases
            greens = [
                i for i, p in enumerate(phases)
                if "y" not in p.state.lower() and any(c in "Gg" for c in p.state)
            ]
            if len(greens) != 2:
                raise RuntimeError(
                    f"{tls}: expected 2 green phases, found {len(greens)}"
                )
            for g in greens:
                nxt = phases[(g + 1) % len(phases)].state.lower()
                if "y" not in nxt:
                    raise RuntimeError(f"{tls}: phase {g + 1} is not a yellow phase")

            self.green_phases[tls] = greens

            links = traci.trafficlight.getControlledLinks(tls)
            self.movements[tls] = {}
            for g in greens:
                state = phases[g].state
                moves = []
                for idx, link_group in enumerate(links):
                    if state[idx] in "Gg":
                        for link in link_group:
                            moves.append((link[0], link[1]))
                self.movements[tls][g] = moves

            self.state[tls] = {"phase": None, "start": 0.0}

    def pressure(self, tls, phase):
        total = 0
        for in_lane, out_lane in self.movements[tls][phase]:
            incoming = traci.lane.getLastStepVehicleNumber(in_lane)
            if out_lane in self.all_incoming:
                outgoing = traci.lane.getLastStepVehicleNumber(out_lane)
            else:
                outgoing = 0  # exit road of the network: never blocked
            total += incoming - outgoing
        return total

    def step(self):
        """Call once after every traci.simulationStep()."""
        now = traci.simulation.getTime()

        for tls in self.tls_ids:
            st = self.state[tls]
            phase = traci.trafficlight.getPhase(tls)

            # Yellow phase: SUMO moves on to the next green by itself.
            if phase not in self.green_phases[tls]:
                st["phase"] = None
                continue

            # A new green has just started: hold it until we decide to switch.
            if phase != st["phase"]:
                st["phase"] = phase
                st["start"] = now
                traci.trafficlight.setPhaseDuration(tls, 10000)

            elapsed = now - st["start"]
            if elapsed < self.min_green:
                continue
            # Decisions are counted from the start of the green (10, 20, ... 60 s):
            # a fixed global clock would turn min green into 16 s and max into 66 s.
            if elapsed % self.decision_interval != 0:
                continue

            current_p = self.pressure(tls, phase)
            other = [g for g in self.green_phases[tls] if g != phase][0]
            other_p = self.pressure(tls, other)

            switch = other_p > current_p
            if elapsed >= self.max_green:
                switch = True

            if switch:
                # go to the yellow phase that follows the current green
                traci.trafficlight.setPhase(tls, phase + 1)
                self.switches += 1