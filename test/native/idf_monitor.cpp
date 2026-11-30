#include <cstdio>
#include <iostream>
#include <sstream>

#include "IdfBus.h"
#include "IdfTestUart.h"

using namespace idf_test;
using namespace SEN059x::example;

namespace {
template <class Bytes>
void printHex(const Bytes& bytes) {
  for (unsigned char byte : bytes) {
    std::printf("%02x", static_cast<unsigned>(byte));
  }
  std::puts("");
}
}  // namespace

int main() {
  uart.time = 0;
  IdfBus bus;
  Monitor monitor;
  ConsoleApplication<IdfBus> app(bus, monitor, {}, 1);
  CHECK(app.begin());
  const auto pump = [&] {
    for (unsigned i = 0; i < 256; ++i) {
      app.service();
    }
  };
  pump();
  CHECK(!uart.de && uart.writes.empty());
  std::printf("out ");
  printHex(monitor.output);
  uart.time = 1000000;  // End of the application's sensor power-on interval.
  for (std::string line; std::getline(std::cin, line);) {
    monitor.output.clear();
    const auto firstWrite = uart.writes.size();
    if (!line.empty() && line.front() == '>') {
      monitor.input += line.substr(1) + "\n";
    } else {
      std::istringstream input(line);
      std::string action;
      input >> action;
      if (action == "tick") {
        std::uint64_t delta;
        CHECK(input >> delta);
        uart.time += delta;
      } else if (action == "rx" || action == "rx-block") {
        CHECK(!uart.de && uart.rx.empty());
        unsigned byte;
        while (input >> std::hex >> byte) {
          CHECK(byte <= 255);
          uart.rx.push_back(static_cast<std::uint8_t>(byte));
        }
        CHECK(!uart.rx.empty() && input.eof());
        const auto offered = uart.rx.size();
        const auto before = uart.copiedBytes;
        pump();  // Present the FIFO contents before advancing through RTU silence.
        if (action == "rx-block") {
          // Largest documented contiguous span: address, FC, count, 3 words and CRC.
          CHECK(uart.rx.empty() && uart.copiedBytes - before == std::min(offered, std::size_t{11}));
        }
        uart.time += 8000;  // At least 3.5 characters at all eight supported rates.
      } else if (action == "baud-error") {
        CHECK(input >> uart.baudError);
      } else {
        CHECK(false && "unknown IDF monitor fixture instruction");
      }
    }
    pump();
    if (uart.de) {
      uart.idle = true;
      pump();
    }
    for (auto i = firstWrite; i < uart.writes.size(); ++i) {
      std::printf("tx %u ", static_cast<unsigned>(uart.writeBauds[i]));
      printHex(uart.writes[i]);
    }
    std::printf("out ");
    printHex(monitor.output);
  }
}
