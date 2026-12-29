cmake_minimum_required(VERSION 3.16)
project(ut_qt_reference LANGUAGES CXX)

set(CMAKE_CXX_STANDARD 17)
set(CMAKE_CXX_STANDARD_REQUIRED ON)
set(CMAKE_CXX_EXTENSIONS OFF)

find_package(Qt6 REQUIRED COMPONENTS Core Gui)

add_executable(qt_diff_qt main.cpp)
target_link_libraries(qt_diff_qt PRIVATE Qt6::Core Qt6::Gui)
