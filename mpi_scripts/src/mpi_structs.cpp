// Purpose: Defines the MPI vehicle datatype, blocking/non-blocking vehicle transfer helpers, and ghost map utilities.
// Written by Lucian and Antoni

#include "mpi_structs.h"
#include "mpi.h"
#include <vector>
#include <unordered_map>

VehicleInfoMpi dummyVehicleInfo1(){
    double vehX = 10.0;
    double vehY = 20.0;
    double vehSpeed = 30.0;
    double angle = 15.0;
    double acc = 5.0;
    char laneIdx = 0;
    char vehicleID[20] = "veh123";
    char routeID[20] = "route123";
    char edgeID[20] = "0to1";
    return VehicleInfoMpi(vehX, vehY, vehSpeed, angle, acc, laneIdx, vehicleID, routeID, edgeID);
}


/**
 * Creates a custom MPI Datatype for VehicleInfoMpi struct 
 */
void createVehicleInfoMpiDatatype(MPI_Datatype* vehicle_info_mpi_type){
    int lengths[] = {1,1,1,1,1,1,20,20,20};
    MPI_Aint displacements[] = {
        offsetof(VehicleInfoMpi, vehX),
        offsetof(VehicleInfoMpi, vehY),
        offsetof(VehicleInfoMpi, vehSpeed),
        offsetof(VehicleInfoMpi, angle),
        offsetof(VehicleInfoMpi, acceleration),
        offsetof(VehicleInfoMpi, laneIndex),
        offsetof(VehicleInfoMpi, vehicleID),
        offsetof(VehicleInfoMpi, routeID),
        offsetof(VehicleInfoMpi, edgeID)
    };
    MPI_Datatype types[] = {
        MPI_DOUBLE,
        MPI_DOUBLE,
        MPI_DOUBLE,
        MPI_DOUBLE,
        MPI_DOUBLE,
        MPI_INT,
        MPI_CHAR,
        MPI_CHAR,
        MPI_CHAR
    };
    MPI_Type_create_struct(9, lengths, displacements, types, vehicle_info_mpi_type);
    MPI_Type_commit(vehicle_info_mpi_type);
}

std::string vehicleInfoMpi2String(const VehicleInfoMpi* vehInfo){
    return std::to_string(vehInfo->vehX)+","+std::to_string(vehInfo->vehY)+","+std::to_string(vehInfo->vehSpeed)+","+
        std::to_string(vehInfo->angle)+","+std::to_string(vehInfo->acceleration)+","+vehInfo->routeID+","+
        std::to_string(vehInfo->laneIndex)+","+vehInfo->edgeID+","+vehInfo->vehicleID;
}


void sendVehicleBatch(
    const std::vector<VehicleInfoMpi>& vehicles,
    int destinationRank,
    MPI_Datatype vehicleInfoType
) {
    int count = static_cast<int>(vehicles.size());

    // First we send how many vehicles are coming
    MPI_Send(&count, 1, MPI_INT, destinationRank, TAG_VEHICLE_TRANSFER_COUNT, MPI_COMM_WORLD);

    // Then we send the actual vehicles information
    if (count > 0) {
        MPI_Send(vehicles.data(), count, vehicleInfoType, destinationRank, TAG_VEHICLE_TRANSFER_DATA, MPI_COMM_WORLD);
    }
}

std::vector<VehicleInfoMpi> receiveVehicleBatch(
    int sourceRank,
    MPI_Datatype vehicleInfoType
) {
    int count = 0;

    // First receive how many vehicles are coming
    MPI_Recv(&count, 1, MPI_INT, sourceRank, TAG_VEHICLE_TRANSFER_COUNT, MPI_COMM_WORLD, MPI_STATUS_IGNORE);

    std::vector<VehicleInfoMpi> vehicles(count);

    if (count > 0) {
        MPI_Recv(vehicles.data(), count, vehicleInfoType, sourceRank, TAG_VEHICLE_TRANSFER_DATA, MPI_COMM_WORLD, MPI_STATUS_IGNORE);
    }

    return vehicles;
}

// Have to add int count as an argument
// Right now we are risking a dangling reference
void iSendVehicleBatch(
    const std::vector<VehicleInfoMpi>& vehicles,
    int destinationRank,
    MPI_Datatype vehicleInfoType,
    int countTag,
    int dataTag,
    int* count,
    MPI_Request* reqs
) {
    *count = static_cast<int>(vehicles.size());

    // First we send how many vehicles are coming
    MPI_Isend(count, 1, MPI_INT, destinationRank, countTag, MPI_COMM_WORLD, &reqs[0]);

    // Then we send the actual vehicles information
    if (*count > 0) {
        MPI_Isend(vehicles.data(), *count, vehicleInfoType, destinationRank, dataTag, MPI_COMM_WORLD, &reqs[1]);
    }
    else {
        reqs[1] = MPI_REQUEST_NULL;
    }
}

// std::vector<VehicleInfoMpi> iReceiveVehicleBatch(
//     int sourceRank,
//     MPI_Datatype vehicleInfoType,
//     int* count,
//     MPI_Request* reqs
// ) {
//     int count = 0;

//     // First receive how many vehicles are coming
//     MPI_Irecv(&count, 1, MPI_INT, sourceRank, TAG_VEHICLE_TRANSFER_COUNT, MPI_COMM_WORLD, &reqs[0]);

//     std::vector<VehicleInfoMpi> vehicles(*count);

//     if (count > 0) {
//         MPI_Irecv(vehicles.data(), *count, vehicleInfoType, sourceRank, TAG_VEHICLE_TRANSFER_DATA, MPI_COMM_WORLD, &reqs[1]);
//     }
//     else {
//         reqs[1] = MPI_REQUEST_NULL;
//     }

