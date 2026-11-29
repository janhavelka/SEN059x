#include <Arduino.h>

#include <esp_random.h>

#include <algorithm>
#include <optional>

#include "ArduinoApplication.h"
#include "ArduinoBus.h"

#include <SEN059x/Version.h>
#include <hal/uart_ll.h>

namespace {
using namespace SEN059x::example;

class Monitor final : public ConsoleStream {
 public:
  int read() override { return Serial.read(); }

  std::size_t write(const char* bytes, std::size_t length) override {
    const auto* data = reinterpret_cast<const std::uint8_t*>(bytes);
#if ARDUINO_USB_CDC_ON_BOOT
    if (!Serial) {
      return 0;
    }
    const auto count = std::min<std::size_t>(length, Serial.availableForWrite());
    return count ? Serial.write(data, count) : 0;
#else
    // Serial is UART0 here. This example is its sole application writer. One FIFO sample
    // and at most 64 register writes keep a stalled monitor out of the sensor deadline.
    auto* uart = UART_LL_GET_HW(0);
    const auto count = std::min<std::size_t>(length, uart_ll_get_txfifo_len(uart));
    uart_ll_write_txfifo(uart, data, count);
    return count;
#endif
  }
};

ArduinoBus bus;
Monitor monitor;
std::optional<ArduinoApplication<ArduinoBus>> app;
}  // namespace

void setup() {
  Serial.begin(115200);
#if ARDUINO_USB_CDC_ON_BOOT
  Serial.setTxTimeoutMs(0);
#endif
  const ConsoleIdentity identity{SEN059x::GIT_COMMIT,     SEN059x::GIT_STATUS, "Arduino-ESP32",
                                 ESP_ARDUINO_VERSION_STR, CONFIG_IDF_TARGET,   ARDUINO_BOARD};
  std::uint64_t boot;
  esp_fill_random(&boot, sizeof(boot));
  app.emplace(bus, monitor, identity, boot);
  const auto status = app->begin();
  if (!status) {
    constexpr char message[] = "RS485 initialization failed. Check wiring and host UART.\n";
    monitor.write(message, sizeof(message) - 1);
  }
}

void loop() {
  app->service();
}
