#include "IdfTestUart.h"

#include "IdfUart.h"

idf_test::Uart idf_test::uart;

namespace SEN059x::example::idf_uart {
using idf_test::uart;

Status begin() {
  CHECK(!uart.de);
  uart.baud = 115200;
  return Ok();
}

std::uint64_t nowUs() {
  return uart.time;
}

Status setBaud(std::uint32_t baud) {
  CHECK(!uart.de);
  if (uart.baudError) {
    return {Err::IO, uart.baudError, "injected baud failure"};
  }
  uart.baud = baud;
  return Ok();
}

void setDirection(bool transmit) {
  // A zero-byte TX may release DE immediately. Any accepted byte must physically drain first.
  CHECK(transmit || uart.idle);
  uart.de = transmit;
}

std::size_t writeFifo(const std::uint8_t* bytes, std::size_t count) {
  CHECK(uart.de && count <= 8);
  const auto accepted = std::min(uart.txSpace, count);
  uart.writeBauds.push_back(uart.baud);
  uart.writes.emplace_back(bytes, bytes + accepted);
  // Bytes promptly leave the FIFO. The shifter stays busy until the test signals idle.
  uart.idle = accepted == 0;
  return accepted;
}

Status txDrained(bool& idle) {
  idle = uart.idle;
  if (uart.drainError) {
    return {Err::IO, uart.drainError, "injected drain failure"};
  }
  return Ok();
}

Receiver receiver() {
  return {uart.rx.size(), uart.rxBusy, uart.faults, uart.overflow};
}

void readFifo(std::uint8_t* dst, std::size_t copied, std::size_t total) {
  CHECK(copied <= total && total <= uart.rx.size());
  uart.copiedBytes += copied;
  std::copy_n(uart.rx.begin(), copied, dst);
  uart.rx.erase(uart.rx.begin(), uart.rx.begin() + total);
}

void clearErrors(std::uint32_t mask) {
  uart.faults &= ~mask;
  if (mask & 16) {
    uart.overflow = false;
  }
}

}  // namespace SEN059x::example::idf_uart
