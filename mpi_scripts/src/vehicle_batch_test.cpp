// Purpose: Two-rank test for blocking batch transfer of multiple VehicleInfoMpi records
// Written by Lucian and Antoni

#include <mpi.h>
#include <iostream>
#include <vector>
#include "mpi_structs.h"

int main(int argc, char** argv) {
    MPI_Init(&argc, &argv);

    int rank;
    int size;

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

    if (rank == 0) {
        std::vector<VehicleInfoMpi> vehiclesToSend;

        vehiclesToSend.emplace_back(10.0, 20.0, 30.0, 15.0, 1.0, 0,"veh123", "route123", "0to1");

        vehiclesToSend.emplace_back(40.0, 50.0, 25.0, 90.0, 1.0, 1, "veh456", "route456", "0to1");

        vehiclesToSend.emplace_back(70.0, 80.0, 35.0, 180.0, 2.0, 0, "veh789", "route789", "0to1");

        std::cout << "Rank 0 sending batch..." << std::endl;

        sendVehicleBatch(vehiclesToSend, 1, MPI_VEHICLE_INFO);
    }

    if (rank == 1) {
        std::cout << "Rank 1 receiving batch..." << std::endl;

        std::vector<VehicleInfoMpi> receivedVehicles = receiveVehicleBatch(0, MPI_VEHICLE_INFO);

        std::cout << "Rank 1 received "<< receivedVehicles.size()<< " vehicles."<< std::endl;

        for (const auto& vehicle : receivedVehicles) {
            std::cout << vehicleInfoMpi2String(&vehicle) << std::endl;
        }
    }

    MPI_Type_free(&MPI_VEHICLE_INFO);

    MPI_Finalize();

    return 0;
}