
import os
import traci

# File paths
HERE = os.path.dirname(os.path.abspath(__file__))
NET = os.path.join(HERE, "network", "grid.net.xml")

# Start SUMO
traci.start([
    "sumo",
    "-n", NET,
    "--no-step-log", "true"
])

traffic_lights = ["A0", "A1", "B0", "B1"]

for tls_id in traffic_lights:

    print("\n" + "=" * 50)
    print(f"INTERSECTION: {tls_id}")
    print("=" * 50)

    # Get active traffic light program
    active_program = traci.trafficlight.getProgram(tls_id)

    print(f"\nActive Program: {active_program}")

    # Inspect signal phases
    print("\n--- SIGNAL PHASES ---")

    program_logics = traci.trafficlight.getAllProgramLogics(tls_id)

    for logic in program_logics:

        if logic.programID == active_program:

            for i, phase in enumerate(logic.phases):

                print(
                    f"Phase {i} | "
                    f"Duration: {phase.duration} sec | "
                    f"State: {phase.state}"
                )

    # Inspect controlled movements
    print("\n--- CONTROLLED MOVEMENTS ---")

    controlled_links = traci.trafficlight.getControlledLinks(tls_id)

    for index, link_group in enumerate(controlled_links):

        print(f"\nSignal Link Index: {index}")

        for link in link_group:

            incoming_lane = link[0]
            outgoing_lane = link[1]
            via_lane = link[2]

            print(f"  Incoming: {incoming_lane}")
            print(f"  Outgoing: {outgoing_lane}")
            print(f"  Via:      {via_lane}")

# Close SUMO
traci.close()

print("\nInspection completed successfully.")
