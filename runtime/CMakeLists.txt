cmake_minimum_required(VERSION 3.20)
project(pipe_gaden_adapter LANGUAGES C CXX)
set(CMAKE_CXX_STANDARD 20)
set(GADEN_SOURCE_DIR "" CACHE PATH "Separately obtained GADEN headers/source")
set(GADEN_BUILD_DIR "" CACHE PATH "Separately built GADEN library directory")
foreach(required IN ITEMS GADEN_SOURCE_DIR GADEN_BUILD_DIR)
  if(NOT IS_DIRECTORY "${${required}}")
    message(FATAL_ERROR "Set ${required} to your existing external installation. No download is performed.")
  endif()
endforeach()
find_library(GADEN_LIBRARY NAMES gaden PATHS "${GADEN_BUILD_DIR}" NO_DEFAULT_PATH REQUIRED)
find_package(fmt REQUIRED)
find_package(Eigen3 REQUIRED)
find_package(ZLIB REQUIRED)
add_library(pipe_gaden SHARED gaden_bridge.cpp)
# External search paths only; no vendor source copy, fetch or sub-build.
target_include_directories(pipe_gaden PRIVATE
  "${GADEN_SOURCE_DIR}/include"
  "${GADEN_SOURCE_DIR}/third_party/DDA/include"
  "${GADEN_SOURCE_DIR}/third_party/DDA/third_party/glm"
  "${GADEN_SOURCE_DIR}/third_party/yaml-cpp/include"
  "${GADEN_SOURCE_DIR}/third_party/libbsc")
target_link_libraries(pipe_gaden PRIVATE "${GADEN_LIBRARY}" fmt::fmt Eigen3::Eigen ZLIB::ZLIB)
set_target_properties(pipe_gaden PROPERTIES BUILD_RPATH "${GADEN_BUILD_DIR};${GADEN_BUILD_DIR}/third_party/libbsc")
