#include <algorithm>
#include <cstdio>
#include <cstdlib>
#include <string>
#include <vector>

#include "ConsoleApplication.h"
#include "IdfBus.h"
#include "IdfTestUart.h"

namespace {
using namespace SEN059x;
using namespace SEN059x::example;
using namespace idf_test;

// Manufacturer example 2, address 1, realtime distance register 0x0101.
const Bytes REQUEST{1, 3, 1, 1, 0, 1, 0xD4, 0x36};
const Bytes REPLY{1, 3, 2, 2, 0xEF, 0xF8, 0xA8};
// Table 2, switch threshold (0x0206), operation cases 100 mm and 750 mm.
const Bytes READ_THRESHOLD{1, 3, 2, 6, 0, 1, 0x65, 0xB3};
const Bytes THRESHOLD_100{1, 3, 2, 0, 100, 0xB9, 0xAF};
const Bytes THRESHOLD_750{1, 3, 2, 2, 0xEE, 0x39, 0x68};
const Bytes WRITE_THRESHOLD{1, 6, 2, 6, 2, 0xEE, 0xE9, 0x5F};
const Bytes VENDOR_THRESHOLD{255, 6, 2, 6, 2, 0xEE, 0xFC, 0x81};

struct Firmware {
  IdfBus bus;
  Monitor serial;
  ConsoleApplication<IdfBus> app{bus, serial, {}, 1};
  const std::uint64_t ready = uart.time + 1000000;
  unsigned requestId = 1;  // The initial session consumes request 1.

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
  void machineCommand(const std::string& line) {
    command("@" + std::to_string(++requestId) + " " + line);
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
  f.advance(1750);  // Dispatch follows one closure of silence after the settled late reply.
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
  // The silent timeout settled after its late-reply guard. The console accepts new work and
  // the owner first sends the attribution marker (real-time plus temperature) to address 1.
  f.command("@4 read realtime");
  f.expect("\"phase\":\"accepted\"");
  CHECK(uart.writes.size() == 2 && uart.writes.back() == Bytes({1, 3, 1, 1, 0, 2, 0x94, 0x37}));
}

void readThreshold(Firmware& f, const Bytes& reply) {
  const auto before = uart.writes.size();
  f.machineCommand("config read threshold");
  CHECK(uart.writes.size() == before + 1 && uart.writes.back() == READ_THRESHOLD);
  f.advance(695);
  f.drain();
  f.advance(8000);
  f.reply(reply);
  f.expect("\"code\":\"OK\"");
}

void startThresholdWrite(Firmware& f, bool vendor, bool machine) {
  if (vendor) {
    f.command("profile dfrobot-isolated");
    f.expect("dfrobot-isolated");
  }
  readThreshold(f, THRESHOLD_100);
  const auto before = uart.writes.size();
  const std::string plan = vendor ? "broadcast set threshold 750" : "config set threshold 750";
  if (machine) {
    f.machineCommand(plan);
    f.expect("\"requested\":750");
    f.machineCommand("maintenance on isolated");
    f.expect("\"code\":\"OK\"");
  } else {
    f.command(plan);
    f.expect("Preview");
    f.command("maintenance on isolated");
    f.expect("Maintenance on isolated");
  }
  CHECK(uart.writes.size() == before);
  if (machine) {
    f.machineCommand(plan + " confirm");
    f.expect("\"phase\":\"accepted\"");
  } else {
    f.command(plan + " confirm");
    f.expect("Accepted operation");
  }
  CHECK(uart.de && uart.writes.size() == before + 1);
  CHECK(uart.writes.back() == (vendor ? VENDOR_THRESHOLD : WRITE_THRESHOLD));
  f.serial.output.clear();  // Check only the terminal from here on.
}

void checkThreshold(Firmware& f, bool verified) {
  const auto before = uart.writes.size();
  f.machineCommand("settings");
  f.expect(verified ? "\"raw\":750,\"value\":750,\"valid\":true,\"trusted\":true"
                    : "\"raw\":100,\"value\":100,\"valid\":true,\"trusted\":false");
  CHECK(uart.writes.size() == before);
}

void thresholdWrite(const std::string& sku, bool echoDuringTx) {
  Firmware f(sku);
  uart.time = f.ready;
  startThresholdWrite(f, false, true);
  if (echoDuringTx) {
    uart.rx = WRITE_THRESHOLD;  // Exact echo arrived while /RE should be disabled.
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
    uart.rx = WRITE_THRESHOLD;
    f.pump();
    uart.rxBusy = true;  // An empty FIFO with a busy RX shifter cannot close an FC06.
    f.advance(1750);
    CHECK(uart.writes.size() == 2);
    uart.rxBusy = false;
    f.advance(1750);
    CHECK(uart.writes.size() == 3 && uart.writes.back() == READ_THRESHOLD);
    f.drain();
    f.reply(THRESHOLD_750);
    f.expect("\"verified\":true");
    f.expect("\"code\":\"OK\"");
  }
}

void verifyAfterExpiry(const std::string& sku, bool machine) {
  Firmware f(sku);
  uart.time = f.ready;
  f.command("config read threshold");
  CHECK(uart.writes == std::vector<Bytes>{READ_THRESHOLD});
  f.advance(695);
  f.drain();
  f.advance(54153 - 695);  // Ordinary one-word deadline.
  f.expect("TIMEOUT");
  f.advance(22358);  // Guard, seven-byte serialization and closure.
  f.machineCommand("status");
  f.expect("\"quarantined\":[{\"address\":1,\"baud\":115200}]");
  f.advance(1000000);
  f.machineCommand("status");
  f.expect("\"quarantined\":[]");
  startThresholdWrite(f, false, machine);
  const auto start = uart.time;
  f.advance(695);
  f.drain();
  uart.time = start + 3250;
  f.reply(WRITE_THRESHOLD);  // Includes 1,750 us of silence.
  CHECK(uart.de && uart.writes.size() == 4 && uart.writes.back() == READ_THRESHOLD);
  f.advance(695);
  f.drain();
  uart.time = start + 33250;
  f.reply(THRESHOLD_750);
  f.expect(machine ? "\"acknowledged\":true" : "FC06 ACK OK");
  f.expect(machine ? "\"verified\":true" : "verified=true");
  f.expect(machine ? "\"elapsedMs\":35" : "FC03 readback OK");
  CHECK(uart.writes.size() == 4 && !uart.de);
  checkThreshold(f, true);
}

void lostThresholdAck(const std::string& sku) {
  Firmware f(sku);
  uart.time = f.ready;
  startThresholdWrite(f, false, true);
  f.advance(695);
  f.drain();
  f.advance(108393 - 695);
  f.expect("\"code\":\"TIMEOUT\"");
  f.expect("\"acknowledged\":false");
  f.expect("\"effectUncertain\":true");
  checkThreshold(f, false);
  f.advance(30000);
  f.advance(1000000);  // Settlement and quarantine expiry cannot confirm the write.
  checkThreshold(f, false);
  CHECK(uart.writes.size() == 2);
  readThreshold(f, THRESHOLD_750);
  checkThreshold(f, true);
}

void checkVendorResult(Firmware& f, bool machine, bool timeout, bool responder) {
  if (machine) {
    f.expect("\"primary\":{\"code\":\"OK\"");
    f.expect(timeout ? "\"cleanupCode\":\"TIMEOUT\"" : "\"cleanupCode\":\"OK\"");
    f.expect(timeout ? "\"settlementRequired\":true" : "\"settlementRequired\":false");
    f.expect(responder ? "\"vendorReply\":true" : "\"vendorReply\":false");
    f.expect(responder ? "\"responderAddress\":1" : "\"responderAddress\":null");
    f.expect("\"writeTx\":\"complete\"");
    f.expect("\"effectUncertain\":true");
    f.expect("\"acknowledged\":false");
    f.expect("\"verified\":false");
    f.expect("\"endpointTrusted\":true");
  } else {
    f.expect("Primary OK");
    f.expect(timeout ? "Cleanup TIMEOUT" : "Cleanup OK");
    f.expect(responder ? "FC06 echo from address 1 (diagnostic only)"
                       : "Vendor reply: none qualified");
    f.expect("verified=false");
  }
  checkThreshold(f, false);
  f.machineCommand("health");
  f.expect("\"totalFailures\":0,\"totalSuccess\":1");  // Only the initial addressed read.
  CHECK(uart.writes.size() == 2 && !uart.de);
}

void vendorDeadline(const std::string& sku, bool machine, unsigned last, unsigned poll,
                    bool timeout) {
  Firmware f(sku);
  uart.time = f.ready;
  startThresholdWrite(f, true, machine);
  const auto start = uart.time;
  f.advance(695);
  f.drain();
  // Keep the receiver busy past the nominal close. Observe each byte without adding silence.
  for (unsigned at = 53000; at < last; at += 1500) {
    uart.time = start + at;
    uart.rx = {1};
    f.pump();
  }
  uart.time = start + last;
  uart.rx = {1};
  f.pump();
  CHECK(f.serial.output.empty());
  uart.time = start + poll;
  f.pump();
  checkVendorResult(f, machine, timeout, false);
}

void vendorResponder(const std::string& sku, bool machine, bool split) {
  Firmware f(sku);
  uart.time = f.ready;
  startThresholdWrite(f, true, machine);
  f.advance(695);
  f.drain();
  f.advance(14000 - 695);
  if (split) {
    f.reply({1, 6, 2, 6});  // Observe closure before the second fragment.
    f.advance(4000 - 1750);
    f.reply({2, 0xEE, 0xE9, 0x5F});
  } else {
    f.reply(WRITE_THRESHOLD);
  }
  f.advance(53140 - (split ? 18000 : 14000) - 1750);
  checkVendorResult(f, machine, false, !split);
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

int main() {
  for (const std::string sku : {"SEN0591", "SEN0592"}) {
    for (const auto test : {startupAndRead, shortWrite, stalledDrain, silentWithStalledConsole,
                            failedDrain, lostThresholdAck}) {
      uart = Uart{};
      test(sku);
    }
    for (const bool echo : {false, true}) {
      uart = Uart{};
      thresholdWrite(sku, echo);
    }
    for (const bool machine : {false, true}) {
      uart = Uart{};
      verifyAfterExpiry(sku, machine);
      for (const bool split : {false, true}) {
        uart = Uart{};
        vendorResponder(sku, machine, split);
      }
      for (const auto last : {60989u, 60990u, 62240u}) {
        uart = Uart{};
        vendorDeadline(sku, machine, last, 63990, last != 60989);
      }
      uart = Uart{};
      vendorDeadline(sku, machine, 62240, 62740, true);
    }
    // ESP32-S3 UART parity, framing and FIFO overflow interrupt masks.
    for (const auto error : {4u, 8u, 16u}) {
      uart = Uart{};
      damagedRead(sku, error);
    }
  }
}
