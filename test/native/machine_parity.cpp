#include <iostream>
#include <limits>
#include <sstream>

#include "ArduinoApplication.h"
#include "HumanConsoleFixture.h"

namespace {
using namespace console_test;

// The script controls only peripheral bytes, the clock and sink capacity. The console under
// test receives every command via feed() and advances its actual scheduler via service().
struct RecordingPort : scheduler_test::Port {
  bool expectBlockRead = false;

  SEN059x::Status begin() { return configure8N1(115200); }
  void observeRx() {}
  bool recoveryReady() const override { return frameClosed && !pending.empty(); }

  SEN059x::example::RxBatch read(std::uint8_t* dst, std::size_t capacity) override {
    if (expectBlockRead && !pending.empty()) {
      CHECK(capacity == 11);
      expectBlockRead = false;
    }
    return Port::read(dst, capacity);
  }

  std::size_t write(const std::uint8_t* src, std::size_t length) override {
    const auto accepted = Port::write(src, length);
    std::printf("tx %u ", static_cast<unsigned>(baud));
    for (auto byte : writes.back()) {
      std::printf("%02x", static_cast<unsigned>(byte));
    }
    std::puts("");
    return accepted;
  }
};

struct DispatcherTerminal : TestTerminal<RecordingPort> {
  using TestTerminal<RecordingPort>::TestTerminal;

  void input(const std::string& line) {
    for (unsigned char byte : line) {
      CHECK(console.feed(byte));
    }
  }

  void pump() {
    for (unsigned i = 0; i < 4; ++i) {
      turn();
    }
    if (sink.limit) {
      flush();
    }
  }

  void admit(const std::string& line) { input(line); }
};

struct ApplicationMonitor : ConsoleStream {
  std::string input;
  std::size_t cursor = 0;
  Sink capture;

  int read() override {
    return cursor < input.size() ? static_cast<unsigned char>(input[cursor++]) : -1;
  }
  std::size_t write(const char* bytes, std::size_t length) override {
    CHECK(length <= 64);
    return capture.write(bytes, length);
  }
};

struct ApplicationTerminal {
  RecordingPort port;
  ApplicationMonitor monitor;
  Sink& sink = monitor.capture;
  ArduinoApplication<RecordingPort> app;

  ApplicationTerminal(const char* frameworkVersion, std::uint64_t boot)
      : app(port, monitor,
            {"abc123", "clean", "Arduino-ESP32", frameworkVersion, "esp32s3",
             "Espressif ESP32-S3-DevKitC-1-N8 (8 MB QD, No PSRAM)"},
            boot) {
    CHECK(app.begin());
    pump();
    CHECK(port.writes.empty() && port.baud == 115200 && !port.transmitting);
    port.time = 1000000;
  }

  void input(const std::string& line) { monitor.input += line; }

  void admit(const std::string& line) {
    input(line);
    // Stop after the newline reaches the dispatcher, before the next owner service.
    for (unsigned i = 0; i < 256 && monitor.cursor < monitor.input.size(); ++i) {
      app.service();
    }
    CHECK(monitor.cursor == monitor.input.size());
  }

  void pump() {
    // Leave the clock fixed while servicing buffered console bytes and UART events.
    for (unsigned i = 0; i < 4096; ++i) {
      app.service();
    }
  }
};

void dumpOutput(const std::string& bytes) {
  std::printf("out ");
  for (unsigned char byte : bytes) {
    std::printf("%02x", static_cast<unsigned>(byte));
  }
  std::puts("");
}

template <class Terminal>
int replay(Terminal& terminal) {
  terminal.pump();
  dumpOutput(terminal.sink.output);
  for (std::string line; std::getline(std::cin, line);) {
    terminal.sink.output.clear();
    if (!line.empty() && line.front() == '^') {
      terminal.admit(line.substr(1) + "\n");
    } else if (!line.empty() && (line.front() == '>' || line.front() == '!')) {
      terminal.input(line.substr(1) + "\n");
      if (line.front() == '>') {
        terminal.pump();
      }
    } else {
      std::istringstream input(line);
      std::string action;
      input >> action;
      if (action == "tick") {
        std::uint64_t delta = 0;
        CHECK(input >> delta);
        terminal.port.time += delta;
      } else if (action == "rx" || action == "rx-block") {
        std::vector<std::uint8_t> reply;
        unsigned byte;
        while (input >> std::hex >> byte) {
          CHECK(byte < 256);
          reply.push_back(static_cast<std::uint8_t>(byte));
        }
        CHECK(!reply.empty() && !terminal.port.transmitting);
        terminal.port.expectBlockRead = action == "rx-block";
        terminal.port.deliver(std::move(reply));
      } else if (action == "hold-drain") {
        terminal.port.drained = false;
      } else if (action == "release-drain") {
        terminal.port.drained = true;
      } else if (action == "expect-de") {
        bool expected = false;
        CHECK(input >> expected);
        CHECK(terminal.port.transmitting == expected);
      } else if (action == "baud-error") {
        std::int32_t detail = 0;
        CHECK(input >> detail);
        terminal.port.configureStatus =
            detail ? SEN059x::Status{SEN059x::Err::IO, detail, "injected baud failure"}
                   : SEN059x::Ok();
      } else if (action == "limit") {
        CHECK(input >> terminal.sink.limit);
      } else if (action == "escaped-drain-fault") {
        // JSON escaping expands each of these adapter bytes to six bytes on the wire.
        static std::array<char, 129> message;
        message.fill('\x01');
        message.back() = '\0';
        terminal.port.drainStatus = {SEN059x::Err::IO, std::numeric_limits<std::int32_t>::min(),
                                     message.data()};
      } else if (action == "drain-fault") {
        terminal.port.drainStatus = {SEN059x::Err::IO, -59, "injected \"drain\" fault"};
      } else {
        CHECK(false && "unknown script instruction");
      }
      terminal.pump();
      CHECK(!terminal.port.expectBlockRead);
    }
    dumpOutput(terminal.sink.output);
  }
  return 0;
}
}  // namespace

int main(int argc, char** argv) {
  if (argc == 4 && std::string(argv[1]) == "--library-identity") {
    DispatcherTerminal terminal{
        {"abc123", "clean", "native-fw", "1.2", "host-cpu", "test-board", argv[2], argv[3]}};
    return replay(terminal);
  }
  if (argc >= 2) {
    CHECK(argc == 2 || (argc == 3 && std::string(argv[2]) == "--new-boot"));
    ApplicationTerminal terminal(argv[1], argc == 2 ? 0x1234567890abcdefULL : 2);
    return replay(terminal);
  }
  CHECK(argc == 1);
  DispatcherTerminal terminal;
  return replay(terminal);
}
