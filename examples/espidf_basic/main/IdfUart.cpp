#include "IdfUart.h"

#include <driver/gpio.h>
#include <driver/uart.h>
#include <esp_rom_sys.h>
#include <esp_timer.h>

#include <algorithm>

#include <hal/gpio_ll.h>
#include <hal/uart_ll.h>
#include <soc/uart_pins.h>

#ifndef SEN059X_RX_GPIO
#define SEN059X_RX_GPIO 16
#endif
#ifndef SEN059X_TX_GPIO
#define SEN059X_TX_GPIO 17
#endif
#ifndef SEN059X_DE_GPIO
#define SEN059X_DE_GPIO 4
#endif

namespace SEN059x::example::idf_uart {
namespace {
constexpr int RX = SEN059X_RX_GPIO;
constexpr int TX = SEN059X_TX_GPIO;
constexpr int DE = SEN059X_DE_GPIO;
constexpr auto PORT = UART_NUM_2;
constexpr bool outsideConsole(int pin) {
  return pin != U0RXD_GPIO_NUM && pin != U0TXD_GPIO_NUM;
}
static_assert(RX < GPIO_NUM_MAX && GPIO_IS_VALID_GPIO(RX) && TX < GPIO_NUM_MAX &&
                  GPIO_IS_VALID_OUTPUT_GPIO(TX) && DE < GPIO_NUM_MAX &&
                  GPIO_IS_VALID_OUTPUT_GPIO(DE),
              "Choose valid ESP32-S3 RS485 GPIOs");
static_assert(RX != TX && RX != DE && TX != DE, "RS485 RX, TX and DE must be distinct");
static_assert(outsideConsole(RX) && outsideConsole(TX) && outsideConsole(DE),
              "RS485 pins overlap UART0 console");
constexpr auto ERRORS =
    UART_INTR_RXFIFO_OVF | UART_INTR_PARITY_ERR | UART_INTR_FRAM_ERR | UART_INTR_BRK_DET;
auto* const uart = UART_LL_GET_HW(PORT);
}  // namespace

Status begin() {
  if (uart_is_driver_installed(PORT)) {
    return {Err::BUS_BUSY, ESP_ERR_INVALID_STATE, "UART2 already has a driver"};
  }
  // Preload the receive level before enabling the DE output.
  gpio_ll_set_level(GPIO_LL_GET_HW(0), DE, 0);
  gpio_config_t de{};
  de.pin_bit_mask = 1ULL << DE;
  de.mode = GPIO_MODE_OUTPUT;
  auto err = gpio_config(&de);
  if (err != ESP_OK) {
    return {Err::IO, err, "Could not select RS485 receive"};
  }
  uart_config_t config{};
  config.baud_rate = 115200;
  config.data_bits = UART_DATA_8_BITS;
  config.parity = UART_PARITY_DISABLE;
  config.stop_bits = UART_STOP_BITS_1;
  config.flow_ctrl = UART_HW_FLOWCTRL_DISABLE;
  config.source_clk = UART_SCLK_DEFAULT;
  err = uart_param_config(PORT, &config);
  if (err != ESP_OK) {
    return {Err::IO, err, "UART2 configuration failed"};
  }
  // Keep FIFO bytes and raw error flags under this one owner's control. Installing
  // the IDF ring-buffer driver would let its ISR consume that evidence between polls.
  uart_ll_disable_intr_mask(uart, UART_LL_INTR_MASK);
  err = uart_set_pin(PORT, TX, RX, UART_PIN_NO_CHANGE, UART_PIN_NO_CHANGE);
  return err == ESP_OK ? Ok() : Status{Err::IO, err, "UART2 pin routing failed"};
}

std::uint64_t nowUs() {
  return static_cast<std::uint64_t>(esp_timer_get_time());
}

Status setBaud(std::uint32_t baud) {
  const auto err = uart_set_baudrate(PORT, baud);
  return err == ESP_OK ? Ok() : Status{Err::IO, err, "UART2 baud configuration failed"};
}

void setDirection(bool transmit) {
  gpio_ll_set_level(GPIO_LL_GET_HW(0), DE, transmit);
  if (transmit) {
    esp_rom_delay_us(30);  // Bounded transceiver-enable allowance used by the bring-up probe.
  }
}

std::size_t writeFifo(const std::uint8_t* bytes, std::size_t count) {
  const auto accepted = std::min<std::size_t>(count, uart_ll_get_txfifo_len(uart));
  uart_ll_write_txfifo(uart, bytes, accepted);
  return accepted;
}

Status txDrained(bool& idle) {
  idle = false;
  if (!uart_ll_is_enabled(PORT)) {
    return {Err::IO, ESP_ERR_INVALID_STATE, "UART2 drain unavailable"};
  }
  idle = uart_ll_is_tx_idle(uart);  // Requires an empty FIFO and an idle physical shifter.
  return Ok();
}

Receiver receiver() {
  const auto active = uart->fsm_status.st_urx_out != UART_LL_FSM_IDLE;
  const auto count = uart_ll_get_rxfifo_len(uart);
  const auto errors = uart_ll_get_intraw_mask(uart) & ERRORS;
  return {count, active, errors, (errors & UART_INTR_RXFIFO_OVF) != 0};
}

void readFifo(std::uint8_t* dst, std::size_t copied, std::size_t total) {
  uart_ll_read_rxfifo(uart, dst, copied);
  // Account for excess input without indexing beyond the caller's capacity.
  for (auto i = copied; i < total; ++i) {
    (void)uart->fifo.val;
  }
}

void clearErrors(std::uint32_t mask) {
  uart_ll_clr_intsts_mask(uart, mask);
}

}  // namespace SEN059x::example::idf_uart
