// Purpose: Main distributed SUMO simulation loop with rank-to-rank vehicle handoff and ghost synchronization.
// Written by Lucian and Antoni

#include <iostream>
#include <mpi.h>
#include <nlohmann/json.hpp>
#include <string>
#include <vector>
#include <thread>
#include <unordered_map>
#include <unordered_set>
#include "json_helper.h"
#include "mpi_structs.h"
#include "ghost_vehicle_manager.h"
#include <cstring>
#include <libsumo/Simulation.h>
#include <libsumo/Vehicle.h>
#include <libsumo/Lane.h>
#include <libsumo/Edge.h>
#include <libsumo/Route.h>
#include <math.h>

using namespace libsumo;
using json = nlohmann::json;

/**
 * Check README.md for instructions on how to use
 */
std::vector<std::vector<std::string>> generatePartition2EdgeIDMaping(std::vector<EdgeMpi>* edgeVector, int size){
    std::vector<std::vector<std::string>> maping(size);
    for(auto& edge : *edgeVector){
        maping.at(edge.partitionIdx).emplace_back(edge.edgeID);
    }
    return maping;
};

std::vector<int> generatePartitionCounts(const std::vector<std::vector<std::string>>& partition2Edges){
    std::vector<int> counts;
    for(auto edgeVector : partition2Edges){
        counts.emplace_back(edgeVector.size());
    }
    return counts;
}

std::unordered_map<std::string, std::vector<std::string>> generateEdgeID2LaneIDMaping(
    std::vector<std::vector<std::string>>* incomingEdgeMaping,
    std::vector<std::vector<std::string>>* outgoingEdgeMaping
){
    std::unordered_map<std::string, std::vector<std::string>> maping;
    for(int i = 0 ; i < incomingEdgeMaping->size(); i++){
        for(auto& edgeID : incomingEdgeMaping->at(i)){
            std::vector<std::string> laneIDs;
            for(int j = 0; j < Edge::getLaneNumber(edgeID); j++){
                std::string laneID = edgeID + "_" + std::to_string(j);
                laneIDs.emplace_back(laneID);
            }
            maping[edgeID] = laneIDs;
        }
    }
    for(int i = 0 ; i < outgoingEdgeMaping->size(); i++){
        for(auto& edgeID : outgoingEdgeMaping->at(i)){
            std::vector<std::string> laneIDs;
            for(int j = 0; j < Edge::getLaneNumber(edgeID); j++){
                std::string laneID = edgeID + "_" + std::to_string(j);
                laneIDs.emplace_back(laneID);
            }
            maping[edgeID] = laneIDs;
        }
    }
    return maping;
}

std::vector<std::vector<std::string>> generatePartition2LaneIDMaping(std::vector<std::vector<std::string>>* partition2EdgeIDMaping){
    std::vector<std::vector<std::string>> maping(partition2EdgeIDMaping->size());
    for(int i = 0; i < maping.size(); i++){
        std::vector<std::string> partitionVector;
        for(auto& edgeID : partition2EdgeIDMaping->at(i)){
            for(int j = 0; j < Edge::getLaneNumber(edgeID); j++){
                std::string LaneID = edgeID + "_" + std::to_string(j);
                partitionVector.emplace_back(LaneID);
            }
        }
        maping.at(i) = partitionVector;
    }
    return maping;
}

VehicleInfoMpi getStateOfVehicle(std::string vehicleID, std::string edgeID, std::string LaneID, int LaneIdx){
    char vehID[16];
    strncpy(vehID, vehicleID.c_str(), sizeof(char)*16);
    char eID[16];
    strncpy(eID, edgeID.c_str(), sizeof(char)*16);
    char rID[16];
    strncpy(rID, Vehicle::getRouteID(vehicleID).c_str(), sizeof(char)*16);
    auto vehPosition = Vehicle::getPosition(vehicleID);
    VehicleInfoMpi info(
        vehPosition.x,
        vehPosition.y,
        Vehicle::getSpeed(vehicleID),
        Vehicle::getAngle(vehicleID),
        Vehicle::getAcceleration(vehicleID),
        LaneIdx,
        vehID,
        rID,
        eID
    );
    return info;
}

/**
 * We go over edges from each partition.
 * For each edge we go over its lanes, accessing its last vehicle - Lane::getLastStepVehicleIDs(LaneID).front()
 * If the last vehicle didn't change from last step, we do nothing
 * If the vehicle changed, 
 */
