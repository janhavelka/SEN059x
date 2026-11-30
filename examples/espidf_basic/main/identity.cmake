# The app and the directly linked library sources come from the same checkout.
get_filename_component(root "${CMAKE_CURRENT_LIST_DIR}/../../.." ABSOLUTE)
set(revision unknown)
set(state unknown)
if(EXISTS "${root}/.git")
  execute_process(COMMAND git -C "${root}" rev-parse --short HEAD
    OUTPUT_VARIABLE sha OUTPUT_STRIP_TRAILING_WHITESPACE RESULT_VARIABLE rc ERROR_QUIET)
  if(rc EQUAL 0 AND sha MATCHES "^[0-9a-f]+$")
    set(revision "${sha}")
    execute_process(COMMAND git --no-optional-locks -C "${root}" status --porcelain --untracked-files=no
      OUTPUT_VARIABLE changes OUTPUT_STRIP_TRAILING_WHITESPACE RESULT_VARIABLE rc ERROR_QUIET)
    if(rc EQUAL 0)
      if(changes STREQUAL "")
        set(state clean)
      else()
        set(state dirty)
      endif()
    endif()
  endif()
endif()
file(CONFIGURE OUTPUT "${OUTPUT}" CONTENT
  "#pragma once\n#define SEN059X_GIT_COMMIT \"@revision@\"\n#define SEN059X_GIT_STATUS \"@state@\"\n" @ONLY)
