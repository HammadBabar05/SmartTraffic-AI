import os
import traci

# File paths
HERE = os.path.dirname(os.path.abspath(__file__))
NET = os.path.join(HERE, "grid.net.xml")
ROUTES = os.path.join(HERE, "routes.rou.xml")

# Start SUMO simulation (GUI)
traci.start(
    [
        "sumo-gui",
        "-n", NET,
        "-r", ROUTES,
        "--no-step-log", "true",
        "--delay", "100",
        "--start",
    ]
)

# Get all traffic lights
traffic_lights = traci.trafficlight.getIDList()
print("Traffic Lights:", traffic_lights)

# Show unique incoming lanes and phase count for each intersection
for tls_id in traffic_lights:
    lanes = list(dict.fromkeys(traci.trafficlight.getControlledLanes(tls_id)))
    num_phases = len(traci.trafficlight.getAllProgramLogics(tls_id)[0].phases)
    print(f"\nIntersection: {tls_id}")
    print(f"  Number of phases: {num_phases}")
    print(f"  Incoming lanes ({len(lanes)}): {lanes}")

PHASE_TEST_STEP = 100
TEST_TLS = traffic_lights[0]

# Run simulation for 300 steps
for step in range(300):
    traci.simulationStep()

    # Display traffic information every 30 steps
    if step % 30 == 0:
        print(f"\nSimulation Step: {step}")

        for tls_id in traffic_lights:
            current_phase = traci.trafficlight.getPhase(tls_id)
            print(f"{tls_id} | current phase: {current_phase}")

            lanes = dict.fromkeys(traci.trafficlight.getControlledLanes(tls_id))

            for lane_id in lanes:
                vehicles = traci.lane.getLastStepVehicleNumber(lane_id)
                queue = traci.lane.getLastStepHaltingNumber(lane_id)
                mean_speed = traci.lane.getLastStepMeanSpeed(lane_id)

                print(
                    f"{tls_id} | {lane_id} | "
                    f"Vehicles: {vehicles} | "
                    f"Queue: {queue} | "
                    f"Speed: {mean_speed:.2f} m/s"
                )

    # Manual phase change test (only on the first intersection)
    if step == PHASE_TEST_STEP:
        num_phases = len(traci.trafficlight.getAllProgramLogics(TEST_TLS)[0].phases)
        new_phase = 2 if num_phases > 2 else 0
        traci.trafficlight.setPhase(TEST_TLS, new_phase)
        print(f"\n>>> Step {step}: {TEST_TLS} phase manually set to {new_phase}")

# Close SUMO connection
traci.close()
print("\nSimulation completed successfully.")