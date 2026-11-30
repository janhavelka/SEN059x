#include <algorithm>
#include <cstdio>
#include <cstdlib>
#include <string>
#include <vector>

#include "ConsoleApplication.h"
#include "IdfBus.h"
#include "IdfUart.h"
#include "SchedulerFixture.h"

namespace {
using namespace SEN059x;
using namespace SEN059x::example;
using Bytes = std::vector<std::uint8_t>;

// Manufacturer example 2, address 1, realtime distance register 0x0101.
const Bytes REQUEST{1, 3, 1, 1, 0, 1, 0xD4, 0x36};
const Bytes REPLY{1, 3, 2, 2, 0xEF, 0xF8, 0xA8};

struct Uart {
  std::uint64_t time = 4200000;
  std::uint32_t baud = 0;
  bool de = false;
  bool idle = true;
  std::size_t txSpace = 8;
  std::vector<Bytes> writes;
  Bytes rx;
  bool rxBusy = false;
  std::uint32_t faults = 0;
  bool overflow = false;
  int baudError = 0;
  int drainError = 0;
};
Uart uart;

struct Monitor : ConsoleStream {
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

struct Firmware {
  IdfBus bus;
  Monitor serial;
  ConsoleApplication<IdfBus> app{bus, serial, {}, 1};
  const std::uint64_t ready = uart.time + 1000000;

