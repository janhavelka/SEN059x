# ESP32-S3 bring-up console

Use a point-to-point RS485 link with one known SEN0591 or SEN0592 and one bus owner. The
console runs on `Serial` at 115200 baud. `Serial2` starts at the factory setting of 115200
baud, 8N1, with address 1 selected. A human or machine session can attach without sending
a sensor frame.

## Wiring and power

| ESP32-S3 or sensor | Transceiver or supply |
| --- | --- |
| GPIO16 (RX) | RO, 3.3 V logic |
| GPIO17 (TX) | DI, 3.3 V logic |
| GPIO4 (direction) | Tie DE and active-low /RE together. Low enables receive. High enables transmit and disables the local receiver. |
| White and yellow sensor wires | White to RS485 A, yellow to B. Check the transceiver's terminal labels. |
| Black sensor wire | Common ground with the ESP32-S3, sensor supply and transceiver |
| Red sensor wire | SEN0591 accepts 3.3–12 V. SEN0592 accepts 3.3–24 V. |

Select the SKU from its part marking or installation record. Use a transceiver with a
defined idle level at the MCU RX input while /RE disables RO. For another board, set
`SEN059X_RX_GPIO`, `SEN059X_TX_GPIO` and `SEN059X_DE_GPIO` to three available GPIOs.
The build rejects overlaps with the console (UART0 RX44/TX43 on this board, or GPIO19/20
for USB CDC). The defaults and exact framework packages are in the [primary profile](../arduino-primary.ini).

Power the sensor before starting or resetting the ESP32-S3. For an independent sensor
supply, confirm power at the sensor, then reset the controller to start a fresh one-second
hold. Repeat after a sensor power interruption. The board has no sensor power-good input.
During the hold, `help`, model selection, status and machine attachment work. A live
request returns `NOT_INITIALIZED` and must be issued again after the interval. Both SKU
specifications allow up to 1000 ms for power-on. [Device ratings and wire colors](../../docs/reference/hardware.md)

## Build and read

From the repository root with PlatformIO Core 6.2.0, build for the ESP32-S3-DevKitC-1.

```sh
pio run --project-dir examples/01_basic_bringup_cli -e sen059x-cli-esp32s3
pio pkg list --project-dir examples/01_basic_bringup_cli -e sen059x-cli-esp32s3
```

Open the board's console at 115200 baud. For a unit marked SEN0591, enter the following
commands. Use `model SEN0592` for the 5 m unit. `read realtime` starts a measurement.

```text
model SEN0591
read realtime
latest realtime
```

The shared command reference covers machine attachment, configuration previews, writes,
verification, and cached diagnostics. [Console commands](../../docs/prompts/CLI_CONTRACT.md)

## UART evidence and recovery

The application owns both the Serial2 hardware FIFO and the direction pin. Each send
checks available space once and accepts at most eight bytes. Each drain poll samples
FIFO count and transmitter state. DE stays high through the last stop bit, including
after a timeout while the transmitter is still busy. The console keeps servicing input,
output and deadlines. The adapter retains receive bytes and hardware error flags through
turnaround. A short send, overrun or uncertain reply remains visible in `drv`.

Device-origin attribution depends on the dedicated sensor and the tied DE and /RE wiring.
RX activity already present across transmit makes the origin uncertain. Stable FIFO depth
and an idle receiver for the baud-specific RTU interval supply boundary evidence. The
adapter has no per-byte arrival timestamps. Gaps entirely inside a buffered burst may go
unobserved. Physical direction timing and echo behavior still require a fixture capture.

A retired full request can settle on a separately observed, complete device reply. Recovery
discards that reply. If drain, frame boundaries or reply origin remain uncertain, the owner
keeps the bus unavailable to new requests. For a partial send or lost reply, stop the
controller, isolate and power-cycle the sensor, then reconnect the settled link and repeat
the startup procedure. The adapter has no independent input to confirm a remote reset.
Use addressed readback to establish any setting affected by an interrupted write.
