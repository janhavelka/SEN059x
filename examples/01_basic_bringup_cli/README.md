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
for USB CDC). For a checkout build, replace the three GPIO values under `build_flags` in
[arduino-primary.ini](../arduino-primary.ini). Both DevKitC-1 console environments use these defaults.

Power the sensor before starting or resetting the ESP32-S3. For an independent sensor
supply, confirm power at the sensor, then reset the controller to start a fresh one-second
hold. Repeat after a sensor power interruption. The board has no sensor power-good input.
During the hold, `help`, model selection, status and machine attachment work. A live
request returns `NOT_INITIALIZED` and must be issued again after the interval. Both SKU
specifications allow up to 1000 ms for power-on. [Device ratings and wire colors](../../docs/reference/hardware.md)

## Build and open the console

From the repository root with PlatformIO Core 6.2.0, build for the ESP32-S3-DevKitC-1.

```sh
pio --version
pio run --project-dir examples/01_basic_bringup_cli -e sen059x-cli-esp32s3
pio pkg list --project-dir examples/01_basic_bringup_cli -e sen059x-cli-esp32s3
```

For the FieldCore profile, use a separate PlatformIO Core 6.1.19 installation and set
`PLATFORMIO_CORE_DIR` to a separate directory before building. Both profiles use the same
console and GPIO defaults. The official platform 8.0.0 uses Arduino-ESP32 3.3.12.
The pioarduino 55.03.311 release uses Arduino-ESP32 3.3.11. Both use ESP-IDF 5.5.5.

```sh
pio --version
pio run --project-dir examples/01_basic_bringup_cli -e sen059x-cli-fieldcore-esp32s3
pio pkg list --project-dir examples/01_basic_bringup_cli -e sen059x-cli-fieldcore-esp32s3
```

The `sen059x-cli-usb-rs485` environment builds the same console for the maintainer's HIL
bench board: RS485 TX on GPIO16, DE and /RE on GPIO17, RX on GPIO18, console on the
native USB CDC port and 4 MB flash. The two environments above keep the DevKitC-1 wiring.
Give another board its own environment with its pins and flash size.

Connect the ESP32-S3's USB-to-UART port and run `pio device list` to identify its serial
port. Substitute that port for `COM7` below. For the FieldCore profile use
`-e sen059x-cli-fieldcore-esp32s3` on the upload command.

```sh
pio run --project-dir examples/01_basic_bringup_cli -e sen059x-cli-esp32s3 -t upload --upload-port COM7
pio device monitor --baud 115200 --port COM7
```

If the firmware was built with USB CDC on boot, use the board's native USB connector
and its CDC port instead. Exit the monitor with Ctrl+C before another upload.
`ver` displays the compiled framework version, target and board. A machine client
can use `@1 session bench_A` to get the same identity and the current endpoint.
The host runner opens the port with DTR and RTS low, so attaching does not reset
the board.
[Grouped operator commands](../../docs/operator-cli.md) · [Host runner](../python/README.md)

## Measurements and settings

Select the model from the device marking. The commands below start at the factory
endpoint. For a previously commissioned unit, select its actual address with
`useaddr` and configure the host UART with `host baud` before issuing a read.
For addresses 248–254, isolate the unit and select `profile dfrobot-isolated`
before `useaddr`. The monitor speed stays at 115200 whatever the sensor rate.

```text
model SEN0591
read processed
read realtime
read temperature
read echo
latest realtime
readregs 0x0100 3
config read address
config read baud
config read polarity
config read threshold
config read angle
config read uart-unit
config read noise
config read range
settings
```

Use `model SEN0592` for the 5 m unit. Wait for each live command's terminal result
before sending the next. `latest` and `settings` read cached observations with zero RS485
traffic. The three-word diagnostic can trigger ranging and reports raw words. On one
SEN0592 it returned processed distance, real-time distance and temperature in order.
On SEN0592 the console refuses multi-word spans that start in `0x0200`–`0x021F`, such
as `readregs 0x0205 2`, with zero transfers. On the bench only the first word of such
a block was the requested register. SEN0591 block responses and the sampling coherence
of measurement blocks on both SKUs still need bench observations.

## Addressed commissioning

Record the original values before changing settings. On an isolated single-sensor
link, preview the desired setting, request a one-write maintenance grant, and confirm.
An addressed operation reports its FC06 acknowledgement and verifies the setting by
a separate same-register FC03 at the intended endpoint. For example:

```text
config read threshold
config set threshold 750
maintenance on isolated
config set threshold 750 confirm
settings
```

These confirmed commands cover all eight settings. For each row, use the same command
without `confirm` to preview it, then request a fresh `maintenance on isolated` grant.
A verified address or baud change moves the console's target to the new endpoint.

