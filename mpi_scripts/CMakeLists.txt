cmake_minimum_required(VERSION 3.10)
project(SumoMpiProject)

set(CMAKE_CXX_STANDARD 17)
set(CMAKE_CXX_STANDARD_REQUIRED ON)

# 0. Set output dir
set(CMAKE_RUNTIME_OUTPUT_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}/bin)

# 1. Resolve SUMO_HOME (Environment or CLI)
if(DEFINED ENV{SUMO_HOME})
    set(SUMO_HOME "$ENV{SUMO_HOME}")
else()
    message(FATAL_ERROR "SUMO_HOME not set. Run 'export SUMO_HOME=...'")
endif()

# 2. Find Dependencies (Xerces-C and MPI)
if(APPLE)
    list(APPEND CMAKE_PREFIX_PATH "/opt/homebrew")
endif()

find_package(XercesC REQUIRED)
find_package(MPI REQUIRED)
find_package(nlohmann_json REQUIRED)

# 3. Setup Include Paths
include_directories(
    ${SUMO_HOME}/src
    ${XercesC_INCLUDE_DIRS}
    ${MPI_CXX_INCLUDE_PATH}
)

# 4. Setup Library Paths (Where your SUMO build lives)
link_directories(${SUMO_HOME}/bin)

add_library(helpers src/json_helper.cpp src/mpi_structs.cpp src/ghost_vehicle_manager.cpp)

# 5. Create Executable
add_executable(my_sumo_mpi 
    src/main.cpp
)

add_executable(mpi_testing
    src/mpi_testing.cpp
)

add_executable(vehicle_batch_test
    src/vehicle_batch_test.cpp)

add_executable(vehicle_send_test
    src/vehicle_send_test.cpp)

add_executable(simple_simulation 
    src/simple_simulation.cpp
)

add_executable(vehicle_i_batch_test
    src/vehicle_i_batch_test.cpp)

# 6. Link Everything
# Use the MPI::MPI_CXX target to handle all flags/libs automatically
#target_link_libraries(my_sumo_mpi 
#    libsumo 
#    ${XercesC_LIBRARIES}
#    MPI::MPI_CXX
#)
target_link_libraries(my_sumo_mpi 
    sumocpp 
    ${XercesC_LIBRARIES}
    MPI::MPI_CXX
    nlohmann_json::nlohmann_json
    helpers
)

target_link_libraries(mpi_testing
    ${XercesC_LIBRARIES}
    MPI::MPI_CXX
    helpers
)

target_link_libraries(vehicle_batch_test 
    ${XercesC_LIBRARIES}
    MPI::MPI_CXX
    helpers
)

target_link_libraries(vehicle_i_batch_test 
    ${XercesC_LIBRARIES}
    MPI::MPI_CXX
    helpers
)

target_link_libraries(vehicle_send_test 
    ${XercesC_LIBRARIES}
    MPI::MPI_CXX
    helpers
)

target_link_libraries(simple_simulation 
    sumocpp 
    ${XercesC_LIBRARIES}
    MPI::MPI_CXX
    nlohmann_json::nlohmann_json
    helpers
)