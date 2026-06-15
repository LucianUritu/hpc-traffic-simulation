// Purpose: Three-rank test for non-blocking all-to-all style vehicle batch exchange.
// Written by Antoni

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

    if (size != 3) {
        if (rank == 0) {
            std::cout << "Please run with exactly 3 processes." << std::endl;
        }

        MPI_Finalize();
        return 0;
    }

    MPI_Datatype MPI_VEHICLE_INFO;
    createVehicleInfoMpiDatatype(&MPI_VEHICLE_INFO);

    double start_time;
    double finish_time;

    if (rank == 0) {
        start_time = MPI_Wtime();
        std::vector<std::vector<VehicleInfoMpi>> partitionsWithVehicles (size);
        std::vector<int> outgoingCounts = {0, 1, 1};
        std::vector<int> incomingCounts = {0, 1, 0};

        partitionsWithVehicles[1].emplace_back(10.0, 20.0, 30.0, 15.0, 1.0, 0,"veh123", "route123", "0to1");

        partitionsWithVehicles[1].emplace_back(40.0, 50.0, 25.0, 90.0, 1.0, 1, "veh456", "route456", "0to1");

        partitionsWithVehicles[1].emplace_back(70.0, 80.0, 35.0, 180.0, 2.0, 0, "veh789", "route789", "0to1");

        partitionsWithVehicles[2].emplace_back(10.0, 20.0, 30.0, 15.0, 1.0, 0,"veh123", "route123", "0to1");

        partitionsWithVehicles[2].emplace_back(40.0, 50.0, 25.0, 90.0, 1.0, 1, "veh456", "route456", "0to1");

        partitionsWithVehicles[2].emplace_back(70.0, 80.0, 35.0, 180.0, 2.0, 0, "veh789", "route789", "0to1");

        // std::cout << "Rank 0 sending batch..." << std::endl;

        //sendVehicleBatch(vehiclesToSend, 1, MPI_VEHICLE_INFO);
        iSendBatch batch = sendAllVehicleBatches(partitionsWithVehicles, rank, MPI_VEHICLE_INFO, TAG_VEHICLE_TRANSFER_COUNT, TAG_VEHICLE_TRANSFER_DATA, outgoingCounts);

        std::vector<std::vector<VehicleInfoMpi>> receivedVehicles = receiveAllVehicleBatches(rank,size,MPI_VEHICLE_INFO, TAG_VEHICLE_TRANSFER_COUNT, TAG_VEHICLE_TRANSFER_DATA, incomingCounts);

        MPI_Waitall(batch.requests.size(), batch.requests.data(), MPI_STATUS_IGNORE);

        int size = 0;
        for(auto& v : receivedVehicles){
            size += v.size();
        }

        std::cout << "Rank 0 received "<< size<< " vehicles." << std::endl;

    }

    if (rank == 1) {

        std::vector<std::vector<VehicleInfoMpi>> partitionsWithVehicles (size);
        std::vector<int> outgoingCounts = {1, 0, 0};
        std::vector<int> incomingCounts = {1, 0, 1};

        partitionsWithVehicles[0].emplace_back(10.0, 20.0, 30.0, 15.0, 1.0, 0,"veh123", "route123", "0to1");

        partitionsWithVehicles[0].emplace_back(40.0, 50.0, 25.0, 90.0, 1.0, 1, "veh456", "route456", "0to1");

        partitionsWithVehicles[0].emplace_back(70.0, 80.0, 35.0, 180.0, 2.0, 0, "veh789", "route789", "0to1");

        // std::cout << "Rank 1 receiving batch..." << std::endl;

        iSendBatch batch = sendAllVehicleBatches(partitionsWithVehicles, rank, MPI_VEHICLE_INFO, TAG_VEHICLE_TRANSFER_COUNT, TAG_VEHICLE_TRANSFER_DATA, outgoingCounts);

        std::vector<std::vector<VehicleInfoMpi>> receivedVehicles = receiveAllVehicleBatches(rank,size,MPI_VEHICLE_INFO, TAG_VEHICLE_TRANSFER_COUNT, TAG_VEHICLE_TRANSFER_DATA, incomingCounts);

        MPI_Waitall(batch.requests.size(), batch.requests.data(), MPI_STATUS_IGNORE);

        int size = 0;
        for(auto& v : receivedVehicles){
            size += v.size();
        }

        std::cout << "Rank 1 received "<< size<< " vehicles." << std::endl;
        // std::vector<VehicleInfoMpi> receivedVehicles = receiveVehicleBatch(0, MPI_VEHICLE_INFO);

        // std::cout << "Rank 1 received "<< receivedVehicles.size()<< " vehicles."<< std::endl;

        // for (const auto& vehicle : receivedVehicles) {
        //     std::cout << vehicleInfoMpi2String(&vehicle) << std::endl;
        // }
    }

    if (rank == 2) {
        std::vector<std::vector<VehicleInfoMpi>> partitionsWithVehicles (size);
        std::vector<int> outgoingCounts = {0, 1, 0};
        std::vector<int> incomingCounts = {1, 0, 0};

        partitionsWithVehicles[1].emplace_back(10.0, 20.0, 30.0, 15.0, 1.0, 0,"veh123", "route123", "0to1");

        partitionsWithVehicles[1].emplace_back(40.0, 50.0, 25.0, 90.0, 1.0, 1, "veh456", "route456", "0to1");

        partitionsWithVehicles[1].emplace_back(70.0, 80.0, 35.0, 180.0, 2.0, 0, "veh789", "route789", "0to1");


        iSendBatch batch = sendAllVehicleBatches(partitionsWithVehicles, rank, MPI_VEHICLE_INFO, TAG_VEHICLE_TRANSFER_COUNT, TAG_VEHICLE_TRANSFER_DATA, outgoingCounts);

        std::vector<std::vector<VehicleInfoMpi>> receivedVehicles = receiveAllVehicleBatches(rank,size,MPI_VEHICLE_INFO, TAG_VEHICLE_TRANSFER_COUNT, TAG_VEHICLE_TRANSFER_DATA, incomingCounts);

        MPI_Waitall(batch.requests.size(), batch.requests.data(), MPI_STATUS_IGNORE);

        int size = 0;
        for(auto& v : receivedVehicles){
            size += v.size();
        }

        std::cout << "Rank 2 received "<< size<< " vehicles." << std::endl;

    }
    MPI_Barrier(MPI_COMM_WORLD);
    if(rank == 0){
        finish_time = MPI_Wtime();
        std::cout<<"Done in "<<finish_time - start_time<<" s"<<std::endl;
    }

    MPI_Type_free(&MPI_VEHICLE_INFO);

    MPI_Finalize();

    return 0;
}