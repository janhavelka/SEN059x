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

## Build the package consumers

From the repository root, prepare a new or empty project directory with
`python scripts/check_package.py --prepare-idf .pio/idf-consumer`. This command
packs with PlatformIO, verifies the archive and installs its files under
`components/sen059x/`. To retain both input archives and install them separately,
run the following commands in an ESP-IDF 5.5.5 shell that also has PlatformIO
and PyYAML available. On Windows use `scripts/pio.cmd` for the managed PlatformIO.

```sh
mkdir -p .pio
pio pkg pack . --output .pio/sen059x-pio.tar.gz
compote component pack --name sen059x --project-dir . --dest-dir .pio/idf-pack
python scripts/check_package.py --archive .pio/sen059x-pio.tar.gz --prepare-idf .pio/pio-consumer
python scripts/check_package.py --archive .pio/idf-pack/sen059x_0.0.0-dev.0.tgz --prepare-idf .pio/native-consumer
```

Use the path printed by Compote if the archive filename differs. The checker
reports each archive's SHA-256. For each installed project, set the shell
variable `consumer` to its path and run the following desktop and ESP32-S3 builds.

```sh
cmake -S "$consumer/desktop" -B "$consumer/host-build" -DCMAKE_BUILD_TYPE=Release
cmake --build "$consumer/host-build" --config Release
ctest --test-dir "$consumer/host-build" -C Release --output-on-failure
idf.py -C "$consumer" -B "$consumer/sdk-build" set-target esp32s3 build
```

On Windows, the side-by-side SDK command for the PlatformIO-installed project is
shown below. Use a separate project and build directory for the Compote archive.

```powershell
C:\esp\idf.cmd 5.5.5 --no-ccache -C .pio/pio-consumer -B C:\esp\build\sen059x-loop\pio-package -D IDF_TARGET=esp32s3 build
```

The desktop build compiles each public header as the first include in its own
C++17 translation unit. CTest runs the shared caller against the installed library.
The SDK fixture declares `REQUIRES sen059x` and links the same caller into the
ESP32-S3 firmware. It builds the published real-time distance request, checks
the reply word and reads passive health. Prepare fresh directories when the
archive changes. The fixture performs no sensor I/O. [Fixture](../scripts/fixtures/idf_package_consumer/)
