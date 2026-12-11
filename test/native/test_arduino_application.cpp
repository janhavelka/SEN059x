#include <string>

#include "ArduinoApplication.h"
#include "SchedulerFixture.h"

namespace {
using namespace scheduler_test;
using Bytes = std::vector<std::uint8_t>;
const Bytes READ_REALTIME{1, 3, 1, 1, 0, 1, 0xD4, 0x36};
const Bytes REPLY_751_MM{1, 3, 2, 2, 0xEF, 0xF8, 0xA8};

struct Bus : Port {
  Bus() { time = 4200000; }
  Status begin() {
    CHECK(!transmitting);
    return configure8N1(115200);
  }
  void observeRx() {}
  bool recoveryReady() const override { return frameClosed && !pending.empty(); }
  unsigned drainPolls = 0;
  Status txDrained(bool& idle) override {
    ++drainPolls;
    return Port::txDrained(idle);
  }
};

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
    const auto count = std::min(length, credit);
    output.append(bytes, count);
    return count;
  }
};

struct Firmware {
  Bus bus;
  Monitor serial;
  ArduinoApplication<Bus> app{bus, serial, {}, 1};
  const std::uint64_t ready = bus.time + 1000000;
  Firmware() {
    CHECK(app.begin());
    pump();
    CHECK(bus.writes.empty() && !bus.transmitting && bus.baud == 115200);
    expect("=== SEN059x CLI Help ===");
  }
  void pump() {
    for (unsigned i = 0; i < 256; ++i) {
      app.service();
    }
  }
  void command(std::string line) {
    serial.output.clear();
    serial.input += line + "\n";
    pump();
  }
  void expect(const std::string& text) const {
    if (serial.output.find(text) == std::string::npos) {
      std::fprintf(stderr, "Missing <%s> in output:\n%s\n", text.c_str(), serial.output.c_str());
      std::exit(EXIT_FAILURE);
    }
  }
  void attach() {
    command("@1 session test");
    expect("\"model\":null");
    expect("\"baud\":115200");
    expect("\"code\":\"OK\"");
    CHECK(bus.writes.empty());
  }
  void start(const std::string& sku) {
    attach();
    command("model " + sku);
    expect(sku);
    bus.time = ready;
    bus.drained = false;
    command("@2 read realtime");
    expect("\"phase\":\"accepted\"");
    CHECK(bus.writes == std::vector<Bytes>{READ_REALTIME} && bus.transmitting);
  }
};

void startupAndRead(const std::string& sku) {
  Firmware f;
  f.attach();
  f.command("read realtime");
  f.expect("Select a sensor model");
  f.command("model " + sku);
  f.expect(sku);
  for (auto rate : {4800, 9600, 14400, 19200, 38400, 57600, 76800, 115200}) {
    f.command("host baud " + std::to_string(rate));
    CHECK(f.bus.baud == static_cast<unsigned>(rate));
  }
  f.bus.time = f.ready - 1;
  f.command("@2 read realtime");
  f.expect("\"code\":\"NOT_INITIALIZED\"");
  f.expect("Sensor power-on interval");
  f.command("@3 job status");
  f.expect("\"active\":false");
  CHECK(f.bus.writes.empty() && !f.bus.transmitting);
  f.bus.time = f.ready;
  f.bus.drained = false;
  f.command("read realtime");
  f.expect("Accepted operation");
  CHECK(f.bus.writes == std::vector<Bytes>{READ_REALTIME} && f.bus.transmitting);

  // The receiver already holds this device-origin batch when the next drain poll succeeds.
  // Use the FC03 fallback: the batch has no qualified wire gap or closure.
  f.bus.deliver(REPLY_751_MM, AckOrigin::Device, false);
  f.bus.drained = true;
  f.pump();
  CHECK(!f.bus.transmitting);
  f.bus.time += 1750;
  f.pump();
  f.expect("751 mm");
  f.command("@4 latest realtime");
  f.expect("\"raw\":751");
  CHECK(f.bus.writes.size() == 1);
}

