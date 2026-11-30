#pragma once

#include <algorithm>
#include <cstdint>
#include <string>
#include <vector>

#include "ConsoleApplication.h"
#include "SchedulerFixture.h"

namespace idf_test {
using Bytes = std::vector<std::uint8_t>;

struct Uart {
  std::uint64_t time = 4200000;
  std::uint32_t baud = 0;
  bool de = false;
  bool idle = true;
  std::size_t txSpace = 8;
  std::vector<Bytes> writes;
  std::vector<std::uint32_t> writeBauds;
  Bytes rx;
  std::size_t copiedBytes = 0;
  bool rxBusy = false;
  std::uint32_t faults = 0;
  bool overflow = false;
  int baudError = 0;
  int drainError = 0;
};
extern Uart uart;

struct Monitor : SEN059x::example::ConsoleStream {
  std::string input;
  std::size_t cursor = 0;
  std::string output;
  std::size_t credit = 17;
  int read() override {
    return cursor < input.size() ? static_cast<unsigned char>(input[cursor++]) : -1;
  }
  std::size_t write(const char* bytes, std::size_t length) override {
    CHECK(length <= 64);
    const auto count = std::min(credit, length);
    output.append(bytes, count);
    return count;
  }
};

}  // namespace idf_test
