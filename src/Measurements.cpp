#include "SEN059x/Measurements.h"

#include "SEN059x/ReadCodec.h"

namespace SEN059x {
namespace {

// Status words that DFRobot documents for 0x0100, 0x0101 and 0x010A on the related SEN0754
// ("no object detected" and co-frequency interference). A DYP-A22 specification lists both.
constexpr std::uint16_t NO_TARGET_WORD = 0xFFFD;
constexpr std::uint16_t INTERFERENCE_WORD = 0xFFFE;

// Only the SEN0592 rows observed on the bench (2026-12-11) classify the no-target word.
bool isObservedNoTarget(DeviceModel model, MeasurementKind kind, std::uint16_t word) {
  return model == DeviceModel::SEN0592 && word == NO_TARGET_WORD &&
         (kind == MeasurementKind::RealTimeDistance || kind == MeasurementKind::EchoTime);
}

}  // namespace

std::size_t buildMeasurementRead(DeviceModel model, std::uint8_t address, MeasurementKind kind,
                                 std::uint8_t* tx, std::size_t txCapacity, MeasurementRequest& out,
                                 AddressPolicy addressPolicy) {
  switch (kind) {
    case MeasurementKind::ProcessedDistance:
    case MeasurementKind::RealTimeDistance:
    case MeasurementKind::Temperature:
    case MeasurementKind::EchoTime:
      return buildReadRegisters(model, address, static_cast<std::uint16_t>(kind), 1, tx, txCapacity,
                                out.context_, addressPolicy);
    default:
      return 0;
  }
}

Status decodeMeasurementResponse(const std::uint8_t* rx, std::size_t rxLength,
                                 const MeasurementRequest& expected, std::uint32_t completedMs,
                                 bool timeValid, Measurement& out, ReadResponseError& error) {
  const auto& request = expected.context();
  std::uint16_t word = 0;
  const auto status = validateReadResponseExpected(rx, rxLength, request, &word, 1, error);
  if (!status) {
    return status;
  }

  Measurement result;
  result.model = request.model;
  result.address = request.address;
  result.kind = static_cast<MeasurementKind>(request.startRegister);
  result.rawWord = word;
  result.completedMs = completedMs;
  result.timeValid = timeValid;
  result.quality = MeasurementQuality::Usable;
  const bool noTarget = isObservedNoTarget(request.model, result.kind, word);
  switch (result.kind) {
    case MeasurementKind::ProcessedDistance:
    case MeasurementKind::RealTimeDistance: {
      // DFRobot product ratings in mm for 0x0100 and 0x0101 on the selected SKU.
      const bool inProfile = request.model == DeviceModel::SEN0591 ? word >= 20 && word <= 3000
                                                                   : word >= 30 && word <= 5000;
      result.unit = MeasurementUnit::Millimetres;
      if (noTarget) {
        result.quality = MeasurementQuality::NoTarget;
      } else if (inProfile) {
        result.value = word;
      } else {
        result.quality = MeasurementQuality::OutOfProfile;
      }
      break;
    }
    case MeasurementKind::Temperature:
      result.unit = MeasurementUnit::DegreesCelsius;
      // 0x0102, both SKUs: table 1 gives unsigned tenths and a five-tenth step.
      // Use the +65 C operating rating as the upper bound for interpretation.
      if (word > 650) {
        result.quality = MeasurementQuality::AmbiguousTemperature;
      } else if (word % 5 != 0) {
        result.quality = MeasurementQuality::UnexpectedQuantization;
      } else {
        result.value = word / 10.0;
      }
      break;
    case MeasurementKind::EchoTime:
      result.unit = MeasurementUnit::Microseconds;
      if (noTarget) {
        result.quality = MeasurementQuality::NoTarget;
      } else if (word == NO_TARGET_WORD || word == INTERFERENCE_WORD) {
        result.quality = MeasurementQuality::OutOfProfile;  // A status word, not a duration.
      } else {
        result.value = word;
      }
      break;
  }
  out = result;
  return status;
}

double approximateEchoDistanceMm(std::uint16_t echoTimeUs) {
  // SEN0591 and SEN0592 table 1, echo time (0x010A).
  return echoTimeUs / 5.75;
}

}  // namespace SEN059x
