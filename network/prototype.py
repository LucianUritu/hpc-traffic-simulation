import os
import sys
from multiprocessing import Process, Pipe
# import time

if 'SUMO_HOME' in os.environ:
    tools = os.path.join(os.environ['SUMO_HOME'], 'tools')
    sys.path.append(tools)
else:
    sys.exit("Please declare the environment variable SUMO_HOME")
    
import traci

sumoBinary = os.path.join(os.environ['SUMO_HOME'], 'bin', 'sumo-gui')
MAX_STEPS = 10000


# def create_update_message_from_vehID(traciConn, vehicleID):
#     pos = traciConn.vehicle.getPosition(vehicleID)
#     return create_update_message(
#         vehicleID=vehicleID,
#         vehX=pos[0],
#         vehY=pos[1],
#         vehSpeed=traciConn.vehicle.getSpeed(vehicleID)
#     )
    

# # Need position, speed, lane
# # Will be used by:
# # conn.vehicle.moveToXY(self, vehID, edgeID, laneIndex, x, y, angle=-1073741824.0, keepRoute=1, matchThreshold=100)
# def create_update_message(vehicleID : str, vehX : float, vehY : float, vehSpeed : float):
#     # type update_last
#     return {
#         "type" : "update_last",
#         "vehicleID" : vehicleID,
#         "vehX" : vehX,
#         "vehY" : vehY,
#         "vehSpeed" : vehSpeed,
#     }

# # Need vehicle info, route info
# # Sends route id and edges: conn.vehicle.getRouteID(vehID) + conn.route.getEdges(routeID)
# def create_transfer_messaege():
#     return None    

# def create_no_update_message():
#     # type no_update
#     return {
#         "type" : "no_update"
#     }

def create_no_transfer_message():
    # type no_transfer
    return {
        "type" : "no_transfer"
    }
#no ghosts at these step of the simulation
def create_no_ghost_message():
    return {
        "type": "no_ghost"
    }


# Takes edgeID, routeID + route edges, veh position, veh speed
def create_transfer_message_from_vehID(traciConn, vehicleID : str, edgeID : str):
    pos = traciConn.vehicle.getPosition(vehicleID)
    return create_transfer_message(
        vehicleID=vehicleID,
        vehX=pos[0],
        vehY=pos[1],
        vehSpeed=traciConn.vehicle.getSpeed(vehicleID),
        angle=traciConn.vehicle.getAngle(vehicleID),
        laneIndex=traciConn.vehicle.getLaneIndex(vehicleID),
        routeID=traciConn.vehicle.getRouteID(vehicleID),
        routeEdges=traciConn.vehicle.getRoute(vehicleID),
        edgeID= edgeID
    )

#reads the current position + speed + lane of a tracked vehicle and creates a ghost update message. 
def create_ghost_update_from_vehID(traciConn, vehicleID: str):
    pos = traciConn.vehicle.getPosition(vehicleID)
    lane_index = traciConn.vehicle.getLaneIndex(vehicleID)

    return {
        "type": "ghost_update",
        "vehicleID": vehicleID,
        "vehX": pos[0],
        "vehY": pos[1],
        "vehSpeed": traciConn.vehicle.getSpeed(vehicleID),
        "laneIndex": lane_index if lane_index >= 0 else 0
    }

#creates a single edge route for ghost vehicles if it doesn't already exist.
def ensure_ghost_route(traciConn, routeID: str, edges: list[str]):
    if routeID not in traciConn.route.getIDList():
        traciConn.route.add(routeID, edges)
    
def create_transfer_message(vehicleID : str, vehX : float, vehY : float, vehSpeed : float, angle : float,laneIndex : str,routeID : str, routeEdges : list[str], edgeID : str):
    # type transfer_vehicle
    return {
        "type" : "transfer_vehicle",
        "vehicleID" : vehicleID,
        "vehX" : vehX,
        "vehY" : vehY,
        "vehSpeed" : vehSpeed,
        "angle" : angle,
        "laneIndex" : laneIndex,
        "routeID" : routeID,
        "routeEdges" : routeEdges,
        "edgeID" : edgeID
    }
    
def add_vehicle(traciConn, vehicleID : str, vehX : float, vehY : float, vehSpeed : float, angle : float,laneIndex : str,routeID : str, routeEdges : list[str], edgeID : str):
    if(routeID not in traciConn.route.getIDList()):
        traciConn.route.add(routeID, routeEdges) 
    traciConn.vehicle.add(vehicleID, routeID)
    traciConn.vehicle.moveToXY(vehID=vehicleID, x = vehX, y = vehY, edgeID = edgeID, laneIndex=laneIndex)
    traciConn.vehicle.setSpeed(vehicleID, vehSpeed)
    return None

#inserts an new ghost vehicle into the simulation isong the state from a ghost update msg.
#gives it a ghost route and sets it speed.
def add_ghost(traciConn, msg: dict, ghost_route_id: str, edge_id: str) -> str:
    ghostID = "ghost_" + msg["vehicleID"]
    if msg["laneIndex"] >= 0:
        lane_index = msg["laneIndex"]  
    else:
        0
    ensure_ghost_route(traciConn, ghost_route_id, [edge_id]) 
    traciConn.vehicle.add(ghostID, ghost_route_id)
    traciConn.vehicle.moveTo(ghostID, edge_id + "_" + str(msg["laneIndex"]), 0)
    traciConn.vehicle.setSpeed(ghostID, msg["vehSpeed"])
    return ghostID