std::vector<std::vector<VehicleInfoMpi>> manageOutgoingVehicles(
    const std::vector<std::vector<std::string>>& outgoingEdgesPartitionMaping,
    const std::unordered_map<std::string, std::vector<std::string>>& edgeID2LaneIDMaping,
    std::unordered_map<std::string, std::string>* ghostMap,
    std::unordered_map<std::string, std::string>* lastVehicleOnLaneMap,
    std::unordered_set<std::string>* vehsInSimulation,
    bool transferOwnership
){
    /**
     * Added to this method as a parameter bool transferOwnership. 
     *      If transferOwnership is true, we send the veh then remove it locally
     *      else, it means that is a ghost veh so we don't remove.
     */
    std::vector<std::vector<VehicleInfoMpi>> stateVector(outgoingEdgesPartitionMaping.size());
    for(int i = 0; i < stateVector.size(); i++){
        std::vector<VehicleInfoMpi> partitionVector;
        for(auto& edgeID : outgoingEdgesPartitionMaping.at(i)){
            std::vector<std::string> laneIDs = edgeID2LaneIDMaping.at(edgeID);
            std::unordered_set<std::string> vehs2Keep;
            for(int j = 0; j < laneIDs.size(); j++){
                std::string LaneID = laneIDs.at(j);
                const std::vector<std::string> vehicleIDs = Lane::getLastStepVehicleIDs(LaneID);
                if(vehicleIDs.empty()){
                    continue;
                }
                std::string vehicleID = vehicleIDs.front();

                if (vehicleID.rfind("g_", 0) == 0) {
                   continue;
                }

                auto previousVehicle = lastVehicleOnLaneMap->find(LaneID);
                if(previousVehicle == lastVehicleOnLaneMap->end() || vehicleID != previousVehicle->second){
                    VehicleInfoMpi info = getStateOfVehicle(vehicleID, edgeID, LaneID, j);
                    partitionVector.emplace_back(info);
                    (*lastVehicleOnLaneMap)[LaneID] = vehicleID;

                    if(transferOwnership){
                        Vehicle::remove(vehicleID);
                        vehsInSimulation->erase(vehicleID);
                    }
                }
                /*
                For now every vehicle is removed immediately,
                We will have to add a check using libsumo::Vehicle::getLanePosition()
                It is measured from the start (edges are directed/one-way)
                We can divide by length of libsumo::Vehicle::getRoadID() for this vehicle

                Uncomment once check is implemented
                */

                // vehs2Keep.insert(ghostMap->at(LaneID));
            }
        }
        stateVector.at(i) = partitionVector;
    }
    return stateVector;
}

void manageIncomingVehicles(const std::vector<std::vector<VehicleInfoMpi>>& incomingVehicles,
    std::unordered_set<std::string>* vehiclesInSimulation, const double& deltaT){
    /**
     * We receive vehicles from neighboring ranks
     * For each received vehicle:
     *      If the vehicle does not yet exist in this SUMO instance, create it
     *      Update its position to the state received
     *      Update its speed
     * 
     * I think we do not manually need to simulate movement here, since the sending partition already provides the latest state of veh.
     * Also, we need to transfer ownership of the veh to the next rank.
     */
    for(const auto& partition : incomingVehicles){
        for(const VehicleInfoMpi& vehInfo : partition){
            std::string vehicleID = vehInfo.vehicleID;
            std::string routeID = vehInfo.routeID;
            std::string edgeID = vehInfo.edgeID;

            // If veh is new, create it in local SUMO sim
            if (!vehiclesInSimulation->count(vehicleID)){
                vehiclesInSimulation->insert(vehicleID);

                // Also, since route information is not automatically shared between SUMO instances,
                // we need to make sure it exists locally.
                ensureRouteExists(routeID, edgeID);

                Vehicle::add(vehicleID, routeID, "DEFAULT_VEHTYPE", "now", "first", "base", "0", "current", "max", "current");
            }

            // Synchronize the vehicle state with the state received. We need to place it
            // where the sending partition said it is.
            const double x_sin = sin(vehInfo.angle/360);
            const double y_cos = cos(vehInfo.angle/360);
            const double x = vehInfo.vehX + x_sin*vehInfo.vehSpeed*deltaT + 0.5 * x_sin*vehInfo.acceleration * deltaT*deltaT;
            const double y = vehInfo.vehY + y_cos*vehInfo.vehSpeed*deltaT + 0.5 * y_cos*vehInfo.acceleration * deltaT*deltaT;
            Vehicle::moveToXY(vehicleID, edgeID, vehInfo.laneIndex, x, y, vehInfo.angle, 2);

            // Synchronize the speed so that the receiving partition will continue from the same
            // state the veh was before changing ranks.
            Vehicle::setSpeed(vehicleID, vehInfo.vehSpeed);
            Vehicle::setAcceleration(vehicleID, vehInfo.acceleration, deltaT);
        }
    }
}
// Debug function to check the MPI Communication
void printVehicleBatches(
    const std::string& label,
    int rank,
    int step,
    const std::vector<std::vector<VehicleInfoMpi>>& batches
) {
    for (int otherRank = 0; otherRank < batches.size(); otherRank++) {
        for (const VehicleInfoMpi& vehicle : batches[otherRank]) {
            std::cout
                << "[step " << step << "] " << "rank " << rank << " " << label << " rank " << otherRank << " | vehicleID=" << vehicle.vehicleID
                << " | edgeID=" << vehicle.edgeID << " | x=" << vehicle.vehX << " | y=" << vehicle.vehY << " | speed=" << vehicle.vehSpeed 
                << std::endl;
        }
    }
}

