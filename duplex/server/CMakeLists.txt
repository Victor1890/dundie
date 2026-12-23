# Built by scripts/setup-duplex.sh against the patched moshi.cpp in $DUPLEX_HOME/src.
cmake_minimum_required(VERSION 3.14)
project(duplex-server CXX)
set(CMAKE_CXX_STANDARD 20)
set(CMAKE_CXX_STANDARD_REQUIRED ON)

set(MOSHI_DIR "" CACHE PATH "moshi.cpp source tree")
list(APPEND CMAKE_MODULE_PATH "${MOSHI_DIR}/cmake")
find_package(Threads REQUIRED)
find_package(GGML REQUIRED)
find_package(SentencePiece REQUIRED)

find_library(MOSHI_LIBRARY NAMES moshi PATHS "${MOSHI_DIR}/build/bin" NO_DEFAULT_PATH REQUIRED)

add_executable(duplex-server main.cpp)
target_include_directories(duplex-server PRIVATE
    "${MOSHI_DIR}/include" "${MOSHI_DIR}/tools" ${GGML_INCLUDE_DIRS} ${SentencePiece_INCLUDE_DIRS})
target_link_libraries(duplex-server PRIVATE ${MOSHI_LIBRARY} ${GGML_LIBRARIES} Threads::Threads)
set_target_properties(duplex-server PROPERTIES
    BUILD_WITH_INSTALL_RPATH TRUE INSTALL_RPATH "${MOSHI_DIR}/build/bin")
