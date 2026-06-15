// Minimal two-rank send/receive test for a single VehicleInfoMPI struct.
// Written by Antoni.

#include <stdio.h>
#include <iostream>
#include <mpi.h>
#include "mpi_structs.h"

void VehicleInfoMpiSendRecv(int rank, int size);

int main(int argc, char** argv){
    MPI_Init(&argc, &argv);
    int rank;
    int size;

    MPI_Comm_rank(MPI_COMM_WORLD, &rank);
    MPI_Comm_size(MPI_COMM_WORLD, &size);


    VehicleInfoMpiSendRecv(rank, size);

    MPI_Finalize();
}

std::string vehicleInfoMpi2String(VehicleInfoMpi* vehInfo){
    return std::to_string(vehInfo->vehX)+","+std::to_string(vehInfo->vehY)+","+std::to_string(vehInfo->vehSpeed)+","+
        std::to_string(vehInfo->angle)+","+std::to_string(vehInfo->acceleration)+","+vehInfo->routeID+","+
        std::to_string(vehInfo->laneIndex)+","+vehInfo->edgeID+","+vehInfo->vehicleID;
}

void VehicleInfoMpiSendRecv(int rank, int size){
    if(size != 2)
    {
        printf("This application is meant to be run with 2 processes.\n");
        MPI_Abort(MPI_COMM_WORLD, EXIT_FAILURE);
    }
    MPI_Datatype MPI_VEHICLE_INFO;
    createVehicleInfoMpiDatatype(&MPI_VEHICLE_INFO);

    if(rank == 0){
        VehicleInfoMpi vehInfoSender = dummyVehicleInfo1();
        std::cout<<"Rank 0 : sending VehicleInfoMpi object to Rank 1..."<<std::endl;
        MPI_Send(&vehInfoSender, 1, MPI_VEHICLE_INFO, 1, 0, MPI_COMM_WORLD);
    }
    else if(rank == 1){
        VehicleInfoMpi vehInfoReceiver = dummyVehicleInfo1();
        std::cout<<"Rank 1 : receiving VehicleInfoMpi object from Rank 0..."<<std::endl;
        MPI_Recv(&vehInfoReceiver, 1, MPI_VEHICLE_INFO, 0, 0, MPI_COMM_WORLD, MPI_STATUS_IGNORE);
        std::cout<< "Rank 1 : recevied struct is "<< vehicleInfoMpi2String(&vehInfoReceiver)<<std::endl;
    }

}