// Purpose: Early MPI/libsumo prototype for reading partition boundaries and printing incoming edge mapping
// Written by Antoni

#include <iostream>
#include <mpi.h>
#include <libsumo/libsumo.h>
#include <nlohmann/json.hpp>
#include <string>
#include <vector>
#include "json_helper.h"
#include "mpi_structs.h"

using namespace libsumo;
using json = nlohmann::json;

std::vector<std::vector<std::string>> generatePartition2EdgeVectorMaping(std::vector<EdgeMpi>* edgeVector, int size){
    std::vector<std::vector<std::string>> maping(size);
    for(auto& edge : *edgeVector){
        maping.at(edge.partitionIdx).emplace_back(edge.edgeID);
    }
    return maping;
};


/** 
 * TODO:
 * - implement communication without ghost updates for arbitrary number of ranks:
 * - add ghost updates
 * - general idea:
 *      - at each step, check vehicles on border edges
 *      - if vehicle not in ghost vehicles, add it to ghosts and send it over
 *      - upon receiving ghost update, change vehicle state
 *      - if ghost isn't the last vehicle, remove it 
 *      - remove a ghost when it is at the end of the edge/lane
 * - for efficiency - always use the same vector for storing received vehicles (pass pointer, use std::vector::clean())
 * - 
 */

int main(int argc, char** argv){
    MPI_Init(&argc, &argv);
    int rank;
    int size;

    MPI_Comm_rank(MPI_COMM_WORLD, &rank);
    MPI_Comm_size(MPI_COMM_WORLD, &size);

    std::string network_dir = "test_network";
    std::string simulation_cfg = network_dir+"/"+"simulation_" + std::to_string(rank)+ ".sumocfg";
    std::string partition_json_path = network_dir+"/"+"partition.json";
    json data = readData(partition_json_path);
    std::vector<EdgeMpi> incomingEdges = getIncomingEdges(&data, rank);
    std::vector<EdgeMpi> outgoingEdges = getOutgoingEdges(&data, rank);
    // Simulation::start({"sumo-gui", "-c", simulation_cfg});
    // for (int i = 0; i < 1000; i++) {
    //     Simulation::step();
    // }
    // Simulation::close();

    std::vector<std::vector<std::string>> incomingEdgeMaping = generatePartition2EdgeVectorMaping(&incomingEdges, size);
    for(int i = 0; i < size; i++){
        std::cout << "Now showing for partition idx : " << i << std::endl;  
        for(auto& edgeID : incomingEdgeMaping.at(i)){
            std::cout << "EdgeID : " << edgeID << std::endl;
        }
    }
    // int received;

    // if(rank == 0){
    //     MPI_Send(&rank, 1, MPI_INT, 1, 0, MPI_COMM_WORLD);
    //     MPI_Recv(&received, 1, MPI_INT, 1, 0, MPI_COMM_WORLD, MPI_STATUS_IGNORE);
    // } else {
    //     MPI_Send(&rank, 1, MPI_INT, 0, 0, MPI_COMM_WORLD);
    //     MPI_Recv(&received, 1, MPI_INT, 0, 0, MPI_COMM_WORLD, MPI_STATUS_IGNORE);
    // }std::cout << "Received a message from rank" <<  received << std::endl;
    MPI_Finalize();
    return 0;
}