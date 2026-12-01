set(sen059x_sources
  src/Configuration.cpp src/DeviceHealth.cpp src/MeasurementCache.cpp src/Measurements.cpp
  src/MeasurementTiming.cpp src/ReadCodec.cpp src/SettingDescriptors.cpp src/Settings.cpp
  src/Stats.cpp src/Status.cpp src/Types.cpp src/WriteCodec.cpp
)
# Also used by the example's stable components/sen059x registration.
list(TRANSFORM sen059x_sources PREPEND "${CMAKE_CURRENT_LIST_DIR}/")
idf_component_register(SRCS ${sen059x_sources} INCLUDE_DIRS "${CMAKE_CURRENT_LIST_DIR}/include")
target_compile_features(${COMPONENT_LIB} PUBLIC cxx_std_17)
set_property(TARGET ${COMPONENT_LIB} PROPERTY SEN059X_SOURCE_ROOT "${CMAKE_CURRENT_LIST_DIR}")
