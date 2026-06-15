// Purpose: Applies received ghost vehicles to libsumo and removes ghosts that have timed out.
// Written by Lucian with Antoni

#include "ghost_vehicle_manager.h"

#include <algorithm>
#include <iostream>

#include <libsumo/Vehicle.h>
#include <libsumo/Route.h>

using namespace libsumo;

static bool idExists(const std::vector<std::string>& ids, const std::string& id) {
    return std::find(ids.begin(), ids.end(), id) != ids.end();
}

static std::string makeGhostVehicleID(const std::string& vehicleID) {
    return "g_" + vehicleID;
}

static std::string makeGhostRouteID(const std::string& edgeID) {
    return "g_" + edgeID;
}

void ensureRouteExists(const std::string& routeID, const std::string& edgeID) {

    std::vector<std::string> routeIDs = Route::getIDList();

    if (!idExists(routeIDs, routeID)) {
        Route::add(routeID, std::vector<std::string>{edgeID});
    }
}

static void applyGhostToSUMO(const VehicleInfoMpi& ghost/*, const double& deltaT*/) {
    std::string originalID = ghost.vehicleID;
    std::string ghostID = makeGhostVehicleID(originalID);
    std::string edgeID = ghost.edgeID;
    std::string routeID = makeGhostRouteID(edgeID);
    
    if(edgeID==""){
        std::cout<<"Empty edge found: "<<vehicleInfoMpi2String(&ghost)<<std::endl;
        
    }
    ensureRouteExists(routeID, edgeID);

    std::vector<std::string> vehicleIDs = Vehicle::getIDList();

    if (!idExists(vehicleIDs, ghostID)) {
        Vehicle::add(ghostID, routeID, "DEFAULT_VEHTYPE", "now", "first", "base", "0", "current", "max", "current");
    }

    Vehicle::moveToXY(ghostID, edgeID, ghost.laneIndex, ghost.vehX, ghost.vehY, ghost.angle, 2);

    Vehicle::setSpeed(ghostID, ghost.vehSpeed);
    //Vehicle::setAcceleration(ghostID, ghost.acceleration, deltaT);
}

void manageIncomingGhostVehicles(
    const std::vector<std::vector<VehicleInfoMpi>>& incomingGhostVehicles,
    int currentStep,
    std::unordered_map<std::string, VehicleInfoMpi>& ghostMap,
    std::unordered_map<std::string, int>& ghostLastUpdatedStep
) {
    for (const auto& ghostsFromRank : incomingGhostVehicles) {
        for (const VehicleInfoMpi& ghost : ghostsFromRank) {
            std::string vehicleID = ghost.vehicleID;

            ghostMap[vehicleID] = ghost;
            ghostLastUpdatedStep[vehicleID] = currentStep;

            applyGhostToSUMO(ghost);

            // std::cout
            //     << "[step " << currentStep << "] " << "applied ghost to SUMO | id=ghost_" << vehicleID << " | edge=" << ghost.edgeID << " | x=" 
            //     << ghost.vehX << " | y=" << ghost.vehY << std::endl;
        }
    }
}

void removeStaleGhostsFromSUMO(
    int currentStep,
    int ghostTimeout,
    std::unordered_map<std::string, VehicleInfoMpi>& ghostMap,
    std::unordered_map<std::string, int>& ghostLastUpdatedStep
) {
    std::vector<std::string> vehiclesToRemove;

    for (const auto& pair : ghostLastUpdatedStep) {
        if (currentStep - pair.second > ghostTimeout) {
            vehiclesToRemove.push_back(pair.first);
        }
    }

    for (const std::string& vehicleID : vehiclesToRemove) {
        std::string ghostID = makeGhostVehicleID(vehicleID);

        std::vector<std::string> vehicleIDs = Vehicle::getIDList();

        if (idExists(vehicleIDs, ghostID)) {
            Vehicle::remove(ghostID);
        }

        ghostMap.erase(vehicleID);
        ghostLastUpdatedStep.erase(vehicleID);

        // std::cout
        //     << "[step " << currentStep << "] " << "removed stale ghost from SUMO | id=" << ghostID << std::endl;
    }
}