  explicit Firmware(const std::string& sku) {
    CHECK(app.begin());
    pump();
    command("@1 session idftest");
    expect("\"model\":null");
    expect("\"baud\":115200");
    command("read realtime");
    expect("Select a sensor model");
    command("model " + sku);
    expect(sku);
    CHECK(!uart.de && uart.writes.empty());
  }
  void pump() {
    for (int i = 0; i < 256; ++i) {
      app.service();
    }
  }
  void advance(std::uint64_t microseconds) {
    uart.time += microseconds;
    pump();
  }
  void command(const std::string& line) {
    serial.output.clear();
    serial.input += line + "\n";
    pump();
  }
  void expect(const std::string& fragment) const {
    if (serial.output.find(fragment) == std::string::npos) {
      std::fprintf(stderr, "Missing <%s> in:\n%s\n", fragment.c_str(), serial.output.c_str());
      std::exit(EXIT_FAILURE);
    }
  }
  void startRead() {
    uart.time = ready;
    command("@2 read realtime");
    expect("\"phase\":\"accepted\"");
    CHECK(uart.de && uart.writes == std::vector<Bytes>{REQUEST});
  }
  void drain() {
    CHECK(uart.de);
    uart.idle = true;
    pump();
    CHECK(!uart.de);
  }
  void reply(const Bytes& bytes) {
    CHECK(!uart.de && uart.rx.empty());
    uart.rx = bytes;
    pump();
    advance(1750);
  }
};

void startupAndRead(const std::string& sku) {
  Firmware f(sku);
  for (const unsigned rate : {4800, 9600, 14400, 19200, 38400, 57600, 76800, 115200}) {
    f.command("host baud " + std::to_string(rate));
    CHECK(uart.baud == rate);
  }
  uart.baudError = -311;
  f.command("@2 host baud 9600");
  f.expect("\"code\":\"IO\",\"detail\":-311");
  CHECK(uart.baud == 115200);
  uart.baudError = 0;
  uart.time = f.ready - 1;
  f.command("read realtime");
  f.expect("Sensor power-on interval");
  CHECK(uart.writes.empty() && !uart.de);
  ++uart.time;
  f.command("read realtime");
  CHECK(uart.writes == std::vector<Bytes>{REQUEST} && uart.de);
  f.drain();
  f.reply(REPLY);
  f.expect("751 mm");
  f.command("@3 latest realtime");
  f.expect("\"raw\":751");
  CHECK(uart.writes.size() == 1);
}

void shortWrite(const std::string& sku) {
  Firmware f(sku);
  uart.time = f.ready;
  uart.txSpace = 3;
  f.command("@2 read realtime");
  CHECK(uart.writes == std::vector<Bytes>{Bytes({1, 3, 1})} && uart.de);
  f.drain();
  f.expect("\"code\":\"IO\"");
  f.expect("\"settlementRequired\":true");
  f.command("@3 read realtime");
  f.expect("\"code\":\"BUS_BUSY\"");
  CHECK(uart.writes.size() == 1 && !uart.de);
}

void stalledDrain(const std::string& sku) {
  Firmware f(sku);
  f.startRead();
  f.command("@3 job status");
  f.expect("\"active\":true");
  f.advance(1000000);
  f.expect("\"code\":\"TIMEOUT\"");
  f.expect("\"settlementRequired\":true");
  CHECK(uart.de);
  f.command("@4 read realtime");
  f.expect("\"code\":\"BUS_BUSY\"");
  CHECK(uart.writes.size() == 1 && uart.de);
  f.drain();
  f.command("@5 read realtime");
  f.expect("\"code\":\"BUS_BUSY\"");
  f.advance(1750);  // Observe an idle bus before the retired reply begins.
  f.reply(REPLY);
  f.command("@6 latest realtime");
  CHECK(f.serial.output.find("\"raw\":751") == std::string::npos);
  f.command("@7 read realtime");
  f.expect("\"phase\":\"accepted\"");
  CHECK(uart.writes.size() == 2 && uart.writes.back() == REQUEST && uart.de);
}

void silentWithStalledConsole(const std::string& sku) {
  Firmware f(sku);
  f.startRead();
  f.drain();
  f.serial.credit = 0;
  f.command("@3 job status");
  f.advance(1000000);
  f.advance(1000000);  // A terminal first computed upon resuming output would say 2000 ms.
  CHECK(f.serial.output.empty() && uart.writes.size() == 1 && !uart.de);
  f.serial.credit = 5;
  f.pump();
  f.expect("\"code\":\"TIMEOUT\"");
  f.expect("\"elapsedMs\":1000");
  const std::string terminal = "\"req\":2,\"cmd\":\"read\",\"phase\":\"done\"";
  f.expect(terminal);
  CHECK(f.serial.output.find(terminal) == f.serial.output.rfind(terminal));
  f.command("@4 read realtime");
  f.expect("\"code\":\"BUS_BUSY\"");
  CHECK(uart.writes.size() == 1);
}

void thresholdWrite(const std::string& sku, bool echoDuringTx) {
  Firmware f(sku);
  uart.time = f.ready;
  const Bytes readThreshold{1, 3, 2, 6, 0, 1, 0x65, 0xB3};
  const Bytes writeThreshold{1, 6, 2, 6, 2, 0xEE, 0xE9, 0x5F};
  f.command("@2 config read threshold");
  CHECK(uart.writes == std::vector<Bytes>{readThreshold});
  f.drain();
  f.reply({1, 3, 2, 0, 100, 0xB9, 0xAF});
  f.expect("\"code\":\"OK\"");
  f.command("@3 maintenance on isolated");
  f.expect("\"code\":\"OK\"");
  f.command("@4 config set threshold 750 confirm");
  f.expect("\"phase\":\"accepted\"");
  CHECK(uart.writes.size() == 2 && uart.writes.back() == writeThreshold && uart.de);
  if (echoDuringTx) {
    uart.rx = writeThreshold;  // Exact echo arrived while /RE should be disabled.
    f.drain();
    f.advance(1750);
    f.expect("\"code\":\"FRAME_ERROR\"");
    f.expect("\"verified\":false");
    CHECK(uart.writes.size() == 2);
    f.command("settings");
    f.expect("observed 0x0064");
    f.expect("historical, unconfirmed");
  } else {
    f.drain();
    uart.rx = writeThreshold;
    f.pump();
    uart.rxBusy = true;  // An empty FIFO with a busy RX shifter cannot close an FC06.
    f.advance(1750);
    CHECK(uart.writes.size() == 2);
    uart.rxBusy = false;
    f.advance(1750);
    CHECK(uart.writes.size() == 3 && uart.writes.back() == readThreshold);
    f.drain();
    f.reply({1, 3, 2, 2, 0xEE, 0x39, 0x68});
    f.expect("\"verified\":true");
    f.expect("\"code\":\"OK\"");
  }
}

void damagedRead(const std::string& sku, std::uint32_t error) {
  Firmware f(sku);
  f.startRead();
  f.drain();
  f.reply(REPLY);
  f.expect("\"raw\":751");
  f.command("@3 read realtime");
  f.drain();
  // Present a different candidate so mistakenly publishing the damaged word loses the old value.
  uart.faults = error;
  uart.overflow = error == 16;
  f.reply({1, 3, 2, 2, 0xEE, 0x39, 0x68});
  f.expect("\"code\":\"IO\",\"detail\":" + std::to_string(error));
  f.command("@4 latest realtime");
  f.expect("\"raw\":751");
  CHECK(uart.writes.size() == 2);
}

void failedDrain(const std::string& sku) {
  Firmware f(sku);
  f.startRead();
  uart.drainError = -47;
  f.pump();
  f.expect("\"code\":\"IO\",\"detail\":-47");
  f.expect("\"settlementRequired\":true");
  f.command("@3 read realtime");
  f.expect("\"code\":\"BUS_BUSY\"");
  CHECK(uart.writes.size() == 1 && uart.de);
  uart.drainError = 0;
  f.drain();
}

}  // namespace

namespace SEN059x::example::idf_uart {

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

int main() {
  for (const std::string sku : {"SEN0591", "SEN0592"}) {
    for (const auto test :
         {startupAndRead, shortWrite, stalledDrain, silentWithStalledConsole, failedDrain}) {
      uart = Uart{};
      test(sku);
    }
    for (const bool echo : {false, true}) {
      uart = Uart{};
      thresholdWrite(sku, echo);
    }
    // ESP32-S3 UART parity, framing and FIFO overflow interrupt masks.
    for (const auto error : {4u, 8u, 16u}) {
      uart = Uart{};
      damagedRead(sku, error);
    }
  }
}
