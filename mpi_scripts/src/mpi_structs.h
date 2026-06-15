// Purpose: Shared MPI datastructures for both normal vehicles and ghost,
// Written by Antoni and Lucian

#ifndef MPI_STRUCTS_H
#define MPI_STRUCTS_H
#include <string>
#include <mpi.h>
#include <cstring>
#include <cstddef>
#include <vector>
#include <unordered_map>

struct EdgeMpi {
    std::string edgeID;
    int partitionIdx;
    EdgeMpi(std::string id, int idx) : edgeID(id), partitionIdx(idx) {}
};

struct iSendBatch {
    std::vector<MPI_Request> requests;
    std::vector<int> counts;
};

enum MpiMessageTag {
    TAG_VEHICLE_TRANSFER_COUNT = 100,
    TAG_VEHICLE_TRANSFER_DATA = 101,

    TAG_GHOST_UPDATE_COUNT = 200,
    TAG_GHOST_UPDATE_DATA = 201
};


struct VehicleInfoMpi {
    double vehX;
    double vehY;
    double vehSpeed;
    double angle;
    double acceleration;
    int laneIndex;
    //  To prevent string truncation when creating ghost_vehicles
    //  I changed max sized from 16 to 64.
    char vehicleID[20];
    char routeID[20];
    char edgeID[20];

    VehicleInfoMpi() = default;

    VehicleInfoMpi(double x, double y, double speed, double ang, double acc, int lane, 
                    const char* id, const char* route, const char* edge) 
        : vehX(x), vehY(y), vehSpeed(speed), angle(ang), acceleration(acc), laneIndex(lane) {
        
        std::strncpy(vehicleID, id, sizeof(vehicleID) - 1);
        vehicleID[sizeof(vehicleID) - 1] = '\0';

        std::strncpy(routeID, route, sizeof(routeID) - 1);
        routeID[sizeof(routeID) - 1] = '\0';

        std::strncpy(edgeID, edge, sizeof(edgeID) - 1);
        edgeID[sizeof(edgeID) - 1] = '\0';
    }
};
VehicleInfoMpi dummyVehicleInfo1();

void createVehicleInfoMpiDatatype(MPI_Datatype* vehicle_info_mpi_type);

std::string vehicleInfoMpi2String(const VehicleInfoMpi* vehInfo);

void sendVehicleBatch(
    const std::vector<VehicleInfoMpi>& vehicles,
    int destinationRank,
    MPI_Datatype vehicleInfoType
);

std::vector<VehicleInfoMpi> receiveVehicleBatch(
    int sourceRank,
    MPI_Datatype vehicleInfoType
);

void iSendVehicleBatch(
    const std::vector<VehicleInfoMpi>& vehicles,
    int destinationRank,
    MPI_Datatype vehicleInfoType,
    int countTag,
    int dataTag,
    int* count,
    MPI_Request* reqs
);

// std::vector<VehicleInfoMpi> iReceiveVehicleBatch(
//     int sourceRank,
//     MPI_Datatype vehicleInfoType
// );

iSendBatch sendAllVehicleBatches(
    const std::vector<std::vector<VehicleInfoMpi>>& partitionsWithVehicles,
    int senderRank,
    MPI_Datatype vehicleInfoType,
    int countTag,
    int dataTag,
    const std::vector<int>& partitionCounts
);

std::vector<std::vector<VehicleInfoMpi>> receiveAllVehicleBatches(
    int recvRank,
    int worldSize,
    MPI_Datatype vehicleInfoType,
    int countTag,
    int dataTag,
    const std::vector<int>& partitionCounts
);

// Working with Ghost Vehicles:
void updateGhostVehicle(
    const VehicleInfoMpi& vehicle,
    int currentStep,
    std::unordered_map<std::string, VehicleInfoMpi>& ghostVehicle,
    std::unordered_map<std::string, int>& ghostLastUpdatedStep
);

void removeStaleGhosts(
    int currentStep,
    int ghostTimeout,
    std::unordered_map<std::string, VehicleInfoMpi>& ghostVehicles,
    std::unordered_map<std::string, int>& ghostLastUpdateStep
);

void sendGhostBatch(
    const std::vector<VehicleInfoMpi>& ghosts,
    int destinationRank,
    MPI_Datatype vehicleInfoType
);

std::vector<VehicleInfoMpi> receiveGhostBatch(
    int sourceRank,
    MPI_Datatype vehicleInfoType
);

#endif