#updates an existing ghost vehicle to match the latest state by the other simulation
def update_ghost(traciConn, ghostID: str, msg: dict, edge_id: str, ghost_route_id: str):
    if ghostID not in traciConn.vehicle.getIDList():
        add_ghost(traciConn, msg, ghost_route_id, edge_id)
        return
    if msg["laneIndex"] >= 0:
        lane_index = msg["laneIndex"]  
    else:
        0
    traciConn.vehicle.changeLane(ghostID, lane_index, 0)
    traciConn.vehicle.setSpeed(ghostID, msg["vehSpeed"])

#if the msg carries the same vhID asthe current ghost, it updates, 
#if it carries a different ID it removes old ghost and adds ghost
#if its a no_ghost msg it removes the current ghost if one exist
def handle_ghost_message(traciConn, msg: dict, current_ghost_id: str | None, ghost_route_id: str, edge_id: str) -> str | None:
    if msg["type"] == "ghost_update":
        expected_ghost_id = "ghost_" + msg["vehicleID"]
        if current_ghost_id is not None and current_ghost_id != expected_ghost_id:
            remove_vehicle(traciConn, current_ghost_id)
            current_ghost_id = None
        if current_ghost_id is None:
            current_ghost_id = add_ghost(traciConn, msg, ghost_route_id, edge_id)
        else:
            update_ghost(traciConn, current_ghost_id, msg, edge_id, ghost_route_id)
        return current_ghost_id
    else: # no ghost
        if current_ghost_id is not None:
            remove_vehicle(traciConn, current_ghost_id)
        return None

def remove_vehicle(traciConn, vehicleID: str):
    if vehicleID in traciConn.vehicle.getIDList():
        traciConn.vehicle.remove(vehicleID)

def simulation_for_A(sendA, recvA, sumo_config):
    traci.start([sumoBinary, "-c", sumo_config], label="A")
    connA = traci.getConnection("A")
    ghost_in_A = None

    for _ in range(MAX_STEPS):
        connA.simulationStep()
        a3b3_veh_tuple = [v for v in connA.edge.getLastStepVehicleIDs("A3B3") if not v.startswith("ghost_")]
        if len(a3b3_veh_tuple) > 0:
            sendA.send(create_transfer_message_from_vehID(connA, a3b3_veh_tuple[-1], "A3B3"))
            remove_vehicle(connA, a3b3_veh_tuple[-1])
        else: sendA.send(create_no_transfer_message())

        ghost_msg = recvA.recv()
        ghost_in_A = handle_ghost_message(
        traciConn=connA,
        msg=ghost_msg,
        current_ghost_id=ghost_in_A,
        ghost_route_id="ghost_route_A3B3",
        edge_id="A3B3",
        )

        new_veh_info = recvA.recv()
        if new_veh_info["type"] == "transfer_vehicle":
            add_vehicle(
                traciConn=connA,
                vehicleID=new_veh_info["vehicleID"],
                vehX=new_veh_info["vehX"],
                vehY=new_veh_info["vehY"],
                vehSpeed=new_veh_info["vehSpeed"],
                angle = new_veh_info["angle"],
                laneIndex = new_veh_info["laneIndex"],
                routeID=new_veh_info["routeID"],
                routeEdges=new_veh_info["routeEdges"],
                edgeID=new_veh_info["edgeID"]
            )
        sendA.send(create_no_ghost_message())

def simulation_for_B(sendB, recvB, sumo_config):
    traci.start([sumoBinary, "-c", sumo_config], label="B")
    connB = traci.getConnection("B")
    tracked_in_B = None
    ghost_in_B = None

    for _ in range(MAX_STEPS):
        connB.simulationStep()

        new_veh_info = recvB.recv()
        if new_veh_info["type"] == "transfer_vehicle":
            add_vehicle(
                traciConn=connB,
                vehicleID=new_veh_info["vehicleID"],
                vehX=new_veh_info["vehX"],
                vehY=new_veh_info["vehY"],
                vehSpeed=new_veh_info["vehSpeed"],
                angle = new_veh_info["angle"],
                laneIndex = new_veh_info["laneIndex"],
                routeID=new_veh_info["routeID"],
                routeEdges=new_veh_info["routeEdges"],
                edgeID=new_veh_info["edgeID"]
            )
            tracked_in_B = new_veh_info["vehicleID"]

        if tracked_in_B is not None and tracked_in_B in connB.vehicle.getIDList():
            sendB.send(create_ghost_update_from_vehID(connB, tracked_in_B))
        else:
            tracked_in_B = None
            sendB.send(create_no_ghost_message())

        b3a3_veh_tuple = [v for v in connB.edge.getLastStepVehicleIDs("B3A3") if not v.startswith("ghost_")]
        if len(b3a3_veh_tuple) > 0:
            sendB.send(create_transfer_message_from_vehID(connB, b3a3_veh_tuple[-1], "B3A3"))
            remove_vehicle(connB, b3a3_veh_tuple[-1])
        else:
            sendB.send(create_no_transfer_message())

        ghost_msg = recvB.recv()
        ghost_in_B = handle_ghost_message(
        traciConn=connB,
        msg=ghost_msg,
        current_ghost_id=ghost_in_B,
        ghost_route_id="ghost_route_B3A3",
        edge_id="B3A3",
)

if __name__ == "__main__":
    sendA, recvB = Pipe(duplex=True)
    sendB, recvA = Pipe(duplex=True)
    
    procA = Process(target=simulation_for_A, args=(sendA, recvA, "simulationA.sumocfg"), name="PartA")
    procB = Process(target=simulation_for_B, args=(sendB, recvB, "simulationB.sumocfg"), name="PartB")
    
    procA.start()
    procB.start()
    
    procA.join()
    procB.join()