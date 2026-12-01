set(common "../../common")
idf_component_register(
  SRCS "main.cpp" "IdfBus.cpp" "IdfUart.cpp"
       "${common}/Exchange.cpp" "${common}/Scheduler.cpp" "${common}/HumanConsole.cpp"
       "${common}/HumanCommands.cpp" "${common}/HumanJobs.cpp" "${common}/HumanReports.cpp"
       "${common}/HumanSelftest.cpp" "${common}/MachineConsole.cpp" "${common}/MachineData.cpp"
  INCLUDE_DIRS "${common}"
  REQUIRES sen059x esp_driver_uart esp_driver_gpio esp_timer esp_hw_support
           esp_system esp_rom freertos hal soc
)

foreach(pin SEN059X_RX_GPIO SEN059X_TX_GPIO SEN059X_DE_GPIO)
  if(DEFINED ${pin})
    if(NOT "${${pin}}" MATCHES "^(0|[1-9][0-9]?)$")
      message(FATAL_ERROR "${pin} requires a one- or two-digit decimal GPIO number without leading zeros")
    endif()
    target_compile_definitions(${COMPONENT_LIB} PRIVATE "${pin}=${${pin}}")
  endif()
endforeach()

# Resolve provenance from the actual registered component and the example checkout.
idf_component_get_property(library_target sen059x COMPONENT_LIB)
get_target_property(library_root ${library_target} SEN059X_SOURCE_ROOT)
get_filename_component(app_root "${CMAKE_CURRENT_LIST_DIR}/../../.." ABSOLUTE)
idf_build_get_property(python PYTHON)

# Refresh both identities even on an incremental SDK build.
set(identity "${CMAKE_CURRENT_BINARY_DIR}/CheckoutIdentity.h")
add_custom_target(sen059x_console_identity
  COMMAND "${python}" "${app_root}/scripts/generate_version.py"
          build-identity "${library_root}" "${app_root}" "${identity}"
  BYPRODUCTS "${identity}"
  VERBATIM
)
add_dependencies(${COMPONENT_LIB} sen059x_console_identity)
target_compile_options(${COMPONENT_LIB} PRIVATE "-include" "${identity}")
