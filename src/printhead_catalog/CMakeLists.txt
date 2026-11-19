cmake_minimum_required(VERSION 3.8)
project(printhead_catalog NONE)
find_package(ament_cmake REQUIRED)

# Absolute path of <workspace>/third_party, where scripts/fetch_third_party_heads.sh puts meshes.
# Head YAMLs reference third-party meshes relative to this folder; it is never installed or copied.
get_filename_component(PRINTHEAD_THIRD_PARTY_DIR "${CMAKE_CURRENT_SOURCE_DIR}/../../third_party" ABSOLUTE)
configure_file(config/paths.yaml.in ${CMAKE_CURRENT_BINARY_DIR}/paths.yaml @ONLY)

install(DIRECTORY config/heads DESTINATION share/${PROJECT_NAME}/config)
install(FILES ${CMAKE_CURRENT_BINARY_DIR}/paths.yaml DESTINATION share/${PROJECT_NAME}/config)
ament_package()
