#include <driver/uart.h>
#include <esp_random.h>
#include <esp_system.h>
#include <esp_timer.h>

#include <algorithm>
#include <cstdio>
#include <cstring>

#include "ConsoleApplication.h"
#include "IdfBus.h"

#include <SEN059x/Version.h>
#include <freertos/FreeRTOS.h>
#include <freertos/task.h>
#include <hal/uart_ll.h>
#include <soc/uart_pins.h>

#if !CONFIG_ESP_CONSOLE_NONE
#error "Reserve UART0 for the CLI by selecting CONFIG_ESP_CONSOLE_NONE"
#endif

namespace {
using namespace SEN059x::example;

// UART0 goes to the DevKitC-1 USB-to-UART bridge. The application owns both FIFOs.
class Monitor final : public ConsoleStream {
 public:
  esp_err_t begin() {
    if (uart_is_driver_installed(UART_NUM_0)) {
      return ESP_ERR_INVALID_STATE;
    }
    uart_config_t config{};
    config.baud_rate = 115200;
    config.data_bits = UART_DATA_8_BITS;
    config.parity = UART_PARITY_DISABLE;
    config.stop_bits = UART_STOP_BITS_1;
    config.flow_ctrl = UART_HW_FLOWCTRL_DISABLE;
    config.source_clk = UART_SCLK_DEFAULT;
    const auto err = uart_param_config(UART_NUM_0, &config);
    if (err != ESP_OK) {
      return err;
    }
    uart_ll_disable_intr_mask(uart_, UART_LL_INTR_MASK);
    return uart_set_pin(UART_NUM_0, U0TXD_GPIO_NUM, U0RXD_GPIO_NUM, UART_PIN_NO_CHANGE,
                        UART_PIN_NO_CHANGE);
  }

  int read() override {
    constexpr auto errors =
        UART_INTR_RXFIFO_OVF | UART_INTR_FRAM_ERR | UART_INTR_PARITY_ERR | UART_INTR_BRK_DET;
    std::uint8_t byte{};
    const bool received = uart_ll_get_rxfifo_len(uart_) != 0;
    if (received) {
      uart_ll_read_rxfifo(uart_, &byte, 1);
    }
    // Sample sticky faults after extraction so a damaged terminator cannot dispatch a command.
    const auto faults = uart_ll_get_intraw_mask(uart_) & errors;
    if (faults) {
      uart_ll_clr_intsts_mask(uart_, faults);
      uart_ll_rxfifo_rst(uart_);
      return 0;  // Poison the current CLI line through the next terminator after losing bytes.
    }
    return received ? byte : -1;
  }

  std::size_t write(const char* bytes, std::size_t length) override {
    const auto count = std::min<std::size_t>(length, uart_ll_get_txfifo_len(uart_));
    uart_ll_write_txfifo(uart_, reinterpret_cast<const std::uint8_t*>(bytes), count);
    return count;
  }

 private:
  uart_dev_t* const uart_ = UART_LL_GET_HW(UART_NUM_0);
};

void wakeMainTask(void* task) {
  xTaskNotifyGive(static_cast<TaskHandle_t>(task));
}
}  // namespace

extern "C" void app_main() {
  static Monitor monitor;
  ESP_ERROR_CHECK(monitor.begin());
  static IdfBus bus;
  const ConsoleIdentity identity{SEN059x::GIT_COMMIT,   SEN059x::GIT_STATUS, "ESP-IDF",
                                 esp_get_idf_version(), CONFIG_IDF_TARGET,   "ESP32-S3-DevKitC-1"};
  std::uint64_t bootId;
  esp_fill_random(&bootId, sizeof(bootId));
  static ConsoleApplication<IdfBus> app(bus, monitor, identity, bootId);
  const auto init = app.begin();
  if (!init) {
    char message[80];
    std::snprintf(message, sizeof(message), "RS485 initialization failed (%ld)\n",
                  static_cast<long>(init.detail));
    monitor.write(message, std::strlen(message));
  }
  esp_timer_create_args_t args{};
  args.callback = wakeMainTask;
  args.arg = xTaskGetCurrentTaskHandle();
  args.name = "sen059x_poll";
  esp_timer_handle_t timer;
  ESP_ERROR_CHECK(esp_timer_create(&args, &timer));
  constexpr std::uint64_t tickUs = (1000000ULL + configTICK_RATE_HZ - 1) / configTICK_RATE_HZ;
  for (;;) {
    const auto wake = app.service();
    const auto now = bus.nowUs();
    auto waitUs = wake > now ? wake - now : 1;
    if (bus.transmitting() && wake != UINT64_MAX) {
      waitUs = std::min<std::uint64_t>(waitUs, 50);  // Sample physical drain for turnaround.
    }
    if (waitUs >= tickUs) {
      vTaskDelay(1);
    } else {
      // Block the main task even for sub-tick polls so idle and lower priority tasks can run
      // throughout a long measurement. A one-tick fallback also bounds a delayed timer callback.
      ESP_ERROR_CHECK(esp_timer_start_once(timer, waitUs));
      ulTaskNotifyTake(pdTRUE, 1);
      esp_timer_stop(timer);  // Already stopped when the one-shot delivered the notification.
    }
  }
}