| Setting | Confirmed addressed command | Confirmed send-only command in the isolated profile |
| --- | --- | --- |
| Address | `config set address 5 confirm` | `broadcast set address 5 confirm` |
| Baud | `config set baud 9600 confirm` | `broadcast set baud 9600 confirm` |
| Switch polarity | `config set polarity 0 confirm` | `broadcast set polarity 0 confirm` |
| Switch threshold | `config set threshold 750 confirm` | `broadcast set threshold 750 confirm` |
| Beam angle | `config set angle 2 confirm` | `broadcast set angle 2 confirm` |
| UART output units | `config set uart-unit us confirm` | `broadcast set uart-unit us confirm` |
| Noise profile | `config set noise 4 confirm` | `broadcast set noise 4 confirm` |
| Range | `config set range 3 confirm` | `broadcast set range 3 confirm` |

Switch polarity and threshold describe switch mode. `uart-unit` describes automatic or
controlled UART output. Typed RS485 readings keep the units of their measurement
registers. Readback establishes the register value. A baud change waits 100 ms after
the acknowledgement before its readback at the new rate. One SEN0592 acknowledged at
the old rate, ignored the new rate for up to about 30 ms and kept all eight settings
through a power cycle. Physical mode effects need separate observations, and the
SEN0591 acknowledgement rate and persistence are unobserved. Use
`help config set <key>` for SKU-specific limits.
[Configuration observations](../../docs/reference/measurement-and-configuration.md#configuration-on-the-rs485-models)

If a write times out, use `result` and `settings` to inspect the result and previous
value. A complete send with a lost acknowledgement can leave the effect uncertain and
the previous value historical. The owner settles the bus after its late-reply guard
and sends an attribution marker before the next request to that endpoint. `status`
shows both while they are pending. Then use `config read <key>` at the intended
addressed endpoint before deciding whether to reissue the write.
[Uncertain write and recovery](../../docs/operator-cli.md#recover-after-an-uncertain-write)

For an extended address on an isolated device, start at whichever address the unit
currently uses. This sequence moves it to 248 and restores address 1 before returning
to the standard profile.

```text
profile dfrobot-isolated
config read address
config set address 248
maintenance on isolated
config set address 248 confirm
config read address
config set address 1
maintenance on isolated
config set address 1 confirm
profile standard
config read address
```

## Isolated send-only commissioning

Use the vendor send form only on an isolated single-sensor link. The following
sequence previews and sends a threshold change. Record the operation ID reported
by the console, then run the separate addressed read. Use `result <op>` with the
recorded ID to retrieve the original send completion, which keeps `verified=false`.
After the send the owner listens for 50 ms plus one reply time, then waits for one
RTU frame gap of silence. A SEN0592 acknowledged vendor writes about 13 ms after TX
from its unicast address before the change. The result reports a qualified echo as
`Vendor reply: FC06 echo from address <n> (diagnostic only)` and otherwise
`Vendor reply: none qualified`.

```text
profile dfrobot-isolated
config read threshold
broadcast set threshold 800
maintenance on isolated
broadcast set threshold 800 confirm
config read threshold
```

For each send-only command in the table, preview, request a fresh grant, and verify
with `config read <key>`. After a send-only address or baud change, select the intended
endpoint first with `useaddr 5` or `host baud 9600`, respectively. These commands
change the local selection. The subsequent addressed read supplies evidence of
the sensor's setting. [Operator command reference](../../docs/operator-cli.md) ·
[Command and machine protocol contract](../../docs/cli-contract.md)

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

A request that ends without an attributable reply retires the wire. During the
late-reply guard, a retired full request can settle on a separately observed, complete
device reply. Recovery discards that reply. Other bytes are discarded and counted. After
the guard the wire settles on one RTU frame gap of silence with an empty FIFO. Before the
next request to the same address and baud, the owner sends one attribution marker and
discards its words. The quarantine expires 10 s after the last failure at that
endpoint. Before every transmission it also discards unsolicited RX and waits for one
frame gap of silence within that request's deadline. A partial send or lost reply
therefore needs no controller restart. `status` shows the guard end and any pending
marker, and `stats` counts discarded bytes, settlements and markers.

Only a TX drain that never completes, a transmitter fault rather than a silent
timeout, keeps the bus unavailable. In that case stop the controller, isolate and
power-cycle the sensor, then reconnect the settled link and repeat the startup
procedure. The adapter has no independent input to confirm a remote reset, so it
declines the immediate isolated recovery path. Use addressed readback to establish any
setting affected by an interrupted write.
[Late-reply guard and marker](../../docs/reference/protocol/Modbus_RTU_notes.md#receiving-a-reply-on-a-shared-bus) ·
[Recovery commands](../../docs/operator-cli.md#recover-after-an-uncertain-write)
