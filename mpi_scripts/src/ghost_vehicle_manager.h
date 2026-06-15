// Public API for ghost vehicle lifecycle management in the SUMO partition.
// Written by Lucian

#ifndef GHOST_VEHICLE_MANAGER_H
#define GHOST_VEHICLE_MANAGER_H

#include <string>
#include <vector>
#include <unordered_map>

#include "mpi_structs.h"

void manageIncomingGhostVehicles(
    const std::vector<std::vector<VehicleInfoMpi>>& incomingGhostVehicles,
    int currentStep,
    std::unordered_map<std::string, VehicleInfoMpi>& ghostMap,
    std::unordered_map<std::string, int>& ghostLastUpdatedStep
);

void removeStaleGhostsFromSUMO(
    int currentStep,
    int ghostTimeout,
    std::unordered_map<std::string, VehicleInfoMpi>& ghostMap,
    std::unordered_map<std::string, int>& ghostLastUpdatedStep
);

void ensureRouteExists(
    const std::string& routeID,
    const std::string& edgeID
);

#endif