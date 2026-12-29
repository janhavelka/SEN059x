# Changelog

Release notes follow [Keep a Changelog](https://keepachangelog.com/en/1.1.0/).

## [Unreleased]

### Changed

- Distinguished reusable RTU checks from measurement and probe behavior.

### Fixed

- Both example consoles now skip expired quarantine entries when verifying an addressed write, including after a baud change. Live entries still require an attribution marker.
- An isolated vendor send now times out if the full quiet interval after the listen window and last received byte cannot finish before the deadline. A delayed poll can still confirm an interval that finished in time.
- If the UART still reports a busy receiver after that interval, the vendor listener now schedules a later poll instead of repeatedly requesting immediate service.
- The vendor responder diagnostic no longer joins fragments across a frame boundary observed by foreground polling.

## [1.0.0] - 2026-12-15

First release. SEN0592 support is verified on the bench with up to three units on one bus. SEN0591 support follows the manufacturer documents and has no bench observation yet.

### Added

- A portable C++17 core under `<SEN059x/SEN059x.h>` with explicit model and register selectors, addressed request context, and status and Modbus exception diagnostics. A desktop CTest harness and an ESP-IDF package fixture exercise the linked API.
- An addressed FC03 codec that builds requests and validates complete replies for both models, returning raw register words or the validated exception code. FC06 reply validation checks both echoed words. Internal FC06 encoders cover addressed writes and the fixed DFRobot destination on an isolated link. On SEN0592 the codec refuses multi-word reads that start in `0x0200`–`0x021F`, because the bench unit returned only the first word of such a block as the requested register.
- Typed reads of processed distance, real-time distance, temperature and echo time on both models. Each result carries the raw word, quality, interpreted value when available and the caller's completion time. SEN0592 real-time distance and echo word `0xFFFD`, seen on the bench when no echo arrived, decodes as `MeasurementQuality::NoTarget` with no value. `0xFFFD` and `0xFFFE` on every other model and register are `OutOfProfile` status words. Timing lookups expose the English and Chinese register estimates and the SEN0591 range-level intervals.
- A caller-owned measurement cache that keeps the latest raw and usable observations separately for each register and binding. Passive queries report age and freshness, and rebinding invalidates earlier requests and samples.
- Typed configuration reads and checked writes for all eight settings on both models. Descriptors give units, bounds, factory words and level meanings. The vendor write builder requires the explicit `DFRobotIsolated` policy.
- Commissioning records that keep setting and endpoint history across uncertain writes. Addressed FC03 readback verifies the requested word at the intended endpoint, and isolated vendor sends keep their local transmission result.
- Per-binding communication health with failure streaks and recovery, and owner statistics for completed operations, transmitted retries and attempt errors.
- An example RS485 owner: a step-driven exchange that keeps TX drain, frame closure and reply-source evidence, and a scheduler that queues work for four bindings with one outstanding request on the bus. Before every transmission it discards unsolicited RX and waits for one RTU closure of silence within the request's deadline. It previews all eight settings and admits one confirmed write per isolated maintenance grant. An addressed baud change holds the wire for 100 ms after the acknowledgement and then verifies at the new rate.
- Recovery after a lost reply without a controller restart. The owner reserves the wire until the documented device maximum after the TX drain has passed and at least 20 ms after the request ended, plus the reply time and one RTU closure, and then settles it on a quiet line. A timeout has already waited out the device maximum, so it adds only the 20 ms. The failed address and baud stay quarantined for 1 s after the last failure. Before that endpoint is reused, an attribution marker whose reply length cannot belong to a late reply must answer. Other endpoints proceed. On a three-head SEN0592 bench an unplugged head returned within one polling round of reconnection while its peers answered every request.
- A vendor `broadcast set` that listens for 50 ms plus one 8-byte reply time after drain and reports a qualified FC06 echo as `vendorReply` and `responderAddress`. A send that fails after transmission quarantines the isolated unit's unicast endpoint.
- A shared example console with grouped human commands and a schema-1 machine channel. It reads all twelve documented registers, runs raw block diagnostics and finite, cancellable watches, reports cached measurements, settings, health, statistics, wire recovery (`guardUntilUs`, `quarantined`, `discardedBytes`, `settlements`, `markers`, `markerFailures`) and driver diagnostics, and checks the six published frame vectors offline. Each live result keeps its boot, session, request and operation IDs.
- ESP32-S3 consoles for Arduino (PlatformIO Core 6.2.0 with Arduino 3.3.12, and a FieldCore-compatible Core 6.1.19 profile with Arduino 3.3.11) and native ESP-IDF 5.5.5. The Arduino build also has a HIL bench environment for the maintainer's board (TX16, DE17, RX18, native USB console, 4 MB flash). The consoles report library and firmware Git identities independently.
- A Python client for the board console with offline replay, correlated live commands and passive lookup after a lost terminal reply, a live commissioning runner and a host fault campaign across both SKUs and three host profiles. It opens the console with DTR and RTS low, so attaching does not reset a native USB console.
- A read-only USB–RS485 probe with optional byte tracing and a read-only ESP32-S3 Arduino probe, with a HIL bench environment for the maintainer's board. Both check reply length and trailing bytes, validate Modbus exceptions and include transmission time in their deadlines.
- PlatformIO and ESP-IDF package metadata, a generated version header, a package checker that verifies both archives and prepares isolated desktop and ESP32-S3 consumers, a Doxygen reference and CI.
- Source-pinned fixtures for the FieldCore-node `main` and `rodtester` RS485 owner contracts.
- An engineering reference for both models covering electrical limits, panel cutouts, measurement timing, configuration and RTU framing, a register map for all 12 addresses and the six manufacturer request/reply pairs. Offline tests compare them with the four manufacturer editions.
- A source index with 30 bundled originals, including both DFRobot China specifications and the matching DYP family drawings. The fetcher also retrieves 12 supporting references.
- Bench records for SEN0592: one unit alone (all measurements and settings, persistence, baud-change readiness, status words, power-up bytes) and up to three units on one bus (attribution, supply and data interruptions, one acoustic run). SEN0591 has no bench observation yet.
- Operator guides for a first console read, isolated commissioning and recovery after an uncertain write, a SEN0592 bench setup guide, a comparison with related sensors and a C++17 example that builds from either package archive.
- Contributor, security and agent guidance, and a description of FieldCore-node's RS485 bus ownership.

[Unreleased]: https://github.com/janhavelka/SEN059x/compare/v1.0.0...HEAD
[1.0.0]: https://github.com/janhavelka/SEN059x/releases/tag/v1.0.0
