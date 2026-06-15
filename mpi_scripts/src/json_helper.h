// Purpose: Declaration for JSON parsing helpers used by the MPI partition runner.
// Written by Antoni

#ifndef JSON_HELPER_H
#define JSON_HELPER_H

#include <iostream>
#include <nlohmann/json.hpp>
#include <fstream>
#include <vector>
#include <typeinfo>
#include <string>
#include "mpi_structs.h"
#include <unordered_map>
#include <filesystem>

nlohmann::json readData(std::string json_path);
std::vector<EdgeMpi> getIncomingEdges(nlohmann::json* json_data, int partitionIdx);
std::vector<EdgeMpi> getOutgoingEdges(nlohmann::json* json_data, int partitionIdx);
std::unordered_map<std::string, std::string> getConfigFileContents(
    const std::string& json_path, const nlohmann::json& json_data, int partitionIdx);
void saveJsonFile(nlohmann::json* json_data, std::string dir, std::string name);
int getPortNumberGUI(nlohmann::json* json_data, int partitionIdx);
#endif