// Purpose: Two-rank integration test for sending ghost vehicle batches and pruning stale ghost state.
// Wrote by Lucian with Antoni


#include <mpi.h>
#include <iostream>
#include <vector>
#include <unordered_map>
#include <string>
#include "mpi_structs.h"

int main(int argc, char** argv) {
    MPI_Init(&argc, &argv);

    int rank, size;

    MPI_Comm_rank(MPI_COMM_WORLD, &rank);
    MPI_Comm_size(MPI_COMM_WORLD, &size);

    if (size != 2) {
        if (rank == 0) {
            std::cout << "Please run with exactly 2 processes." << std::endl;
        }

        MPI_Finalize();
        return 0;
    }

    MPI_Datatype MPI_VEHICLE_INFO;
    createVehicleInfoMpiDatatype(&MPI_VEHICLE_INFO);

    std::unordered_map<std::string, VehicleInfoMpi> ghostVehicles;
    std::unordered_map<std::string, int> ghostLastUpdatedStep;

    int currentStep = 10;
    int ghostTimeout = 3;

    if (rank == 0) {
        std::vector<VehicleInfoMpi> ghostsToSend;

        ghostsToSend.emplace_back(10.0, 20.0, 30.0, 15.0, 1.0, 0,"veh123", "route123", "0to1");

        ghostsToSend.emplace_back(40.0, 50.0, 25.0, 90.0, 1.0, 1, "veh456", "route456", "0to1");

        std::cout << "Rank 0 sending ghost batch..." << std::endl;

        sendGhostBatch(
            ghostsToSend,
            1,
            MPI_VEHICLE_INFO
        );
    }

    if (rank == 1) {
        std::cout << "Rank 1 receiving ghost batch..." << std::endl;

        std::vector<VehicleInfoMpi> receivedGhosts =
            receiveGhostBatch(
                0,
                MPI_VEHICLE_INFO
            );

        std::cout << "Rank 1 received "
                  << receivedGhosts.size()
                  << " ghost vehicles."
                  << std::endl;

        for (const auto& ghost : receivedGhosts) {
            updateGhostVehicle(
                ghost,
                currentStep,
                ghostVehicles,
                ghostLastUpdatedStep
            );
        }

        std::cout << "Rank 1 ghost storage now has "
                  << ghostVehicles.size()
                  << " vehicles."
                  << std::endl;

        for (const auto& pair : ghostVehicles) {
            std::cout << "Stored ghost: "
                      << vehicleInfoMpi2String(&pair.second)
                      << std::endl;
        }

        currentStep = 15;

        removeStaleGhosts(
            currentStep,
            ghostTimeout,
            ghostVehicles,
            ghostLastUpdatedStep
        );

        std::cout << "After cleanup, Rank 1 ghost storage has "
                  << ghostVehicles.size()
                  << " vehicles."
                  << std::endl;
    }

    MPI_Type_free(&MPI_VEHICLE_INFO);

    MPI_Finalize();

    return 0;
}