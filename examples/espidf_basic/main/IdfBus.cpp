#include "IdfBus.h"

#include <algorithm>

#include "ExchangeTiming.h"

namespace SEN059x::example {

Status IdfBus::begin() {
  const auto status = idf_uart::begin();
  ready_ = status.ok();
  if (ready_) {
    resetObservation();
  }
  return status;
}

std::uint64_t IdfBus::nowUs() const {
  return idf_uart::nowUs();
}

bool IdfBus::supportsBaud(std::uint32_t baud) const {
  Baud code{};
  return valueToBaud(baud, code);
}

Status IdfBus::configure8N1(std::uint32_t baud) {
  std::uint32_t interCharacter, closure;
  if (!rtuTiming(baud, interCharacter, closure)) {
    return {Err::UNSUPPORTED, 0, "Unsupported sensor baud"};
  }
  if (!ready_) {
    return {Err::NOT_INITIALIZED, 0, "UART2 unavailable"};
  }
  if (transmitting_) {
    return {Err::BUS_BUSY, 0, "UART2 transmitting"};
  }
  if (baud != baud_) {
    const auto status = idf_uart::setBaud(baud);
    if (!status) {
      return status;
    }
    baud_ = baud;
    interCharacterUs_ = interCharacter;
    closureUs_ = closure;
    resetObservation();
  }
  return Ok();
}

void IdfBus::setTransmit(bool enabled) {
  if (!ready_) {
    return;
  }
  // With tied DE and /RE, the local receiver is disabled during TX. Bytes, errors,
  // or a partially received character at either edge invalidate the origin evidence.
  const auto rx = idf_uart::receiver();
  const bool clean = !rx.active && rx.count == 0 && rx.errors == 0;
  deviceOrigin_ = clean && (enabled || deviceOrigin_);
  idf_uart::setDirection(enabled);
  transmitting_ = enabled;
  if (!enabled) {
    resetObservation();
  }
}

std::size_t IdfBus::write(const std::uint8_t* bytes, std::size_t length) {
  return transmitting_ ? idf_uart::writeFifo(bytes, std::min(length, std::size_t{8})) : 0;
}

Status IdfBus::txDrained(bool& drained) {
  drained = false;
  return ready_ ? idf_uart::txDrained(drained) : Status{Err::IO, 0, "UART2 unavailable"};
}

void IdfBus::resetObservation() {
  lastActivityUs_ = nowUs();
  fifoCount_ = 0;
  quiet_ = false;
  betweenBytes_ = false;
  overInterCharacter_ = false;
  frameStarted_ = false;
  gapError_ = false;
}

idf_uart::Receiver IdfBus::sampleReceiver() {
  const auto before = nowUs();
  const auto rx = idf_uart::receiver();
  if (rx.active || rx.count != fifoCount_) {
    if (quiet_ && fifoCount_ == 0) {
      frameStarted_ = true;
    } else if (overInterCharacter_ && (betweenBytes_ || fifoCount_)) {
      gapError_ = true;
    }
    lastActivityUs_ = nowUs();
    quiet_ = false;
    overInterCharacter_ = false;
    fifoCount_ = rx.count;
  } else {
    // No interrupt or DMA drains this FIFO. Every completed byte increases its depth
    // or latches overflow. A busy RX shifter can still be assembling the next byte.
    const auto silence = before - lastActivityUs_;
    quiet_ = silence >= closureUs_;
    overInterCharacter_ = silence > interCharacterUs_;
  }
  return rx;
}

void IdfBus::observeRx() {
  if (ready_ && !transmitting_) {
    sampleReceiver();
  }
}

RxBatch IdfBus::read(std::uint8_t* dst, std::size_t capacity) {
  RxBatch batch;
  batch.allowForegroundClosure = false;
  if (!ready_ || transmitting_) {
    batch.uartStatus = {Err::IO, 0, "UART2 receive unavailable"};
    return batch;
  }
  const auto rx = sampleReceiver();
  batch.total = rx.count;
  batch.copied = std::min(rx.count, capacity);
  batch.origin = deviceOrigin_ ? AckOrigin::Device : AckOrigin::Unknown;
  batch.wireFrameClosed = quiet_;
  batch.wireFrameStarted = frameStarted_ && rx.count;
  if (gapError_) {
    batch.wireGapUs = interCharacterUs_ + 1;  // Observed lower bound.
  }
  if (rx.count) {
    idf_uart::readFifo(dst, batch.copied, rx.count);
    resetObservation();
    betweenBytes_ = true;
  }
  const auto after = idf_uart::receiver();
  const auto errors = rx.errors | after.errors;
  if (errors) {
    idf_uart::clearErrors(errors);
    batch.overflow = rx.overflow || after.overflow;
    batch.uartStatus = {Err::IO, static_cast<std::int32_t>(errors), "UART2 receive error"};
    deviceOrigin_ = false;
    resetObservation();
  }
  return batch;
}

}  // namespace SEN059x::example
