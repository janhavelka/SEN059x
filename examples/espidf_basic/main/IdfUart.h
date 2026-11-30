#pragma once

#include <cstddef>
#include <cstdint>

#include <SEN059x/Status.h>

namespace SEN059x::example::idf_uart {

// Single-owner UART2 hardware observations. Sampling preserves the FIFO and sticky errors.
struct Receiver {
  std::size_t count;
  bool active;
  std::uint32_t errors;  // Native interrupt bits, including overflow, parity, framing and break.
  bool overflow;
};

Status begin();
std::uint64_t nowUs();
Status setBaud(std::uint32_t baud);
void setDirection(bool transmit);
std::size_t writeFifo(const std::uint8_t* bytes, std::size_t count);
Status txDrained(bool& idle);
Receiver receiver();
// Consume exactly total previously observed FIFO bytes, retaining the first copied bytes.
void readFifo(std::uint8_t* dst, std::size_t copied, std::size_t total);
void clearErrors(std::uint32_t mask);

}  // namespace SEN059x::example::idf_uart
