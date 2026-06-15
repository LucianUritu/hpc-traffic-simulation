// Purpose: Two-rank test for direct MPI_Send/MPI_Recv of a single VehicleInfoMpi
// Written by Lucian


#include <mpi.h>
#include <iostream>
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
        VehicleInfoMpi vehicle(10.0, 20.0, 30.0, 15.0, 1.0, 0,"veh123", "route123", "0to1");

        std::cout << "Rank 0 is sending vehicle " << vehicle.vehicleID << std::endl;

        MPI_Send(&vehicle, 1, MPI_VEHICLE_INFO, 1, 0, MPI_COMM_WORLD);
    }

    if (rank == 1) {
        VehicleInfoMpi receivedVehicle;

        std::cout << "Rank 1 is waiting for a vehicle..." << std::endl;

        MPI_Recv(&receivedVehicle, 1, MPI_VEHICLE_INFO, 0, 0, MPI_COMM_WORLD, MPI_STATUS_IGNORE);

        std::cout << "Rank 1 received vehicle:" << std::endl;
        std::cout << "  ID: " << receivedVehicle.vehicleID << std::endl;
        std::cout << "  x: " << receivedVehicle.vehX << std::endl;
        std::cout << "  y: " << receivedVehicle.vehY << std::endl;
        std::cout << "  speed: " << receivedVehicle.vehSpeed << std::endl;
        std::cout << "  angle: " << receivedVehicle.angle << std::endl;
        std::cout << "  acceleration: " << receivedVehicle.acceleration << std::endl;
        std::cout << "  lane: " << receivedVehicle.laneIndex << std::endl;
        std::cout << "  route: " << receivedVehicle.routeID << std::endl;
        std::cout << "  edge: " << receivedVehicle.edgeID << std::endl;
    }

    MPI_Type_free(&MPI_VEHICLE_INFO);

    MPI_Finalize();
    return 0;
}