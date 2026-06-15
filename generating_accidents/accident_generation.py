'''
Purpose: Generate an accident on a specific lane that we input. Also, we input the intensity of the accident which can be between
[0, 0.1, 0.2, 0.3, 0.4, 0.5]. Using that, we reduce the speed on that specific lane by multiplying the max speed with the intensity. Example:
intensity = 0.1
max_speed = 30
new speed because of accident = 0.1 * 30 = 3

Written by Lucian
'''

import sumolib
import traci

accident = {
    "incident_id": "INC_001",
    "target_lane": "7127274_0", 
    "start_time": 600,  
    "duration": 900,    
    "severity": "medium",
    "speed_factor": 0  
}

# Path to SUMO confi file to run the simulation 
sumo_cfg = "src/simulation.sumocfg"
sumo_cmd = ["sumo-gui", "-c", sumo_cfg] # Command for running the GUI using simulation.sumocfg file
traci.start(sumo_cmd)

lane_id = accident["target_lane"]
accident_active = False
original_speed = traci.lane.getMaxSpeed(lane_id)

# Visualizing the accident:
lane_shape = traci.lane.getShape(lane_id)
x, y = lane_shape[len(lane_shape) // 2]

while traci.simulation.getMinExpectedNumber() > 0:
    traci.simulationStep()
    sim_time = traci.simulation.getTime()

    # Starting the accident:
    if sim_time == accident["start_time"]:
        traci.lane.setMaxSpeed(lane_id, original_speed * accident["speed_factor"])
        accident_active = True
        traci.poi.add(
            poiID="accident_point",
            x=x,
            y=y,
            color=(255, 0, 0),
            layer=0
        )
        print(f"Accident started at {sim_time} seconds on line {lane_id}")
    
    # Ending the accident:
    if accident_active and sim_time == accident["start_time"] + accident["duration"]:
        traci.lane.setMaxSpeed(lane_id, original_speed)
        accident_active = False
        traci.poi.remove("accident_point")
        print(f"Accident cleared at {sim_time}s on lane {lane_id}")

    # Metric collections
    num_vechicles = traci.simulation.getMinExpectedNumber()
    mean_spead = traci.lane.getLastStepMeanSpeed(lane_id)
    waiting_time = traci.lane.getWaitingTime(lane_id)
    vechicles_on_lane = traci.lane.getLastStepVehicleNumber(lane_id)

    print(f"Time: {sim_time}s, Vechicles: {num_vechicles}, Mean Speed: {mean_spead:.2f}, Waiting time {waiting_time:.2f}, On Lane: {vechicles_on_lane}")

traci.close()