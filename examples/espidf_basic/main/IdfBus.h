#pragma once

#include "IdfUart.h"
#include "Scheduler.h"

namespace SEN059x::example {

class IdfBus final : public SchedulerPort {
 public:
  Status begin();
  void observeRx();
  bool transmitting() const { return transmitting_; }
  bool recoveryReady() const override { return fifoCount_ && quiet_; }
  std::uint64_t nowUs() const override;
  bool supportsBaud(std::uint32_t baud) const override;
  Status configure8N1(std::uint32_t baud) override;
  void setTransmit(bool enabled) override;
  std::size_t write(const std::uint8_t* bytes, std::size_t length) override;
  Status txDrained(bool& drained) override;
  RxBatch read(std::uint8_t* dst, std::size_t capacity) override;
  bool confirmIsolation(const ExchangeRequest&) override { return false; }

 private:
  void resetObservation();
  idf_uart::Receiver sampleReceiver();
  bool ready_ = false;
  bool transmitting_ = false;
  bool deviceOrigin_ = false;
  std::uint32_t baud_ = 115200;
  std::uint32_t interCharacterUs_ = 750;
  std::uint32_t closureUs_ = 1750;
  std::uint64_t lastActivityUs_ = 0;
  std::size_t fifoCount_ = 0;
  bool quiet_ = false;
  bool betweenBytes_ = false;
  bool overInterCharacter_ = false;
  bool frameStarted_ = false;
  bool gapError_ = false;
};

}  // namespace SEN059x::example
