# Verification commands and evidence

Run the checks that exercise the changed surfaces in a clean build directory. Record commit, target, tool version and result. Use the [version and framework matrix](versions.md) for all build claims. [Current workflow](../.github/workflows/ci.yml) · [ESP-IDF package fixture](IDF_PORT.md)

## Offline checks

Use a dedicated Python environment. Install [the CI dependencies](../requirements-ci.txt) with `python -m pip install -r requirements-ci.txt`. The package checker uses PyYAML and invokes PlatformIO to create an archive unless you supply `--archive`. On Windows it invokes the [managed wrapper](../scripts/pio.cmd) for packing.

```sh
python scripts/check_docs.py
python scripts/fetch_originals.py --verify
python -m unittest discover -s test -v
python examples/python/sen059x_probe.py --self-test
python scripts/generate_version.py check
python scripts/check_package.py
doxygen Doxyfile
```

`check_docs.py` checks relative Markdown links and heading anchors, the register-command tables in the [CLI contract](cli-contract.md#register-commands) against the [operation cases](reference/protocol/operations.csv), the register inventory and the manufacturer exchanges, and the structure of the active [follow-up prompts](prompts/README.md). The package preparation step below requires a new or empty destination. Reuse a prepared directory for repeat SDK builds and prepare a fresh directory when the package changes. [Tool versions](../requirements-ci.txt) · [Current build instructions](../README.md#build-and-verify)

## Native C++ and consumer fixtures

The desktop harness under `test/native/` registers every native test with CTest. The root CMake file registers the ESP-IDF component. Build the portable core, owner fakes, both FieldCore calling conventions and shared console without Arduino, ESP-IDF or private checkouts.

```sh
cmake -S test/native -B .pio/sen059x-native -G Ninja -DCMAKE_BUILD_TYPE=Release
cmake --build .pio/sen059x-native --config Release
ctest --test-dir .pio/sen059x-native -C Release --no-tests=error --output-on-failure
python test/native/run_fault_campaign.py --build-dir .pio/sen059x-native
```

Use failure-reporting tests that stay active in Release. Cover the six manufacturer exchanges, invalid frames, raw words, every config boundary by SKU, exception/health counters, interleaved devices, late arrivals, wraparound, lost FC06 acknowledgement and console framing. The Python console client tests run under unittest discovery. The fault campaign configures its own Ninja build (default `.pio/runner-host`, or `--build-dir`), replays the addressed, vendor, block and fault suites for both SKUs through both example compositions in the three host profiles, and writes `campaign.jsonl` with its transcripts to that build directory.

## Arduino ESP32-S3

Use a separate shell and Python environment for each Core version. **Before
listing packages or building**, point `PLATFORMIO_CORE_DIR` to a directory
dedicated to that version. Use the project's default build locations or set
a distinct `PLATFORMIO_BUILD_DIR` per project and profile. The root and nested
probes use the same environment name.

On Windows, check `.\scripts\pio.cmd --version`. Use the wrapper when it
matches and a project-local installation for the other version. Keep its
package directory separate from the managed installation. For example, in
the primary shell set `$env:PLATFORMIO_CORE_DIR = 'C:\pio-sen059x\primary'`
and in the compatibility shell use `$env:PLATFORMIO_CORE_DIR = 'C:\pio-sen059x\fieldcore'`.
Use short paths for the ESP32 tools. In the commands below, `pio` stands for
the selected executable.

For the primary profile use Core 6.2.0, official platform 8.0.0 and Arduino 3.3.12.

```sh
pio --version
pio run -e esp32-s3-devkitc-1
pio run --project-dir examples/platformio-esp32 -e esp32-s3-devkitc-1
pio run --project-dir examples/01_basic_bringup_cli -e sen059x-cli-esp32s3
pio pkg list --project-dir examples/01_basic_bringup_cli -e sen059x-cli-esp32s3
```

The first two firmware builds exercise the existing read-only example through its root and nested configurations. The third builds the primary full console against the public library. Build the same console again in an independent FieldCore-compatible environment with Core 6.1.19, platform 55.03.311 and Arduino 3.3.11.

```sh
pio --version
pio run --project-dir examples/01_basic_bringup_cli -e sen059x-cli-fieldcore-esp32s3
pio pkg list --project-dir examples/01_basic_bringup_cli -e sen059x-cli-fieldcore-esp32s3
```

Record target, framework, example and pin overrides.

## Native ESP-IDF ESP32-S3

Use SDK 5.5.5. First prepare an independent project from an actual PlatformIO package, then build it. The second project is the native full console and RS485 application in `examples/espidf_basic`. Run both.

```sh
idf.py --version
python scripts/check_package.py --prepare-idf .pio/idf-consumer
idf.py -C .pio/idf-consumer -B build-package set-target esp32s3 build
idf.py -C examples/espidf_basic -B build-cli set-target esp32s3 build
```

In a shell without an activated IDF on the project Windows machine, run the following SDK builds.

```powershell
C:\esp\idf.cmd 5.5.5 -C .pio/idf-consumer -B C:\esp\build\sen059x-package -D IDF_TARGET=esp32s3 build
C:\esp\idf.cmd 5.5.5 -C examples/espidf_basic -B C:\esp\build\sen059x-cli -D IDF_TARGET=esp32s3 build
```

Check the archive allow-list against every intended public header and source, and match the component's compiled sources to those actually exported. The installed-archive consumer must link the installed codec and health API from an isolated consuming project. Passing the full console's SDK build alone cannot establish that the packaged component exports all necessary files.

`scripts/check_package.py --archive <path>` verifies a supplied archive. Add `--prepare-idf <directory>` to prepare the fixture from those exact bytes. Finish any tests writing to the checkout before packing. In an activated IDF 5.5.5 shell, use a fresh destination for each native pack and fixture.

```sh
compote version
mkdir -p .pio/idf-pack
compote component pack --name sen059x --project-dir . --dest-dir .pio/idf-pack
python scripts/check_package.py --archive <emitted-archive-path> --prepare-idf .pio/idf-native-package
idf.py -C .pio/idf-native-package -B build-native-package set-target esp32s3 build
```

Substitute the archive path printed by the packer. Check any metadata added by the packer explicitly. Compare every shipped source, public header, version and license with the expected bytes before using that installation. [Consumer build instructions](IDF_PORT.md#build-the-package-consumers)

## Recording outcomes

| Check | Evidence it supplies |
| --- | --- |
| Desktop fixture / generated CLI transcript | Repeatable inputs, output bytes, loss or cancellation behavior, ownership and passive observation. Record the fake backend and clock. |
| Archive / firmware build | Package contents and links for the actual installed component, framework, revision and target. Record exact commit and CI jobs. |
| Console handshake on a board | Identifies a running example and its transport context. Record firmware build, board and session. |
| Sensor read or configuration test | Identify SKU, device, serial settings, transceiver/echo, wire evidence, reference target and result. A power-cycle observation is a separate row. |
| Product integration | The [FieldCore fixtures](fieldcore_handoff.md) prove a source-pinned host fixture for each FieldCore revision. A real linked product profile and deployed hardware require distinct evidence. |

When reporting, list each missing physical row by SKU, then the independently completed native, package and SDK checks.
