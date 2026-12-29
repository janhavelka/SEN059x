# Package version and supported build profiles

[CI](../.github/workflows/ci.yml) builds the same ESP32-S3 console with two
Arduino toolchains and a native ESP-IDF project. The read-only probe uses the
[primary Arduino profile](../examples/arduino-primary.ini). The second
[console profile](../examples/01_basic_bringup_cli/platformio.ini) matches
the pinned [FieldCore consumer](fieldcore_handoff.md) toolchain.

| Build or consumer | Required contract | Verification point |
| --- | --- | --- |
| Desktop portable library | Standard C++17 without framework or board dependencies. | Native and installed-archive tests compile each public header on its own and link a consumer. |
| Arduino standalone and read-only probe | PlatformIO Core `6.2.0`, `platformio/espressif32@8.0.0`, board `esp32-s3-devkitc-1`, Arduino-ESP32 `3.3.12` on IDF `5.5.5`. Use the S3 platform packages below. | The primary `sen059x-cli-esp32s3` environment shares its pins with both read-only probe entry points. CI builds all three in the primary environment. |
| Arduino FieldCore compatibility | PlatformIO Core `6.1.19`, pioarduino platform `55.03.311`, Arduino-ESP32 `3.3.11` on IDF `5.5.5`, ESP32-S3, C++17-capable application. | `sen059x-cli-fieldcore-esp32s3` sits alongside the primary environment in `examples/01_basic_bringup_cli/platformio.ini` and builds the same app, shared CLI, owner and public core. CI tests this environment independently. The real product's board configuration remains with the consumer. |
| Pure ESP-IDF | ESP-IDF `v5.5.5` for `esp32s3`. CI image `espressif/idf:v5.5.5@sha256:a9231d0697ab8f7517cc072e93b7c83e04907bfbfba80b6440d7dbbf90665cf2`. | `examples/espidf_basic` builds the native console. The installed-archive consumer proves the exported component. The component metadata declares the tested SDK, and the pinned SDK's component tooling verifies it. Other targets and SDK releases require their own evidence. |

The pioarduino platform locator is `https://github.com/pioarduino/platform-espressif32/releases/download/55.03.311/platform-espressif32.zip`. The release asset has SHA-256 `313625fe62ef4a7a0bfb9fee40cf261254302a24445bad7d6fc34c2012de67a6`. Leave the framework and tools bundled or referenced by that release under its own resolver. Configure the following overrides **only** in the official profile. [pioarduino release](https://github.com/pioarduino/platform-espressif32/releases/tag/55.03.311) · [PlatformIO release](https://github.com/platformio/platform-espressif32/releases/tag/v8.0.0) · [Espressif Arduino release](https://github.com/espressif/arduino-esp32/releases/tag/3.3.12)

```ini
platform_packages =
  platformio/framework-arduinoespressif32@4.30312.261024
  platformio/framework-arduinoespressif32-esp32s3-libs@3.3.12
  platformio/tool-esptool@2.50400.0
```

The framework, platform, registry packages and host Core have separate version numbers.
For native ESP-IDF use the pinned SDK above.

## Public package version and build identity

[Library metadata](../library.json) is the version source. Record the package version and the tested Git revision together. Commits after a release can share its version.

- Keep `<SEN059x/Version.h>` source-compatible. In namespace `SEN059x`, preserve `VERSION_MAJOR`, `VERSION_MINOR`, `VERSION_PATCH`, `VERSION`, `VERSION_CODE`, `VERSION_INT`, `BUILD_DATE`, `BUILD_TIME`, `BUILD_TIMESTAMP`, `GIT_COMMIT`, `GIT_STATUS` and `VERSION_FULL`. Retain the existing `SEN059X_*` build overrides. The numeric formula is `major * 10000 + minor * 100 + patch`. Compare the full SemVer text for prerelease labels.
- Keep `scripts/generate_version.py check` read-only and keep `sync` idempotent. Verify the actual archive's header, `library.json`, native component version and Doxygen project number in the source tree all agree, including the prerelease label. Readiness checks may report a proposed bump. Bumping, tagging and publication occur only for a requested release.
- The Arduino and IDF `version` / `ver` command and machine handshake report library version, application revision/working-tree status, active framework and version, target/board and protocol schema. Capture the actual compiled framework version and compare it with this profile. Source the application identity from its build. Honor `unknown` where an installed archive lacks library Git metadata. Never assign a checkout's parent firmware revision to a separately installed component.
- The version provenance tests cover a source checkout, a tracked local change, a detached archive, an unrelated enclosing Git project and a failed Git status command. If provenance cannot be determined, `GIT_STATUS` is `unknown`. A successful Git status check with no tracked changes yields `clean`. Keep run-specific metadata outside the generated tracked file. [Generated header](../include/SEN059x/Version.h) · [Generator](../scripts/generate_version.py) · [CLI contract](cli-contract.md)

## Recording build evidence

Use a dedicated Python environment, `PLATFORMIO_CORE_DIR` and build directory
for each Core version. Set these **before** running `pio pkg list` or `pio run`.
A virtual environment alone can still share packages and tools with the managed
installation. Follow the [build commands](verification.md#arduino-esp32-s3).

Record `pio --version`, `pio pkg list -e <environment>` from the owning
project, the resolved framework and compiler, and `idf.py --version` for
native builds. Distinguish a scripted host transcript, a linked firmware
image and a handshake captured on a board. Check the reported framework
and capabilities against the intended profile.
