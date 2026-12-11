#pragma once

#include "HumanConsole.h"

namespace SEN059x::example {

class ConsoleStream : public ConsoleSink {
 public:
  // Return one buffered byte, or -1 if the input queue is empty.
  virtual int read() = 0;
};

// Construct once after power is known to be available at the sensor. The board and the
// host fixture use the same setup, input pump, scheduler and two console renderers.
template <class Bus>
class ConsoleApplication {
 public:
  ConsoleApplication(Bus& bus, ConsoleStream& serial, ConsoleIdentity identity, std::uint64_t boot)
      : bus_(bus),
        serial_(serial),
        owner_(bus, bus.nowUs() + 1000000),  // Both SKU specifications allow up to 1000 ms.
        console_(serial, identity, owner_, boot) {}

  Status begin() {
    const auto status = bus_.begin();
    return status ? owner_.selectLocalTarget(0, {}, true) : status;
  }

  // Absolute microsecond time for the next owner step. Poll input and RX while waiting.
  std::uint64_t service() {
    bus_.observeRx();
    // The owner's service step also polls a retired drain, collects a qualified late frame
    // and settles the wire after its late-reply guard.
    auto wake = console_.service();
    for (unsigned i = 0; i < 32; ++i) {
      if (pending_ < 0) {
        pending_ = serial_.read();
      }
      if (pending_ < 0 || !console_.feed(static_cast<std::uint8_t>(pending_))) {
        break;
      }
      pending_ = -1;
      wake = 0;  // Dispatch may have admitted new work after the owner was serviced.
    }
    return wake;
  }

 private:
  Bus& bus_;
  ConsoleStream& serial_;
  Scheduler owner_;
  HumanConsole console_;
  int pending_ = -1;
};

}  // namespace SEN059x::example
