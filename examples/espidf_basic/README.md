# ESP32-S3 native sensor console

Use the **USB-to-UART bridge** connector on the ESP32-S3-DevKitC-1. It carries
the application monitor on UART0 (TX43/RX44) at **115200 baud, 8N1**. ROM and
bootloader messages can appear during reset. Application input is ready when
the CLI prints its help and `> ` prompt. Press Enter and type `ver` or `help`
if you attached after startup. For a machine session, enter `@1 session bench_A`.
The second UART connects to the sensor and has its own baud setting.

## Wire and build

Identify the SKU from its marking. Power red and black within the selected
rating, **3.3–12 V for SEN0591** or **3.3–24 V for SEN0592**. Connect white
to RS485 A and yellow to B on a 3.3 V logic transceiver. For a non-isolated
link, connect the supply return, transceiver ground and MCU ground. UART2
defaults to RX16 from RO, TX17 to DI and GPIO4 to tied DE and active-low /RE.
Low selects receive. Power the sensor before resetting the ESP32-S3 so its
one-second startup hold covers sensor startup. [Hardware and wiring](../../docs/reference/hardware.md)

From the repository root in an ESP-IDF 5.5.5 shell, replace `<PORT>` with
the bridge port (for example `COM7`). Build, flash the board, then open the monitor.

```sh
idf.py -C examples/espidf_basic -B build-cli set-target esp32s3 build
idf.py -C examples/espidf_basic -B build-cli -p <PORT> flash
idf.py -C examples/espidf_basic -B build-cli -p <PORT> monitor
```

For alternate wiring, select three distinct available GPIOs clear of UART0
and board peripherals. For example, use the following build for RX6/TX7/DE5,
then select `build-cli-alt` when flashing and monitoring.

```sh
idf.py -C examples/espidf_basic -B build-cli-alt -D IDF_TARGET=esp32s3 -D SEN059X_RX_GPIO=6 -D SEN059X_TX_GPIO=7 -D SEN059X_DE_GPIO=5 build
```

The full console uses the checkout's component. The installed-package consumer
has its own project and build directory. [Package consumer instructions](../../docs/IDF_PORT.md#build-the-package-consumers)

## Read a known unit

Enter `model SEN0591` for the 3 m unit or `model SEN0592` for the 5 m unit.
The initial endpoint is address 1 at 115200 baud. For a commissioned sensor,
select the known endpoint with `useaddr <address>` and `host baud <rate>`.
For an existing address from 248 through 254, isolate that single unit and
select `profile dfrobot-isolated` before entering `useaddr`.
Wait for each live command to finish before entering the next.

| Register | Monitor command | Reading |
| --- | --- | --- |
| 0x0100 | `read processed` | Processed distance in mm |
| 0x0101 | `read realtime` | Real-time distance in mm |
| 0x0102 | `read temperature` | Raw word in 0.1 °C units. Subzero encoding is unresolved. |
| 0x010A | `read echo` | Echo time in µs |

Distance and echo reads initiate ranging. `latest` shows cached samples.
`readregs 0x0100 3` requests three ordered raw words in one FC03.
On SEN0591, `readregs 0x0205 2` requests polarity and threshold. On
SEN0592 the console refuses multi-word spans that start in
`0x0200`–`0x021F` with zero transfers, because a bench unit returned the
requested register only in the first word. That unit answered refused
requests with silence rather than a Modbus exception. The console still
checks exception frames. Raw diagnostics leave typed observations intact.
SEN0591 multi-word responses and the sampling coherence of measurement
blocks on both SKUs need bench evidence.

## Read, preview and confirm settings

On an isolated single-sensor link, begin with `config read threshold` to
record the current value. Enter `config set threshold 750` to preview without
transmitting, then `maintenance on isolated` and `config set threshold 750 confirm`.
The addressed write uses FC06 and a separate FC03 at the intended endpoint.
`settings` shows the observed word and its trust state. A lost or invalid
readback can leave an earlier value historical. A valid readback with a
different word reports `CONFIG_MISMATCH` and records the observed word.
After a transmitted request times out, wait for the wire to settle. If
the owner quarantines the address and baud, addressed reuse within 1 s
of settlement requires an attribution marker. Inspect the terminal result
and verify the current setting before attempting another write.
[Uncertain write and recovery](../../docs/operator-cli.md#recover-after-an-uncertain-write)

The same sequence applies to each key below. Read with `config read <key>`,
preview with `config set <key> <value>`, and request a fresh grant for each
confirmation. Use `help config set <key>` for decoded choices.

| Register | Key | Values |
| --- | --- | --- |
| 0x0200 | `address` | 1–247 under `standard`, 1–254 under `dfrobot-isolated` |
| 0x0201 | `baud` | 4800, 9600, 14400, 19200, 38400, 57600, 76800, 115200 (raw codes 2–9) |
| 0x0205 | `polarity` | 0 low or 1 high below the switch threshold |
| 0x0206 | `threshold` | 30–3000 mm on SEN0591, 30–5000 mm on SEN0592 |
| 0x0208 | `angle` | Levels 1–4, decoded for the selected SKU |
| 0x0209 | `uart-unit` | `mm` or `us` for automatic/controlled UART output |
| 0x021A | `noise` | Levels 1–5 |
| 0x021F | `range` | Levels 1–4 on SEN0591, 1–5 on SEN0592 |

Polarity and threshold describe switch mode. RS485 measurement units follow
the measurement register. A baud change waits 100 ms after the
acknowledgement before its readback at the new rate. One SEN0592
acknowledged at the old rate. Two SEN0592 units retained assigned
addresses across power cycles. Evidence for the other settings is limited.
SEN0591 acknowledgement rate and persistence, and physical output-mode
effects on both SKUs, still need observations.
[Register tables and source notes](../../docs/reference/protocol/registers.csv) ·
[Configuration observations](../../docs/reference/measurement-and-configuration.md#configuration-on-the-rs485-models)

To exercise an extended address on one isolated unit starting at address 1,
wait for a verified readback after each confirmation. Restore address 1 before
switching back to the standard profile.

```text
profile dfrobot-isolated
config read address
setaddr 254
maintenance on isolated
setaddr 254 confirm
config read address
setaddr 1
maintenance on isolated
setaddr 1 confirm
profile standard
config read address
```

## Verify an isolated vendor send

With one physically isolated unit at its known endpoint, capture the original
threshold, preview the vendor command and grant one send to destination 255.

```text
profile dfrobot-isolated
config read threshold
broadcast set threshold 750
maintenance on isolated
broadcast set threshold 750 confirm
```

Record the send's operation ID. Its completion reports `verified=false`.
After the send the owner listens for 50 ms plus one reply time, then waits
for one RTU frame gap of silence. A SEN0592 acknowledged vendor writes about
13 ms after TX from its unicast address before the change. A qualified echo
appears as `Vendor reply: FC06 echo from address <n> (diagnostic only)`,
otherwise `Vendor reply: none qualified`. Neither verifies the setting.
Issue `config read threshold` and compare the addressed FC03 observation to
750 mm. `result <op>` still shows the original send-only outcome. All eight
keys support this form. After a vendor address or baud send, use `useaddr` or
`host baud` to select the intended endpoint before reading that key. Restore
the recorded settings as needed and verify each by addressed readback.
[Grouped operator commands](../../docs/operator-cli.md) · [Host runner](../python/README.md)
