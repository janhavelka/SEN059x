# Native ESP-IDF integration

The root component exports the portable C++17 API under
`<SEN059x/SEN059x.h>` and `SEN059x::VERSION` under `<SEN059x/Version.h>`.
It links the addressed FC03 codec, request context and diagnostics. FieldCore-node owns
UART, GPIO and timing on a shared RS485 bus.
[Component registration](../CMakeLists.txt) · [RS485 architecture](ARCHITECTURE.md)

## Native ESP32-S3 console

Build the [native application](../examples/espidf_basic/) with ESP-IDF 5.5.5.
Its serial monitor uses the DevKitC-1 UART0 bridge (TX43/RX44) at 115200.
The application reserves that UART for the shared human and machine console.
UART2 connects to the sensor through a 3.3 V logic transceiver with DE and
/RE tied together. RX16, TX17 and DE4 are the defaults. Pass
`-D SEN059X_RX_GPIO=<pin>`, `-D SEN059X_TX_GPIO=<pin>` or
`-D SEN059X_DE_GPIO=<pin>` to `idf.py` to override them.

```sh
idf.py -C examples/espidf_basic -B build-cli set-target esp32s3 build
```

Power the selected sensor before starting the application. The scheduler
reserves the first second for sensor startup and requires explicit SKU
selection. The adapter owns the UART2 FIFO and samples its receiver state,
sticky error flags and TX shifter. An ordinary buffered read provides no
per-byte timestamps or proof that a matching FC06 came from the device.
A timed-out transfer can keep the bus busy until a qualified late frame
settles it. Partial TX requires external recovery. [Hardware ratings](reference/hardware.md)

## Build the package consumer

From the repository root, prepare a new or empty directory with
`python scripts/check_package.py --prepare-idf .pio/idf-consumer`.
The script checks the package export lists, creates an actual PlatformIO
archive, verifies its contents, and installs those files under
`components/sen059x/` in the fixture. Its `main` component declares
`REQUIRES sen059x` and includes both public entry headers. It builds the
published real-time distance request, validates its reply and checks the raw
word and status. [Fixture](../scripts/fixtures/idf_package_consumer/)

Build for ESP32-S3 with the side-by-side Windows ESP-IDF 5.5.5 installation.

```powershell
C:\esp\idf.cmd 5.5.5 -C .pio/idf-consumer -B C:\esp\build\sen059x-consumer -D IDF_TARGET=esp32s3 build
```

In an activated ESP-IDF 5.5.5 shell, the equivalent command is
`idf.py -C .pio/idf-consumer set-target esp32s3 build`. For a repeat build,
run the SDK build command against the prepared project. When the package has
changed, prepare a fresh fixture directory and build directory.

This checks component discovery, the installed include path and the firmware
link. The fixture performs no sensor I/O. Use the [standalone read examples](../examples/)
for bench work.
