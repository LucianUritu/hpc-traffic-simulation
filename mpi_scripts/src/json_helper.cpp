// Purpose: Loads partition/config JSON and converts voundary edge metadata into MPI helper structs.
// Written by Antoni

#include "json_helper.h"

using json = nlohmann::json;
int currentPartition = 0;

json readData(std::string json_path){
    std::ifstream file(json_path);
    json data;
    file >> data;
    return data;
}

std::vector<EdgeMpi> getIncomingEdges(json* json_data, int partitionIdx){
    std::vector<EdgeMpi> incoming;

    try{
        for(auto& edge : (*json_data)["partitionInfoList"][partitionIdx]["incomingEdges"]){
            incoming.emplace_back(EdgeMpi(edge["edgeID"].get<std::string>(), edge["fromPartitionIdx"].get<int>()));
        }
    }
    
    catch (const nlohmann::json::type_error& e) {
        std::cerr << "JSON type error: " << e.what() << "\n";
    } catch (const nlohmann::json::out_of_range& e) {
        std::cerr << "JSON key not found: " << e.what() << "\n";
    } catch (const std::exception& e) {
        std::cerr << "Unexpected error: " << e.what() << "\n";
    }
    return incoming;
}

std::vector<EdgeMpi> getOutgoingEdges(json* json_data, int partitionIdx){
    std::vector<EdgeMpi> incoming;
    try{
    for(auto& edge : (*json_data)["partitionInfoList"][partitionIdx]["outgoingEdges"]){
        incoming.emplace_back(EdgeMpi(edge["edgeID"].get<std::string>(), edge["toPartitionIdx"].get<int>()));
    }
    }
    catch (const nlohmann::json::type_error& e) {
        std::cerr << "JSON type error: " << e.what() << "\n";
    } catch (const nlohmann::json::out_of_range& e) {
        std::cerr << "JSON key not found: " << e.what() << "\n";
    } catch (const std::exception& e) {
        std::cerr << "Unexpected error: " << e.what() << "\n";
    }
    return incoming;
}


// Resolves config-relative paths so each rank can find its own SUMO config and parititon route files
std::unordered_map<std::string, std::string> getConfigFileContents(const std::string& json_path, const json& json_data, int partitionIdx){
    namespace fs = std::filesystem;

    fs::path j_path = json_path;
    fs::path config_root_path = json_data["config_root_path"].get<std::string>();
    fs::path base = fs::absolute(j_path.parent_path());
    try{
        std::string sumocfg_relative = json_data["sumocfg_prefix"].get<std::string>() +"_" +std::to_string(partitionIdx)+".sumocfg";
    std::string route_partition_relative = json_data["route_partition_prefix"].get<std::string>() + "_" +std::to_string(partitionIdx);
    std::string partition_json_relative = json_data["partition_json_relative"].get<std::string>();

    fs::path sumocfg_p = fs::absolute(base / sumocfg_relative);
    fs::path route_partition_p = fs::absolute(base / route_partition_relative);
    fs::path partition_json_p = fs::absolute(base / partition_json_relative);

    return {
        {"sumocfg", sumocfg_p.string()},
        {"route_partition", route_partition_p.string()},
        {"partition_json", partition_json_p.string()},
        {"output_path", base.string()}
    };
    }
    catch (const nlohmann::json::type_error& e) {
        std::cerr << "JSON type error: " << e.what() << "\n";
    } catch (const nlohmann::json::out_of_range& e) {
        std::cerr << "JSON key not found: " << e.what() << "\n";
    } catch (const std::exception& e) {
        std::cerr << "Unexpected error: " << e.what() << "\n";
    }
    
    return {{"sumocfg", ""},
        {"route_partition", ""},
        {"partition_json", ""},
        {"output_path", ""}};
    
}

void saveJsonFile(json* json_data, std::string dir, std::string name){
    std::ofstream file(dir +"/"+ name);
    file<<json_data->dump(4);
}

int getPortNumberGUI(json* json_data, int partitionIdx){
    return (*json_data)[partitionIdx].get<int>();
}
// int main(int argc, char** argv){
//     std::string json_path;
//     if(argc < 2) json_path = "test_network/partition.json";
//     else json_path = argv[1];
//     std::cout<< json_path << std::endl;
//     json data = readData(json_path);
//     std::cout<< "nPartitons is : "<< data["nPartitions"].get<int>() << std::endl;
//     // std::cout<< "incomingEdges are of typ : "<< typeid(data["partitionInfoList"][0]["incomingEdges"]).name() << std::endl;
//     auto incoming0 = getIncomingEdges(&data, 0);
//     for(auto& edge : incoming0){
//         std::cout<< "incomingEdges are : " << edge.edgeID << std::endl;
//     }
//     return 0;
// }