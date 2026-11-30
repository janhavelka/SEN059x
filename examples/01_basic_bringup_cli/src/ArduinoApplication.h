#pragma once

#include "../../common/ConsoleApplication.h"

namespace SEN059x::example {
template <class Bus>
using ArduinoApplication = ConsoleApplication<Bus>;
}  // namespace SEN059x::example