void stalledDrain(bool injectError) {
  Firmware f;
  f.start("SEN0592");
  f.command("@3 job status");
  f.expect("\"active\":true");
  CHECK(f.bus.transmitting);
  if (injectError) {
    f.bus.drainStatus = {Err::IO, -17, "injected drain failure"};
  } else {
    f.bus.time += 1000000;
  }
  f.pump();
  f.expect(injectError ? "\"code\":\"IO\",\"detail\":-17" : "\"code\":\"TIMEOUT\"");
  f.expect("\"settlementRequired\":true");
  f.command("@4 read realtime");
  f.expect("\"code\":\"BUS_BUSY\"");
  CHECK(f.bus.transmitting && f.bus.writes.size() == 1);
  const auto polls = f.bus.drainPolls;
  f.app.service();
  CHECK(f.bus.drainPolls == polls + 1 && f.bus.transmitting);
  f.bus.drainStatus = Ok();
  f.bus.drained = true;
  f.pump();
  CHECK(!f.bus.transmitting);
  f.command("@5 read realtime");
  f.expect("\"code\":\"BUS_BUSY\"");
  f.bus.deliver(REPLY_751_MM, AckOrigin::Unknown);
  f.pump();
  f.command("@6 recover");
  f.expect("\"code\":\"BUS_BUSY\"");
  // An explicit recover during assembly must also preserve the late candidate's prefix.
  f.bus.deliver({1, 3}, AckOrigin::Device, false);
  f.bus.frameStarted = true;
  f.command("recover");
  f.expect("Late-reply guard or quiet line pending");
  CHECK(f.bus.pending == Bytes({1, 3}));
  f.bus.pending = REPLY_751_MM;
  f.bus.frameClosed = true;
  f.pump();
  f.command("@7 latest realtime");
  CHECK(f.serial.output.find("\"raw\":751") == std::string::npos);
  f.command("@8 read realtime");
  f.expect("\"phase\":\"accepted\"");
  // The discarded stray frame was line activity: dispatch waits for one closure of silence.
  f.bus.time += 1750;
  f.pump();
  CHECK(f.bus.writes.size() == 2);
}

void shortWrite() {
  Firmware f;
  f.bus.writeLimit = 3;
  f.bus.drained = false;
  f.bus.time = f.ready;
  f.command("model SEN0591");
  f.command("read realtime");
  CHECK(f.bus.writes == std::vector<Bytes>{Bytes({1, 3, 1})} && f.bus.transmitting);
  f.bus.drained = true;
  f.pump();
  f.expect("IO");
  CHECK(!f.bus.transmitting);
  f.command("recover");
  f.expect("Late-reply guard or quiet line pending");
  CHECK(f.bus.writes.size() == 1);
}

void damagedReply(bool overflow) {
  Firmware f;
  f.start("SEN0591");
  f.bus.drained = true;
  auto bytes = REPLY_751_MM;
  if (overflow) {
    bytes.resize(12);
  }
  f.bus.deliver(bytes, overflow ? AckOrigin::Device : AckOrigin::Unknown);
  f.pump();
  f.expect("\"code\":\"FRAME_ERROR\"");
  f.command("@3 latest realtime");
  CHECK(f.serial.output.find("\"raw\":751") == std::string::npos && f.bus.writes.size() == 1);
}

void stalledMonitor() {
  Firmware f;
  f.serial.credit = 0;
  f.command("model SEN0591\nhost baud 9600\nhost baud 4800");
  CHECK(f.serial.cursor < f.serial.input.size());
  f.serial.credit = 3;
  f.pump();
  CHECK(f.bus.baud == 4800 && f.serial.cursor == f.serial.input.size());
  CHECK(f.bus.writes.empty());
}
}  // namespace

int main() {
  startupAndRead("SEN0591");
  startupAndRead("SEN0592");
  stalledDrain(false);
  stalledDrain(true);
  shortWrite();
  damagedReply(false);
  damagedReply(true);
  stalledMonitor();
}