//     return vehicles;
// }


// We have to return iSendBatch so that there is so that the counts vector is still alive
// Then we can safely use MPI_Isend call
iSendBatch sendAllVehicleBatches(
    const std::vector<std::vector<VehicleInfoMpi>>& partitionsWithVehicles,
    int senderRank,
    MPI_Datatype vehicleInfoType,
    int countTag,
    int dataTag,
    const std::vector<int>& partitionCounts
){
    int worldSize = partitionsWithVehicles.size();
    iSendBatch batch;
    batch.requests.assign(worldSize*2, MPI_REQUEST_NULL);
    batch.counts.resize(worldSize);


    for(int i = 0; i < worldSize; i++){
        if(partitionCounts[i]>0 && i != senderRank){
            iSendVehicleBatch(partitionsWithVehicles[i], i, vehicleInfoType, countTag, dataTag, &batch.counts[i], &batch.requests[2*i]);
        }
    }
    return batch;
}

// Receive counts first, then allocates correctly sized buffers for incoming vehicle payloads. 
std::vector<std::vector<VehicleInfoMpi>> receiveAllVehicleBatches(
    int recvRank,
    int worldSize,
    MPI_Datatype vehicleInfoType,
    int countTag,
    int dataTag,
    const std::vector<int>& partitionCounts
){
    std::vector<int> counts(worldSize, 0);
    std::vector<MPI_Request> countsRequests(worldSize);
    countsRequests[recvRank] = MPI_REQUEST_NULL;

    for(int i = 0; i < worldSize; i++){
        if(partitionCounts[i]>0 && i != recvRank){
            MPI_Irecv(&counts[i], 1, MPI_INT, i, countTag, MPI_COMM_WORLD, &countsRequests[i]);
            // iReceiveVehicleBatch(i, vehicleInfoType, );
        } else{
            countsRequests[i] = MPI_REQUEST_NULL;
        }
    }

    MPI_Waitall(worldSize, countsRequests.data(), MPI_STATUS_IGNORE);

    std::vector<std::vector<VehicleInfoMpi>> vehicleInfos(worldSize);
    std::vector<MPI_Request> vehicleRequests(worldSize, MPI_REQUEST_NULL);

    for(int i = 0; i < worldSize; i++){
        if (partitionCounts[i]>0 && counts[i] > 0) {
            vehicleInfos[i].resize(counts[i]);
            MPI_Irecv(vehicleInfos[i].data(), counts[i], vehicleInfoType, i, dataTag, MPI_COMM_WORLD, &vehicleRequests[i]);
        }
        else {
            vehicleRequests[i] = MPI_REQUEST_NULL;
        }
    }
    MPI_Waitall(worldSize, vehicleRequests.data(), MPI_STATUS_IGNORE);
    return vehicleInfos;
}


/**
 * How iSend functions should be used in the end:
 * - Generate a vector with VehicliInfoMpi that will be send
 * - Call sendAllVehicleBatches, store the output iSendBatch in a variable
 * - Call receivieAllVehicleBatches
 * - Call MPI_Waitall() and pass iSendBatch.requests from step 2
 * 
 */


void updateGhostVehicle(
    const VehicleInfoMpi& vehicle,
    int currentStep,
    std::unordered_map<std::string, VehicleInfoMpi>& ghostVehicles,
    std::unordered_map<std::string, int>& ghostLastUpdatedStep
){
    std:: string vehicleId = vehicle.vehicleID;
    // If the ghost already exists, overwrite it. If not, instert it
    ghostVehicles[vehicleId] = vehicle;
    ghostLastUpdatedStep[vehicleId] = currentStep;
}

void removeStaleGhosts(
    int currentStep,
    int ghostTimeout,
    std::unordered_map<std::string, VehicleInfoMpi>& ghostVehicles,
    std::unordered_map<std::string, int>& ghostLastUpdateStep
) {
    for(auto it = ghostLastUpdateStep.begin(); it != ghostLastUpdateStep.end();){
        const std::string& vehicleId = it -> first;
        int lastUpdate = it -> second;

        //If ghost was not updated recently, we remove it.
        if(currentStep - lastUpdate > ghostTimeout){
            ghostVehicles.erase(vehicleId);
            it = ghostLastUpdateStep.erase(it);
        } else {
            ++it;
        }
    }
}

void sendGhostBatch(
    const std::vector<VehicleInfoMpi>& ghosts,
    int destinationRank,
    MPI_Datatype vehicleInfoType
) {
    int count = static_cast<int>(ghosts.size());

    // First we send how many ghost vehicles are coming
    MPI_Send(&count, 1, MPI_INT, destinationRank, TAG_GHOST_UPDATE_COUNT, MPI_COMM_WORLD);

    // Then we send the actual ghost vehicles information
    if (count > 0) {
        MPI_Send(ghosts.data(), count, vehicleInfoType, destinationRank, TAG_GHOST_UPDATE_DATA, MPI_COMM_WORLD);
    }
}

std::vector<VehicleInfoMpi> receiveGhostBatch(
    int sourceRank,
    MPI_Datatype vehicleInfoType
) {
    int count = 0;

    // First receive how many ghost vehicles are coming
    MPI_Recv(&count, 1, MPI_INT, sourceRank, TAG_GHOST_UPDATE_COUNT, MPI_COMM_WORLD, MPI_STATUS_IGNORE);

    std::vector<VehicleInfoMpi> ghosts(count);

    if (count > 0) {
        MPI_Recv(ghosts.data(), count, vehicleInfoType, sourceRank, TAG_GHOST_UPDATE_DATA, MPI_COMM_WORLD, MPI_STATUS_IGNORE);
    }

    return ghosts;
}


