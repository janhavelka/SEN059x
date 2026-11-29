#include "ArduinoBus.h"

#include <Arduino.h>

#include <driver/gpio.h>
#include <driver/uart.h>
#include <esp_timer.h>

#include <algorithm>
#include <array>

#include "../../common/ExchangeTiming.h"

#include <hal/uart_ll.h>

namespace SEN059x::example {
namespace {
constexpr int BUS_RX = SEN059X_RX_GPIO;
constexpr int BUS_TX = SEN059X_TX_GPIO;
constexpr int BUS_DE = SEN059X_DE_GPIO;
constexpr int CONSOLE_RX = ARDUINO_USB_CDC_ON_BOOT ? 19 : RX;
constexpr int CONSOLE_TX = ARDUINO_USB_CDC_ON_BOOT ? 20 : TX;
constexpr bool outsideConsole(int pin) {
  return pin != CONSOLE_RX && pin != CONSOLE_TX;
}
static_assert(BUS_RX < GPIO_NUM_MAX && GPIO_IS_VALID_GPIO(BUS_RX) && BUS_TX < GPIO_NUM_MAX &&
                  GPIO_IS_VALID_OUTPUT_GPIO(BUS_TX) && BUS_DE < GPIO_NUM_MAX &&
                  GPIO_IS_VALID_OUTPUT_GPIO(BUS_DE),
              "Choose valid ESP32-S3 RS485 GPIOs");
static_assert(BUS_TX != BUS_RX && BUS_TX != BUS_DE && BUS_RX != BUS_DE,
              "RS485 RX, TX and DE must be distinct");
static_assert(outsideConsole(BUS_RX) && outsideConsole(BUS_TX) && outsideConsole(BUS_DE),
              "RS485 pins overlap the active Serial console");
constexpr auto DE = static_cast<gpio_num_t>(BUS_DE);
constexpr auto PORT = UART_NUM_2;
auto* const uart = UART_LL_GET_HW(PORT);
constexpr auto ERRORS =
    UART_INTR_RXFIFO_OVF | UART_INTR_FRAM_ERR | UART_INTR_PARITY_ERR | UART_INTR_BRK_DET;

bool rxActive() {
  return uart->fsm_status.st_urx_out != UART_LL_FSM_IDLE;
}

bool cleanReceiver() {
  return !rxActive() && uart_ll_get_rxfifo_len(uart) == 0 &&
         (uart_ll_get_intraw_mask(uart) & ERRORS) == 0;
}
}  // namespace

Status ArduinoBus::begin() {
  // Set the output latch low before enabling the driver pin.
  auto err = gpio_set_level(DE, 0);
  if (err == ESP_OK) {
    gpio_config_t config{};
    config.pin_bit_mask = 1ULL << BUS_DE;
    config.mode = GPIO_MODE_OUTPUT;
    err = gpio_config(&config);
  }
  if (err != ESP_OK) {
    return {Err::IO, err, "Could not select RS485 receive"};
  }
  Serial2.begin(baud_, SERIAL_8N1, BUS_RX, BUS_TX);
  if (!Serial2) {
    return {Err::IO, 0, "Serial2 initialization failed"};
  }
  // No Serial2 writes, callbacks or background FIFO drains after this handoff. The hardware
  // FIFO and raw error latches retain RX across direction changes and foreground stalls.
  err = uart_disable_intr_mask(PORT, UART_LL_INTR_MASK);
  if (err != ESP_OK || Serial2.available() != 0) {
    return {Err::IO, err, "Could not acquire a settled Serial2 receiver"};
  }
  ready_ = true;
  resetObservation();
  return Ok();
}

std::uint64_t ArduinoBus::nowUs() const {
  return static_cast<std::uint64_t>(esp_timer_get_time());
}

bool ArduinoBus::supportsBaud(std::uint32_t baud) const {
  Baud code{};
  return valueToBaud(baud, code);
}

Status ArduinoBus::configure8N1(std::uint32_t baud) {
  std::uint32_t interCharacter = 0, closure = 0;
  if (!rtuTiming(baud, interCharacter, closure)) {
    return {Err::UNSUPPORTED, 0, "Unsupported sensor baud"};
  }
  if (!ready_ || !uart_ll_is_enabled(PORT)) {
    return {Err::NOT_INITIALIZED, 0, "Serial2 unavailable"};
  }
  if (transmitting_) {
    return {Err::BUS_BUSY, 0, "Serial2 is transmitting"};
  }
  if (baud != baud_) {
    const auto err = uart_set_baudrate(PORT, baud);  // Leaves 8N1, pin routing and FIFO intact.
    if (err != ESP_OK) {
      return {Err::IO, err, "Serial2 baud configuration failed"};
    }
    baud_ = baud;
    interCharacterUs_ = interCharacter;
    closureUs_ = closure;
    resetObservation();
  }
  return Ok();
}

void ArduinoBus::setTransmit(bool enabled) {
  if (ready_) {
    // The tied /RE disables local echo. Any preceding data or activity while the receiver
    // should have been disabled invalidates that evidence for this exchange.
    deviceOrigin_ = enabled ? cleanReceiver() : deviceOrigin_ && cleanReceiver();
    gpio_set_level(DE, enabled);
    transmitting_ = enabled;
    if (enabled) {
      delayMicroseconds(30);  // Same bounded transceiver-enable allowance as the original probe.
    } else {
      resetObservation();
    }
  }
}

std::size_t ArduinoBus::write(const std::uint8_t* bytes, std::size_t length) {
  if (!ready_ || !transmitting_ || !uart_ll_is_enabled(PORT)) {
    return 0;
  }
  const auto count = std::min({length, std::size_t{8}, std::size_t{uart_ll_get_txfifo_len(uart)}});
  uart_ll_write_txfifo(uart, bytes, count);
  return count;
}

Status ArduinoBus::txDrained(bool& drained) {
  drained = false;
  if (!ready_ || !uart_ll_is_enabled(PORT)) {
    return {Err::IO, 0, "Serial2 drain unavailable"};
  }
  drained = uart_ll_is_tx_idle(uart);  // Both FIFO empty and TX state machine idle.
  return Ok();
}

void ArduinoBus::resetObservation() {
  lastActivityUs_ = nowUs();
  fifoCount_ = 0;
  quiet_ = false;
  betweenBytes_ = false;
  overInterCharacter_ = false;
  frameStarted_ = false;
  gapError_ = false;
}

void ArduinoBus::observeRx() {
  if (!ready_ || transmitting_ || !uart_ll_is_enabled(PORT)) {
    return;
  }
  const auto before = nowUs();
  const bool busy = rxActive();
  const auto count = uart_ll_get_rxfifo_len(uart);
  if (busy || count != fifoCount_) {
    if (quiet_ && fifoCount_ == 0) {
      frameStarted_ = true;
    } else if (overInterCharacter_ && (betweenBytes_ || fifoCount_)) {
      gapError_ = true;
    }
    lastActivityUs_ = nowUs();
    quiet_ = false;
    overInterCharacter_ = false;
    fifoCount_ = count;
  } else {
    // With exclusive FIFO ownership, another completed byte would change depth or latch
    // overflow. Checking receiver state also excludes a final byte still on the wire.
    const auto silence = before - lastActivityUs_;
    quiet_ = silence >= closureUs_;
    overInterCharacter_ = silence > interCharacterUs_;
  }
}

RxBatch ArduinoBus::read(std::uint8_t* dst, std::size_t capacity) {
  RxBatch batch;
  if (!ready_ || !uart_ll_is_enabled(PORT)) {
    batch.uartStatus = {Err::IO, 0, "Serial2 receiver unavailable"};
    return batch;
  }
  observeRx();
  // One snapshot, at most one physical FIFO. Drain excess too, including for a zero-capacity
  // destination. A subsequent read sees any later arrivals.
  std::array<std::uint8_t, UART_LL_FIFO_DEF_LEN> bytes;
  batch.total = std::min(fifoCount_, bytes.size());
  batch.copied = std::min(capacity, batch.total);
  batch.origin = deviceOrigin_ ? AckOrigin::Device : AckOrigin::Unknown;
  batch.allowForegroundClosure = false;
  batch.wireFrameClosed = quiet_;
  batch.wireFrameStarted = frameStarted_ && batch.total;
  if (gapError_) {
    batch.wireGapUs = interCharacterUs_ + 1;  // Proven lower bound from successive samples.
  }
  if (batch.total) {
    uart_ll_read_rxfifo(uart, bytes.data(), batch.total);
    std::copy_n(bytes.data(), batch.copied, dst);
    resetObservation();
    betweenBytes_ = true;
  }
  const auto errors = uart_ll_get_intraw_mask(uart) & ERRORS;
  if (errors) {
    uart_ll_clr_intsts_mask(uart, errors);
    batch.overflow = (errors & UART_INTR_RXFIFO_OVF) != 0;
    batch.uartStatus = {Err::IO, static_cast<std::int32_t>(errors), "Serial2 receive error"};
    deviceOrigin_ = false;
    resetObservation();
  }
  return batch;
}

}  // namespace SEN059x::example
