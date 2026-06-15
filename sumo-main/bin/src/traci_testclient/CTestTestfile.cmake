# CMake generated Testfile for 
# Source directory: /Users/antonilazewski/Documents/Year_2/group-3-hpc/sumo-main/src/traci_testclient
# Build directory: /Users/antonilazewski/Documents/Year_2/group-3-hpc/sumo-main/bin/src/traci_testclient
# 
# This file includes the relevant testing commands required for 
# testing this directory and lists subdirectories to be tested as well.
add_test([=[libsumotest]=] "/Users/antonilazewski/Documents/Year_2/group-3-hpc/sumo-main/bin/testlibsumo")
set_tests_properties([=[libsumotest]=] PROPERTIES  _BACKTRACE_TRIPLES "/Users/antonilazewski/Documents/Year_2/group-3-hpc/sumo-main/src/traci_testclient/CMakeLists.txt;20;add_test;/Users/antonilazewski/Documents/Year_2/group-3-hpc/sumo-main/src/traci_testclient/CMakeLists.txt;0;")
add_test([=[libsumostatictest]=] "/Users/antonilazewski/Documents/Year_2/group-3-hpc/sumo-main/bin/testlibsumostatic")
set_tests_properties([=[libsumostatictest]=] PROPERTIES  _BACKTRACE_TRIPLES "/Users/antonilazewski/Documents/Year_2/group-3-hpc/sumo-main/src/traci_testclient/CMakeLists.txt;31;add_test;/Users/antonilazewski/Documents/Year_2/group-3-hpc/sumo-main/src/traci_testclient/CMakeLists.txt;0;")
add_test([=[libtracitest]=] "/Users/antonilazewski/Documents/Year_2/group-3-hpc/sumo-main/bin/testlibtraci" "/Users/antonilazewski/Documents/Year_2/group-3-hpc/sumo-main/bin/sumo" "-c" "/Users/antonilazewski/Documents/Year_2/group-3-hpc/sumo-main/docs/examples/sumo/hokkaido/test.sumocfg")
set_tests_properties([=[libtracitest]=] PROPERTIES  _BACKTRACE_TRIPLES "/Users/antonilazewski/Documents/Year_2/group-3-hpc/sumo-main/src/traci_testclient/CMakeLists.txt;38;add_test;/Users/antonilazewski/Documents/Year_2/group-3-hpc/sumo-main/src/traci_testclient/CMakeLists.txt;0;")
