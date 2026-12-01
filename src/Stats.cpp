#include "SEN059x/Stats.h"

#include <limits>

namespace SEN059x {
namespace {

void saturatingIncrement(std::uint32_t& count) {
  if (count < std::numeric_limits<std::uint32_t>::max()) {
    ++count;
  }
}

}  // namespace

void Stats::recordRetry() {
  saturatingIncrement(retryCount);
}

void Stats::recordAttemptError(Status result) {
  switch (result.code) {
    case Err::CRC_ERROR:
      saturatingIncrement(crcErrors);
      break;
    case Err::TIMEOUT:
      saturatingIncrement(timeouts);
      break;
    case Err::EXCEPTION:
      saturatingIncrement(exceptions);
      break;
    case Err::FRAME_ERROR:
      saturatingIncrement(frameErrors);
      break;
    default:
      break;
  }
}

void Stats::recordOperation(Status result, std::uint32_t completedMs) {
  lastError = result.code;
  if (result.ok()) {
    saturatingIncrement(successCount);
    lastSuccessTimestampMs = completedMs;
    lastErrorDetail = 0;
    lastErrorMsg = "";
  } else {
    saturatingIncrement(failCount);
    lastErrorTimestampMs = completedMs;
    lastErrorDetail = result.detail;
    lastErrorMsg = result.msg;
  }
}

void Stats::reset() {
  *this = {};
}

}  // namespace SEN059x
