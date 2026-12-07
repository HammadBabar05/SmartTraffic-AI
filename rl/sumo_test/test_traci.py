import os
import traci

HERE = os.path.dirname(os.path.abspath(__file__))
NET = os.path.join(HERE, "grid.net.xml")
ROUTES = os.path.join(HERE, "routes.rou.xml")

traci.start(["sumo", "-n", NET, "-r", ROUTES, "--no-step-log", "true"])

print("Traffic lights:", traci.trafficlight.getIDList())

arrived_total = 0
for step in range(300):
    traci.simulationStep()
    arrived_total += traci.simulation.getArrivedNumber()
    if step % 50 == 0:
        print(f"step {step}: vehicles in network = {traci.vehicle.getIDCount()}")

print("Vehicles that reached their destination:", arrived_total)
traci.close()
print("Done. SUMO + TraCI working.")