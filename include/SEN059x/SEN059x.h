/** @file SEN059x.h
 *  @brief Public portable SEN059x interface.
 */
#pragma once

/** @mainpage SEN059x C++17 API
 *
 * Include `<SEN059x/SEN059x.h>` and select SEN059x::DeviceModel from the sensor marking.
 * Both models use the same measurement registers. The application owns the UART, direction
 * control, deadlines and one outstanding request per bus.
 *
 * - Start with SEN059x::MeasurementCache for per-device reads and freshness checks.
 *   For a single measurement use SEN059x::buildMeasurementRead and
 *   SEN059x::decodeMeasurementResponse with the same request context.
 * - Use SEN059x::Configuration for settings and independent addressed readback after a write.
 * - Track communication with SEN059x::DeviceHealth and operation totals with SEN059x::Stats.
 *
 * See the [C++ example](https://github.com/janhavelka/SEN059x#c17-example)
 * and [console guides](https://github.com/janhavelka/SEN059x#first-sensor-read).
 */

#include "Configuration.h"
#include "DeviceHealth.h"
#include "MeasurementCache.h"
#include "Measurements.h"
#include "ReadCodec.h"
#include "Settings.h"
#include "Stats.h"
#include "Status.h"
#include "Types.h"
#include "Version.h"
#include "WriteCodec.h"
