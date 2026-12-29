# Changelog

Release notes follow [Keep a Changelog](https://keepachangelog.com/en/1.1.0/).

## [Unreleased]

### Changed

- Clarified which RTU checks are reusable, how the example owner recovers from late replies and which findings apply only to the tested SEN0592 units.
- Updated the console replay fixture and documented how to isolate the two PlatformIO toolchains.

### Fixed

- Both example consoles skip expired quarantine entries when verifying an addressed write, including after a baud change. Live entries still require an attribution marker.
- An isolated vendor send now times out if the full quiet interval after both the listen window and the last received byte cannot finish before the deadline. A delayed poll can still confirm an interval that finished in time.
- The vendor listener schedules a later poll when the receiver stays busy, allowing time to advance to the deadline.
- The vendor responder diagnostic no longer joins fragments across a frame boundary observed by foreground polling.

## [1.0.0] - 2026-12-15

First release. Bench sessions used one to three SEN0592 units. SEN0591 support is based on manufacturer data and offline tests.

### Added

- Portable C++17 library with explicit model selection, FC03 and FC06 frame validation, Modbus exception diagnostics and checked builders for addressed writes and isolated vendor sends. The codec rejects SEN0592 configuration blocks after a bench unit returned only the first requested register correctly.
- Typed readings for processed distance, real-time distance, temperature and echo time. Results retain the raw word, quality and completion time. Only SEN0592 real-time distance and echo interpret `0xFFFD` as `NoTarget`. Timing tables preserve differences between the manufacturer editions.
- Per-device measurement history, freshness checks, health and operation statistics. Configuration records cover all eight settings, retain uncertainty after a possible write and support verification by independent addressed readback.
- An example RS485 owner that queues work for four bindings, keeps one request in flight, checks quiet time before TX and handles late replies through a guard and attribution markers. The quarantine horizon is 1 s from settlement.
- Arduino and native ESP-IDF consoles for ESP32-S3 with human commands, schema-1 machine records, finite watches, diagnostics and offline frame checks. Each confirmed write requires an isolated maintenance grant. Addressed baud changes wait 100 ms after acknowledgement before verification. A vendor echo is diagnostic only.
- Read-only Python and ESP32-S3 probes, a Python board-console client, a commissioning runner and offline replay. The client requests low DTR and RTS before opening the console port to reduce unintended resets.
- PlatformIO and ESP-IDF packages, generated version and build identity, archive consumer checks, Doxygen and CI. The console builds cover Arduino-ESP32 3.3.12 and 3.3.11 and native ESP-IDF 5.5.5.
- Native tests, a simulated fault campaign across both models and three host profiles, and source-pinned FieldCore-node consumer fixtures.
- Operator and integration guides, a 12-register map, six manufacturer request/reply pairs, 30 checksum-verified source snapshots and SEN0592 bench records. The shared-bus runs cover power loss and data interruptions. The acoustic trial did not establish a safe spacing interval.

[Unreleased]: https://github.com/janhavelka/SEN059x/compare/v1.0.0...HEAD
[1.0.0]: https://github.com/janhavelka/SEN059x/releases/tag/v1.0.0