int main(int argc, char** argv){
    MPI_Init(&argc, &argv);
    int rank;
    int size;

    if(argc < 2){
<<<<<<< HEAD
        if(rank == 0)std::cerr << "Usage : mpirun -np <N> bin/simple_simulation <config_path>"<<std::endl;
=======
        std::cerr << "Usage : mpirun -np <N> bin/simple_simulation <config_path>"<<std::endl;
>>>>>>> origin/mpi-prototyping
        MPI_Finalize();
        return 64; // No config file provided
    }
    

    MPI_Comm_rank(MPI_COMM_WORLD, &rank);
    MPI_Comm_size(MPI_COMM_WORLD, &size);

    MPI_Datatype MPI_VEHICLE_INFO;
    createVehicleInfoMpiDatatype(&MPI_VEHICLE_INFO);

    json config_file  = readData(argv[1]);
    std::unordered_map<std::string, std::string> conf =  getConfigFileContents( argv[1], config_file,rank);
    std::string simulation_cfg = conf["sumocfg"];
    std::string partition_json_path = conf["partition_json"];
   
    json data = readData(partition_json_path);
    
    std::vector<EdgeMpi> incomingEdges = getIncomingEdges(&data, rank);
    std::vector<EdgeMpi> outgoingEdges = getOutgoingEdges(&data, rank);
    std::vector<std::vector<std::string>> incomingEdgeMaping = generatePartition2EdgeIDMaping(&incomingEdges, size);
    std::vector<std::vector<std::string>> outgoingEdgeMaping = generatePartition2EdgeIDMaping(&outgoingEdges, size);

    std::vector<int> incomingCounts = generatePartitionCounts(incomingEdgeMaping);
    std::vector<int> outgoingCounts = generatePartitionCounts(outgoingEdgeMaping);

    Simulation::start({"sumo", "-c", simulation_cfg});


    // Now we can get edgeID2LaneID map
    std::vector<std::vector<std::string>> outgoingLaneIDMaping = generatePartition2LaneIDMaping(&outgoingEdgeMaping);
    std::unordered_map<std::string, std::vector<std::string>> edgeID2LandeIDMaping = generateEdgeID2LaneIDMaping(
        &incomingEdgeMaping, &outgoingEdgeMaping
    );

    // And create a set of 
    std::unordered_set<std::string> vehsInSimulation;
    vehsInSimulation.reserve(1024);
    // deltaT for calculating position in next step for transfered vehicle
    const double deltaT = Simulation::getDeltaT();
    const double endTime = Simulation::getEndTime();
    const int maxSteps = endTime/deltaT;


    // We use an unordered_map to store which vehicle is the last one on each lane (i.e. ghosts)
    std::unordered_map<std::string, std::string> lastVehicleOnLaneMap;
    std::unordered_map<std::string, std::string> lastNormalVehicleOnLaneMap;
    std::unordered_map<std::string, std::string> lastGhostVehicleOnLaneMap;

    std::unordered_map<std::string, VehicleInfoMpi> ghostMap;
    std::unordered_map<std::string, int> ghostLastUpdatedStep;

    const int ghostTimeout = 10;

    double startWallTime;
    if(rank == 0 ){
        startWallTime = MPI_Wtime();
    }
    double simTimeStart, commTimeStart;
    double simTimeTotal {0.0};
    double commTimeTotal {0.0};

   for (int i = 0; i < maxSteps; i++) {
        simTimeStart = MPI_Wtime();
        Simulation::step();
        simTimeTotal+=(MPI_Wtime() - simTimeStart);
        // Adding newly departed vehicles to set of vehsInSimulation
        for(auto& vehID : Simulation::getDepartedIDList()){
            vehsInSimulation.insert(vehID);
        }
        // Removing newly arrived vehicles to set of vehsInSimulation
        for(auto& vehID : Simulation::getArrivedIDList()){
            vehsInSimulation.erase(vehID);
        }
        
        // double t1 = MPI_Wtime();
        std::vector<std::vector<VehicleInfoMpi>> outgoingVehicles =
        manageOutgoingVehicles(
            outgoingEdgeMaping,
            edgeID2LandeIDMaping,
            &lastNormalVehicleOnLaneMap,
            &lastNormalVehicleOnLaneMap,
            &vehsInSimulation,
            true
        );
        
        MPI_Barrier(MPI_COMM_WORLD);
        commTimeStart = MPI_Wtime();
        // printVehicleBatches(
        //     "SENDING NORMAL TO",
        //     rank,
        //     i,
        //     outgoingVehicles
        // );

        iSendBatch normalVehicleSendBatch =
            sendAllVehicleBatches(
                outgoingVehicles,
                rank,
                MPI_VEHICLE_INFO,
                TAG_VEHICLE_TRANSFER_COUNT,
                TAG_VEHICLE_TRANSFER_DATA,
                outgoingCounts
            );

        std::vector<std::vector<VehicleInfoMpi>> receivedVehicles =
            receiveAllVehicleBatches(
                rank,
                size,
                MPI_VEHICLE_INFO,
                TAG_VEHICLE_TRANSFER_COUNT,
                TAG_VEHICLE_TRANSFER_DATA,
                incomingCounts
            );

        commTimeTotal += (MPI_Wtime() - commTimeStart);

        // printVehicleBatches(
        //     "RECEIVED NORMAL FROM",
        //     rank,
        //     i,
        //     receivedVehicles
        // );

        manageIncomingVehicles(receivedVehicles, &vehsInSimulation, deltaT);

        MPI_Waitall(
            static_cast<int>(normalVehicleSendBatch.requests.size()),
            normalVehicleSendBatch.requests.data(),
            MPI_STATUS_IGNORE
        );

        // if(rank == 0){
        //     std::cout<<"Handoff in " << MPI_Wtime() -  t1 <<std::endl;
        // }

        // t1 = MPI_Wtime();

        std::vector<std::vector<VehicleInfoMpi>> outgoingGhostVehicles =
            manageOutgoingVehicles(
                incomingEdgeMaping,
                edgeID2LandeIDMaping,
                &lastGhostVehicleOnLaneMap,
                &lastGhostVehicleOnLaneMap,
                &vehsInSimulation,
                false
            );

        // printVehicleBatches(
        //     "SENDING GHOST TO",
        //     rank,
        //     i,
        //     outgoingGhostVehicles
        // );


        commTimeStart = MPI_Wtime();

        iSendBatch ghostVehicleSendBatch =
            sendAllVehicleBatches(
                outgoingGhostVehicles,
                rank,
                MPI_VEHICLE_INFO,
                TAG_GHOST_UPDATE_COUNT,
                TAG_GHOST_UPDATE_DATA,
                incomingCounts
            );

        std::vector<std::vector<VehicleInfoMpi>> receivedGhostVehicles =
            receiveAllVehicleBatches(
                rank,
                size,
                MPI_VEHICLE_INFO,
                TAG_GHOST_UPDATE_COUNT,
                TAG_GHOST_UPDATE_DATA,
                outgoingCounts
            );

        commTimeTotal += (MPI_Wtime() - commTimeStart);

        manageIncomingGhostVehicles(
            receivedGhostVehicles,
            i,
            ghostMap,
            ghostLastUpdatedStep
        );

        // printVehicleBatches(
        //     "RECEIVED GHOST FROM",
        //     rank,
        //     i,
        //     receivedGhostVehicles
        // );

        removeStaleGhostsFromSUMO(
            i,
            ghostTimeout,
            ghostMap,
            ghostLastUpdatedStep
        );

        MPI_Waitall(
            static_cast<int>(ghostVehicleSendBatch.requests.size()),
            ghostVehicleSendBatch.requests.data(),
            MPI_STATUS_IGNORE
        );
    }

    Simulation::close();

    double endWallTime;
    if(rank == 0){
        endWallTime = MPI_Wtime();
        std::cout<<endWallTime-startWallTime<<std::endl;        
    }
    MPI_Barrier(MPI_COMM_WORLD);

    std::vector<double> simTimes(size);
    std::vector<double> commTimes(size);

    MPI_Gather(&simTimeTotal, 1, MPI_DOUBLE, simTimes.data(), 1, MPI_DOUBLE, 0, MPI_COMM_WORLD);
    MPI_Gather(&commTimeTotal, 1, MPI_DOUBLE, commTimes.data(), 1, MPI_DOUBLE, 0, MPI_COMM_WORLD);

    if(rank == 0){
        json result;
        result["partitions"] = size;
        result["runtime"] = (double)(endWallTime - startWallTime);
        result["simulationTimesTotal"] =  simTimes;
        result["communicationTimesTotal"] = commTimes;
        result["stepsTotal"] = maxSteps;
        std::cout<< result.dump(4) << std::endl;
        saveJsonFile(&result, conf["output_path"], "result.json");
    }

    MPI_Finalize();
    return 0;
}
