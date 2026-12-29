# SEN059x

SEN059x is a portable C++17 library for the DFRobot SEN0591 and SEN0592
RS485 ultrasonic distance sensors. It builds and validates Modbus RTU frames,
decodes four measurements and eight settings, and keeps per-device observations.
The Arduino and native ESP-IDF examples add a bus owner and an interactive
console for bring-up and commissioning. The consoles, read-only probes and
Python tools run from a source checkout. Both package archives contain the
portable library.

[Read a sensor](#first-sensor-read) · [Install the library](#install-the-library) ·
[Integrate with your firmware](#c17-example) · [Build and verify](#build-and-verify) ·
[Changelog](CHANGELOG.md)

## First sensor read

Identify the SKU from its marking or installation record before applying power.
Both models use the same measurement registers and factory serial settings.

| Model | Rated distance | Sensor supply | Factory endpoint |
| --- | --- | --- | --- |
| SEN0591 | 20–3000 mm | 3.3–12 V | Address 1, 115200 baud, 8N1 |
| SEN0592 | 30–5000 mm | 3.3–24 V | Address 1, 115200 baud, 8N1 |

Connect red to sensor VCC, black to GND, white to RS485 A and yellow to B on
the transceiver. Use a 3.3 V logic transceiver with the ESP32-S3. Its UART2
defaults are RX16, TX17 and GPIO4 for tied DE and active-low /RE. The monitor
uses the board's USB-to-UART bridge at 115200 baud. Power the sensor before
resetting the board and allow one second for startup. Both example guides show
wiring, pin overrides, flashing and monitoring from a source checkout.
[Arduino console](https://github.com/janhavelka/SEN059x/tree/main/examples/01_basic_bringup_cli) ·
[Native ESP-IDF console](https://github.com/janhavelka/SEN059x/tree/main/examples/espidf_basic) ·
[SEN0592 bench setup](https://github.com/janhavelka/SEN059x/blob/main/docs/reference/hardware.md#first-sen0592-bench-session) ·
[Related sensor compatibility](https://github.com/janhavelka/SEN059x/blob/main/docs/reference/source_links/ORIGINAL_SOURCES.md#protocol-compatibility)

The root `platformio.ini` and `examples/01_basic_bringup_cli/platformio.ini`
also define the HIL bench environments `sen059x-probe-usb-rs485` and
`sen059x-cli-usb-rs485`. They match the maintainer's bench board: RS485 TX on
GPIO16, DE and /RE on GPIO17, RX on GPIO18, console on the native USB port and
4 MB flash. The default environments keep the DevKitC-1 wiring above
(RX16, TX17, DE4). Give another board its own pins and flash size.

At the board console, select the actual model and wait for the live operation
to finish before querying the cache. Use `model SEN0592` for the 5 m unit.
For a commissioned unit, select its known address with `useaddr` and baud with
`host baud` before reading. For addresses 248–254, isolate the unit and select
`profile dfrobot-isolated` before `useaddr`. The console stays at 115200 baud.

```text
model SEN0592
read realtime
latest realtime
```

`read realtime` sends FC03 to register `0x0101`, starts ranging and reports
millimetres. `latest realtime` reads the cached observation with zero bus
traffic. Use `help` for the grouped command list.
[Operator reference and dispatcher transcript](https://github.com/janhavelka/SEN059x/blob/main/docs/operator-cli.md) ·
[Console and machine protocol contract](https://github.com/janhavelka/SEN059x/blob/main/docs/cli-contract.md)

From the checkout, a host script can run the same read over the **board console
port**. Close the board monitor before starting the live runner and substitute
the board's port for `COM7`. The client sets DTR and RTS low before opening the
port to avoid a reset. Reset behavior depends on the board and USB driver.
The offline replay uses a dispatcher fixture and needs no board or pySerial.

```sh
python examples/python/sen059x_console.py --replay test/fixtures/console-smoke.txt
python -m pip install pyserial
python examples/python/sen059x_console.py --port COM7 --command "model SEN0592" --command "read realtime" --timeout 2 --json
```

For a **direct USB–RS485 adapter**, disconnect the board controller from the
sensor bus. Connect the adapter to the powered sensor and use the read-only
probe on the adapter's port.

```sh
python examples/python/sen059x_probe.py --port COM16 --model SEN0592 --address 1 --baud 115200 --mode realtime --trace
```

[Python tools and recovery lookup](https://github.com/janhavelka/SEN059x/tree/main/examples/python) ·
[Read-only ESP32-S3 probe](https://github.com/janhavelka/SEN059x/tree/main/examples/platformio-esp32)

## Commissioning on an isolated bench

Read and record the original setting. Preview the change and check the SKU,
register, word and endpoint. The preview transfers zero bytes. If the setting
needs to change and exactly one device is physically isolated, grant one
write and confirm. Wait for each live result before continuing.

```text
config read threshold
config set threshold 750
maintenance on isolated
config set threshold 750 confirm
settings
```

The addressed operation uses FC06 and a separate FC03 at the intended
endpoint. A baud change waits 100 ms after the ACK before that read.
If the ACK is lost, inspect `result`, `settings` and `status`.
The previous word may be historical and the setting unconfirmed. An address or
baud change may also leave the endpoint unconfirmed. Follow the recovery and
addressed readback steps before deciding whether another write is needed.
[Uncertain write and recovery](https://github.com/janhavelka/SEN059x/blob/main/docs/operator-cli.md#recover-after-an-uncertain-write)

Both examples expose all four measurements and all eight settings. The
`standard` profile uses unicast addresses 1–247. Use `dfrobot-isolated` with
one dedicated sensor for extended unicast through 254 or an explicit vendor
send to 255. A vendor send completes with `verified=false` and needs a later
addressed read. It reports any qualified FC06 echo as a diagnostic only.
Switch polarity and threshold describe switch mode, and `uart-unit` applies to
automatic or controlled UART output. Modbus measurement units stay fixed.

## Bench evidence

- **SEN0592** — One isolated unit returned all four measurements and all
  eight settings. Each setting was written, read back and restored. It
  acknowledged baud changes at the old rate. At range level 1 it returned
  `0xFFFD` for real-time distance and echo. Only those two SEN0592 readings
  map that word to `NoTarget`. A controlled no-target console run is pending.
- **Shared bus** — Up to three SEN0592 units were tested together. Two
  retained their assigned addresses across power cycles. The earlier report
  of all eight changed settings persisting lacks a complete before-and-after
  capture. No calibrated distance accuracy or acoustic spacing was established.
- **SEN0591** — The implementation follows the published tables and has
  offline tests. All physical observations remain open.

[Register map and source tables](https://github.com/janhavelka/SEN059x/blob/main/docs/reference/measurement-and-configuration.md) ·
[Bench results and status](https://github.com/janhavelka/SEN059x/blob/main/docs/prompts/PROGRESS.md) ·
[SEN0591 bench plan](https://github.com/janhavelka/SEN059x/blob/main/docs/prompts/followup/F2-sen0591-bench-parity.md) ·
[Shared-bus bench record](https://github.com/janhavelka/SEN059x/blob/main/docs/prompts/bench-shared-bus.md)

## Install the library

The current release is `1.0.0`. From a source checkout,
produce the PlatformIO archive with `pio pkg pack . --output sen059x.tar.gz`.
From the root of a PlatformIO consumer project, install it with
`pio pkg install --library /absolute/path/to/sen059x.tar.gz`.

For native ESP-IDF 5.5.5, pack with
`compote component pack --name sen059x --project-dir . --dest-dir .pio/idf-pack`.
Extract the emitted archive into the application's `components/sen059x`
directory and declare `REQUIRES sen059x` on the consuming component.
The package guide shows how to verify both archives, prepare a separate
installation from each and build the desktop and ESP32-S3 consumers.
[Both package checks](https://github.com/janhavelka/SEN059x/blob/main/docs/IDF_PORT.md#build-the-package-consumers)

Include `<SEN059x/SEN059x.h>` for the codec, measurements, settings, cache,
health and diagnostics. Include `<SEN059x/Version.h>` for `SEN059x::VERSION`
and its numeric fields. The console's `ver` reports library and firmware
identity separately, along with framework, board, target and schema. An archive
without Git metadata can report an unknown library revision.

The tested console profiles are PlatformIO Core 6.2.0 with official espressif32
8.0.0 and Arduino 3.3.12, Core 6.1.19 with pioarduino 55.03.311 and Arduino
3.3.11, and native ESP-IDF 5.5.5. The two Arduino profiles also use ESP-IDF
5.5.5. The portable API needs only a C++17 compiler and standard library.
[Build profiles and pins](https://github.com/janhavelka/SEN059x/blob/main/docs/versions.md)

## C++17 example

This desktop program uses the published real-time reply for a SEN0591 binding
at address 1. In firmware, the line owner sends the generated bytes and
supplies the qualified reply, actual received length and completion time for
that same exchange. On timeout, cancellation or transport failure, retire the
token with `cache.discard(request)` and settle the bus before sending again.

```cpp
#include <SEN059x/SEN059x.h>

#include <cstdint>
#include <iostream>

int main() {
  using namespace SEN059x;
  constexpr auto kind = MeasurementKind::RealTimeDistance;

  MeasurementCache cache;
  const auto binding = cache.bind(DeviceModel::SEN0591, 1, AddressPolicy::StandardUnicast);
  if (!binding) {
    std::cerr << errToString(binding.code) << " detail " << binding.detail << '\n';
    return 1;
  }

  std::uint8_t tx[8]{};
  SampleRequest request;
  const auto txLength = cache.buildRead(kind, tx, sizeof tx, request);
  if (txLength == 0) {
    std::cerr << "Could not build the read\n";
    return 1;
  }

  // This fixture stands in for the owner's TX/RX exchange.
  const std::uint8_t rx[]{0x01, 0x03, 0x02, 0x02, 0xEF, 0xF8, 0xA8};
  ReadResponseError error{};
  const auto status = cache.complete(request, rx, sizeof rx, 100, true, error);
  if (!status) {
    std::cerr << errToString(status.code) << " detail " << status.detail
              << " read error " << static_cast<int>(error) << '\n';
    return 1;
  }

  const auto sample = cache.snapshot(kind, 125, 25);
  if (sample.usable.freshness != Freshness::Fresh || !sample.usable.ageMs ||
      !sample.usable.measurement.value) {
    return 1;
  }
  std::cout << *sample.usable.measurement.value << " mm, raw "
            << sample.usable.measurement.rawWord << ", age " << *sample.usable.ageMs << " ms\n";
}
```

Verify either archive and run the [package checker's `--prepare-idf` step](https://github.com/janhavelka/SEN059x/blob/main/docs/IDF_PORT.md#build-the-package-consumers).
Save the snippet as `readme.cpp` in the project root you passed to
`--prepare-idf`. Run these commands from that root, which contains the
installed library under `components/sen059x`.

```sh
c++ -std=c++17 -I components/sen059x/include readme.cpp components/sen059x/src/*.cpp -o readme
./readme
```

The fixture prints `751 mm, raw 751, age 25 ms`. A successful frame decode
can carry a raw word without a usable engineering value. A passive snapshot
keeps the most recent raw and most recent usable observations separately.
The example prints the word and age that belong to the usable value, even if
a later reply contains an out-of-range word. A failed exchange preserves both
histories. Query age on the owner's monotonic millisecond clock before a full
32-bit cycle has elapsed since completion. When completion time is unknown,
the usable observation has no age. At 25 ms with a 25 ms limit the sample is
fresh. It becomes stale after that limit.
Inspect `Status::detail` for the full exception byte on a validated exception
and `ReadResponseError` for the specific FC03 diagnostic.
[Measurement cache declarations](include/SEN059x/MeasurementCache.h) ·
[Published reply](https://github.com/janhavelka/SEN059x/blob/main/docs/reference/protocol/modbus_vectors.csv)

## Shared RS485 bus

Use a distinct unicast address per sensor and one outstanding request per
bus. A one-word FC03 response carries the address, function and data, but
omits the register number. The bus owner associates each reply with its
request and handles late replies after a timeout. Allow for the selected
measurement’s response time as well as transmission. [RTU timing](https://github.com/janhavelka/SEN059x/blob/main/docs/reference/protocol/Modbus_RTU_notes.md#wire-time-and-measurement-time)

If a transmitted request ends without a qualified reply, the example owner
reserves the wire for late traffic. A matching, independently framed late
reply can settle a fully sent request without updating the cache. Otherwise
the owner waits for TX drain, the guard and a quiet line. Other endpoints
can then proceed.

For 1 s after guard settlement the affected address and baud are quarantined.
An addressed request during that interval first needs a marker read with a
distinct reply length. Its words are discarded. If no distinct length remains,
the request fails without TX. Expiry removes the marker requirement. Recovery
assumes ordered replies and a bounded delay. Before each transmission the
owner discards unsolicited bytes and requires an RTU frame gap of silence.
[Late-reply guard and marker](https://github.com/janhavelka/SEN059x/blob/main/docs/reference/protocol/Modbus_RTU_notes.md#receiving-a-reply-on-a-shared-bus)

### State to keep per device

- [MeasurementCache](include/SEN059x/MeasurementCache.h) retains the latest
  raw and usable observations separately. Keep the token until completion or
  discard. Rebinding clears the histories.
- [DeviceHealth](include/SEN059x/DeviceHealth.h) counts each transmitted
  addressed attempt. A validated exception or an out-of-range word still
  demonstrates communication. By default five consecutive failures set
  `OFFLINE` and one validated reply restores `READY`.
- [Configuration](include/SEN059x/Configuration.h) records settings and
  endpoint trust. Call `recordTx` when a write may have gone out. The previous
  word becomes historical and an address or baud write clears endpoint trust.
  Local echo can look like an FC06 acknowledgement. Qualify its origin and
  use a separate addressed FC03 to verify the value at the intended endpoint.
  Call `interrupt` on a known power interruption and read the settings again.

Rebind these records together. Keep [Stats](include/SEN059x/Stats.h) for the
endpoint or bus and reporting interval you choose. Count each attempt error
and transmitted retry, then record the logical operation once.

The application owns the UART, DE/RE timing, frame boundaries, deadlines,
scheduling and retries. The FieldCore-node fixtures exercise two pinned owner
contracts with scripted inputs. Product linkage and physical timing remain open.
[FieldCore integration example and fixture limits](https://github.com/janhavelka/SEN059x/blob/main/docs/fieldcore_handoff.md) ·
[RS485 ownership](https://github.com/janhavelka/SEN059x/blob/main/docs/ARCHITECTURE.md)

## Build and verify

From the checkout, use a dedicated Python environment, CMake, Ninja, a
C++17 compiler and Doxygen. These checks do not access a board.

```sh
python -m pip install -r requirements-ci.txt
python scripts/check_docs.py
python -m unittest discover -s test -v
python examples/python/sen059x_probe.py --self-test
python scripts/fetch_originals.py --verify
python scripts/generate_version.py check
cmake -S test/native -B .pio/sen059x-native -G Ninja -DCMAKE_BUILD_TYPE=Release
cmake --build .pio/sen059x-native --config Release
ctest --test-dir .pio/sen059x-native -C Release --no-tests=error --output-on-failure
python test/native/run_fault_campaign.py --build-dir .pio/sen059x-native
doxygen Doxyfile
```

Open `docs/doxygen/html/index.html`. Use the pinned test dependencies and
the isolated build commands for desktop, Arduino and native ESP-IDF.
The C++ reference comes from the same public declarations shipped in
the two archives.
[Tool dependencies](https://github.com/janhavelka/SEN059x/blob/main/requirements-ci.txt) ·
[Verification commands](https://github.com/janhavelka/SEN059x/blob/main/docs/verification.md) ·
[Build profiles](https://github.com/janhavelka/SEN059x/blob/main/docs/versions.md)

## References and contributing

The reference guide indexes the original DFRobot pages, mounting drawings,
Modbus specifications and unresolved hardware questions. Each bundled original
has a SHA-256 checksum. The source survey also covers
distributor listings and community code. [Engineering reference](https://github.com/janhavelka/SEN059x/blob/main/docs/reference/README.md) · [Český průvodce](https://github.com/janhavelka/SEN059x/blob/main/docs/reference/SEN059x_reference.md) · [Source inventory](https://github.com/janhavelka/SEN059x/blob/main/docs/reference/source_links/ORIGINAL_SOURCES.md) · [Registry survey](https://github.com/janhavelka/SEN059x/blob/main/docs/reference/source_links/registry-survey.md)

See [Open questions](https://github.com/janhavelka/SEN059x/blob/main/docs/open-questions.md) for bench scope, commissioning,
measurement scheduling and device behavior still waiting for evidence.

Copyright © 2026 THYMOS Solution s.r.o., Jan Havelka. Repository-authored
material uses the MIT license. Vendor documents and
third-party libraries retain their respective copyrights and terms.
Jan Havelka maintains the package. [License](LICENSE) · [Contributing](https://github.com/janhavelka/SEN059x/blob/main/CONTRIBUTING.md) · [Agent instructions](https://github.com/janhavelka/SEN059x/blob/main/AGENTS.md) · [Security reports](https://github.com/janhavelka/SEN059x/blob/main/SECURITY.md)
