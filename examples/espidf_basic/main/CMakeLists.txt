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

# Refresh the example's checkout identity even on an incremental SDK build.
set(identity "${CMAKE_CURRENT_BINARY_DIR}/CheckoutIdentity.h")
add_custom_target(sen059x_console_identity
  COMMAND "${CMAKE_COMMAND}" "-DOUTPUT=${identity}" -P "${CMAKE_CURRENT_LIST_DIR}/identity.cmake"
  BYPRODUCTS "${identity}"
  VERBATIM
)
add_dependencies(${COMPONENT_LIB} sen059x_console_identity)
target_compile_options(${COMPONENT_LIB} PRIVATE "-include" "${identity}")
