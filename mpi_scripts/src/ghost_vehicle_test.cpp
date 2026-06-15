// Purpose: Local non-MPI test for ghost insertion, update, and stale cleanup behavior.
// Written by Lucian with Antoni

#include <iostream>
#include <unordered_map>
#include <string>
#include "mpi_structs.h"
                
int main() {
    // ghostVehicles stores the actual ghost vehicle data
    //   - Key -> vehicleId 
    std::unordered_map<std::string, VehicleInfoMpi> ghostVehicles;
    
    // ghostLastUpdatedStep stores the last simulation step when that ghost was received
    //   - example: "veh123" -> 12 means: veh123 was last updated at simulation step 12
    std::unordered_map<std::string, int> ghostLastUpdatedStep;

    int currentStep = 10;
    int ghostTimeout = 3;

    VehicleInfoMpi ghost1(10.0, 20.0, 30.0, 15.0, 1.0, 0,"veh123", "route123", "0to1");

    VehicleInfoMpi ghost2(40.0, 50.0, 25.0, 90.0, 1.0, 1, "veh456", "route456", "0to1");

    std::cout << "Adding ghost vehicles..." << std::endl;

    updateGhostVehicle(ghost1, currentStep, ghostVehicles, ghostLastUpdatedStep);
    updateGhostVehicle(ghost2, currentStep, ghostVehicles, ghostLastUpdatedStep);

    std::cout << "Ghost count after adding: "
              << ghostVehicles.size()
              << std::endl;

    currentStep = 12;

    VehicleInfoMpi updatedGhost1(
        15.0, 25.0, 32.0, 20.0, 2.0, 0,
        "veh123", "route123", "0to1"
    );

    std::cout << "Updating ghost veh123..." << std::endl;

    updateGhostVehicle(updatedGhost1, currentStep, ghostVehicles, ghostLastUpdatedStep);

    std::cout << "veh123 after update: "
              << vehicleInfoMpi2String(&ghostVehicles["veh123"])
              << std::endl;

    currentStep = 15;

    std::cout << "Removing stale ghosts..." << std::endl;

    removeStaleGhosts(
        currentStep,
        ghostTimeout,
        ghostVehicles,
        ghostLastUpdatedStep
    );

    std::cout << "Ghost count after cleanup: "
              << ghostVehicles.size()
              << std::endl;

    for (const auto& pair : ghostVehicles) {
        std::cout << "Remaining ghost: "
                  << vehicleInfoMpi2String(&pair.second)
                  << std::endl;
    }

    return 0;
}