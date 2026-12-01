cmake_minimum_required(VERSION 3.16)
project(sen059x_desktop_consumer LANGUAGES CXX)

set(CMAKE_CXX_STANDARD 17)
set(CMAKE_CXX_STANDARD_REQUIRED ON)
set(CMAKE_CXX_EXTENSIONS OFF)

set(component "${CMAKE_CURRENT_LIST_DIR}/../components/sen059x")
file(GLOB_RECURSE sources "${component}/src/*.cpp")
file(GLOB_RECURSE headers RELATIVE "${component}/include" "${component}/include/SEN059x/*.h")
foreach(header IN LISTS headers)
  string(REPLACE "/" "_" unit "${header}")
  set(unit "${CMAKE_CURRENT_BINARY_DIR}/${unit}.cpp")
  file(WRITE "${unit}" "#include <${header}>\n")
  list(APPEND header_units "${unit}")
endforeach()

add_executable(sen059x_desktop_consumer main.cpp ../main/main.cpp ${sources} ${header_units})
target_include_directories(sen059x_desktop_consumer PRIVATE "${component}/include")
file(STRINGS "${component}/library.json" manifest_version REGEX "^[ \t]*\"version\"[ \t]*:")
if(NOT manifest_version MATCHES "\"([0-9]+)\\.([0-9]+)\\.([0-9]+)(-[0-9A-Za-z.-]+)?\"")
  message(FATAL_ERROR "Invalid version in the installed library.json")
endif()
math(EXPR version_code "${CMAKE_MATCH_1} * 10000 + ${CMAKE_MATCH_2} * 100 + ${CMAKE_MATCH_3}")
target_compile_definitions(sen059x_desktop_consumer PRIVATE
  EXPECTED_VERSION=${CMAKE_MATCH_0}
  EXPECTED_MAJOR=${CMAKE_MATCH_1}
  EXPECTED_MINOR=${CMAKE_MATCH_2}
  EXPECTED_PATCH=${CMAKE_MATCH_3}
  EXPECTED_CODE=${version_code}
)
enable_testing()
add_test(NAME sen059x_installed_api COMMAND sen059x_desktop_consumer)
