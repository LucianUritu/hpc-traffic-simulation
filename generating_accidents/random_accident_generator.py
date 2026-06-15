import traci
import random
'''
    General idea is that:
        - We get all the lanes in the network.
        - Using random library, we randomly select one lane on which we will generate the accident
        - also we randomly choose one of [0,1 0,2 0,3 0,4 0,5] which represent the "severity", plus start time and duration time,
        How accident works:
            - We get the current speed on the lane and multiply it with the "severity" (e.g. 30 km/h * 0.1 = 3 km/h <- New speed on
              on that lane)
    Still have to figure it out:
        - How to visualize the accident (tried adding a POI but couldn't manage to make it work)

    Written by Lucian
'''

sumo_cfg = "src/simulation.sumocfg"
sumo_cmd = ["sumo-gui", "-c", sumo_cfg]
traci.start(sumo_cmd)

# Only use lanes on real (non-internal) edges
all_lanes = [lid for lid in traci.lane.getIDList() if not traci.lane.getEdgeID(lid).startswith(":")]
print("Available lanes:", all_lanes)

# Randomly select one of the available lanes
lane_id = random.choice(all_lanes)
edge_id = traci.lane.getEdgeID(lane_id)
lane_shape = traci.lane.getShape(lane_id)
x, y = lane_shape[len(lane_shape) // 2]
original_speed = traci.lane.getMaxSpeed(lane_id)

# Randomly select a time to generate the accident
start_time = random.randint(0, 1800) # accident can start anytime in first 30 min
duration = random.randint(300, 1200) # [5, 20] minutes

severity = random.choice([0.1, 0.2, 0.3, 0.5])
print(f"Accident on lane {lane_id} (edge {edge_id}) at time {start_time}s for {duration}s, severity = {severity}")
print(f"Accident will occur on edge: {traci.lane.getEdgeID(lane_id)} (lane: {lane_id})")
accident_active = False

while traci.simulation.getMinExpectedNumber() > 0:
    traci.simulationStep()
    sim_time = traci.simulation.getTime()

    if sim_time == start_time:
        traci.lane.setMaxSpeed(lane_id, original_speed * severity)
        traci.poi.add(
            poiID="accident_point",
            x=x,
            y=y,
            color=(255,0,0),
            layer=0
        )
        accident_active = True
        print(f"Accident started at {sim_time}s on lane {lane_id} (edge {edge_id})")

    if accident_active and sim_time == start_time + duration:
        traci.lane.setMaxSpeed(lane_id, original_speed)
        accident_active = False
        traci.poi.remove("accident_point")
        print(f"Accident cleared at {sim_time}s on lane {lane_id} (edge {edge_id})")

traci.close()