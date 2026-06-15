# CMake generated Testfile for 
# Source directory: /Users/antonilazewski/Documents/Year_2/group-3-hpc/sumo-main
# Build directory: /Users/antonilazewski/Documents/Year_2/group-3-hpc/sumo-main/bin
# 
# This file includes the relevant testing commands required for 
# testing this directory and lists subdirectories to be tested as well.
add_test([=[exampletest]=] "/opt/anaconda3/bin/python3.12" "/Users/antonilazewski/Documents/Year_2/group-3-hpc/sumo-main/docs/examples/runAll.py")
set_tests_properties([=[exampletest]=] PROPERTIES  _BACKTRACE_TRIPLES "/Users/antonilazewski/Documents/Year_2/group-3-hpc/sumo-main/CMakeLists.txt;1000;add_test;/Users/antonilazewski/Documents/Year_2/group-3-hpc/sumo-main/CMakeLists.txt;0;")
subdirs("src")
subdirs("unittest")
