#pragma once

#include "../../common/Scheduler.h"

namespace SEN059x::example {

// Exclusive Serial2 owner for the ESP32-S3 and a point-to-point, receiver-disabled-on-TX
// transceiver. Call begin once in setup, then observeRx each loop, including during recovery.
class ArduinoBus final : public SchedulerPort {
 public:
  Status begin();
  void observeRx();
  // Permit drain polling immediately. In receive, keep a late frame intact in the FIFO until
  // a complete boundary can be handed to Scheduler::recover in a single read.
  bool recoveryReady() const override { return transmitting_ || (fifoCount_ && quiet_); }
  std::uint64_t nowUs() const override;
  bool supportsBaud(std::uint32_t baud) const override;
  Status configure8N1(std::uint32_t baud) override;
  void setTransmit(bool enabled) override;
  std::size_t write(const std::uint8_t* bytes, std::size_t length) override;
  Status txDrained(bool& drained) override;
  RxBatch read(std::uint8_t* dst, std::size_t capacity) override;
  // There is no independent sensor reset, isolation input or operator confirmation on this board.
  bool confirmIsolation(const ExchangeRequest&) override { return false; }

 private:
  void resetObservation();
  bool ready_ = false;
  bool transmitting_ = false;
  bool deviceOrigin_ = false;
  std::uint32_t baud_ = 115200;
  std::uint32_t interCharacterUs_ = 750;
  std::uint32_t closureUs_ = 1750;
  std::uint64_t lastActivityUs_ = 0;
  std::size_t fifoCount_ = 0;
  bool quiet_ = false;  // FIFO depth stable and receiver idle for at least t3.5.
  bool betweenBytes_ = false;
  bool overInterCharacter_ = false;
  bool frameStarted_ = false;
  bool gapError_ = false;
};

}  // namespace SEN059x::example
