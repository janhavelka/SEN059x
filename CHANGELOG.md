# Changelog

Release notes follow [Keep a Changelog](https://keepachangelog.com/en/1.1.0/).

## [Unreleased]

### Added

- A portable C++17 core under `<SEN059x/SEN059x.h>` with explicit model and register selectors, addressed request context, and status and Modbus exception diagnostics. A desktop CTest harness and an ESP-IDF package fixture exercise the linked API.
- An addressed FC03 codec that builds requests and validates complete replies for both models, returning raw register words or the validated exception code. FC06 reply validation checks both echoed words. Internal FC06 encoders cover addressed writes and the fixed DFRobot destination on an isolated link.
- Typed reads of processed distance, real-time distance, temperature and echo time on both models. Each result carries the raw word, quality, interpreted value when available and the caller's completion time. Timing lookups expose the English and Chinese register estimates and the SEN0591 range-level intervals.
- A caller-owned measurement cache that keeps the latest raw and usable observations separately for each register and binding. Passive queries report age and freshness, and rebinding invalidates earlier requests and samples.
- Typed configuration reads and checked writes for all eight settings on both models. Descriptors give units, bounds, factory words and level meanings. The vendor write builder requires the explicit `DFRobotIsolated` policy.
- Commissioning records that keep setting and endpoint history across uncertain writes. Addressed FC03 readback verifies the requested word at the intended endpoint, and isolated vendor sends keep their local transmission result.
- Per-binding communication health with failure streaks and recovery, and owner statistics for completed operations, transmitted retries and attempt errors.
- An example RS485 owner: a step-driven exchange that keeps TX drain, frame closure and reply-source evidence, and a scheduler that queues work for four bindings with one outstanding request on the bus. It previews all eight settings and admits one confirmed write per isolated maintenance grant.
- A shared example console with grouped human commands and a schema-1 machine channel. It reads all twelve documented registers, runs raw block diagnostics and finite, cancellable watches, reports cached measurements, settings, health, statistics and driver diagnostics, and checks the six published frame vectors offline. Each live result keeps its boot, session, request and operation IDs.
- ESP32-S3 consoles for Arduino (PlatformIO Core 6.2.0 with Arduino 3.3.12, and a FieldCore-compatible Core 6.1.19 profile with Arduino 3.3.11) and native ESP-IDF 5.5.5. The Arduino build also has a HIL bench environment for the maintainer's board (TX16, DE17, RX18, native USB console, 4 MB flash).
- A Python client for the board console with offline replay, correlated live commands and passive lookup after a lost terminal reply, a live commissioning runner and a host fault campaign across both SKUs and three host profiles.
- A read-only USB–RS485 probe with optional byte tracing and a read-only ESP32-S3 Arduino probe, with a HIL bench environment for the maintainer's board.
- PlatformIO and ESP-IDF package metadata, a generated version header, a package checker that verifies both archives and prepares isolated desktop and ESP32-S3 consumers, a Doxygen reference and CI.
- Source-pinned fixtures for the FieldCore-node `main` and `rodtester` RS485 owner contracts.
- An engineering reference for both models covering electrical limits, panel cutouts, measurement timing, configuration and RTU framing, a register map for all 12 addresses and the six manufacturer request/reply pairs. Offline tests compare them with the four manufacturer editions.
- A source index with 30 bundled originals, including both DFRobot China specifications and the matching DYP family drawings. The fetcher also retrieves 12 supporting references.
- Operator guides for a first console read, isolated commissioning and recovery after an uncertain write, a SEN0592 bench setup guide, a comparison with related sensors and a C++17 example that builds from either package archive.
- Contributor, security and agent guidance, and a description of FieldCore-node's RS485 bus ownership.

### Changed

- Measurement decoding follows a status-word evidence matrix. `MeasurementQuality::NoTarget` reports SEN0592 real-time distance and echo time word `0xFFFD`, observed on the bench when no echo arrived inside the selected range level, with no engineering value. Echo words `0xFFFD` and `0xFFFE` on every other model and register are `OutOfProfile` status words instead of durations. Both consoles and the Python probe label the new quality.
- On SEN0592 the FC03 builder and validator refuse multi-word reads that start in `0x0200`–`0x021F`, so `readregs 0x0205 2` sends nothing. On the bench only the first word of such a block was the requested register. SEN0591 keeps its documented spans.
- Every example exchange first discards unsolicited RX and waits for one RTU closure of silence at its own rate. This applies to every transmission, including an attribution marker, the request after a marker and a verification read after an ACK or baud holdoff. The wait uses the request's own deadline. A line that never quiets ends the exchange at that deadline with zero TX. Discarded bytes are added to `discardedBytes` when the exchange ends.
- A vendor `broadcast set` listens for 50 ms plus one 8-byte reply time after drain and then needs one closure of silence, which must fall before the deadline. The console budgets two closures plus 5 ms for it. A qualified FC06 echo is reported as the diagnostic `vendorReply` and `responderAddress` and a human `Vendor reply` line. `verified=false` and the need for an addressed read are unchanged.
- `status` reports the late-reply guard end as `guardUntilUs` and the endpoints awaiting an attribution marker as `quarantined`. `stats` adds `discardedBytes`, `settlements`, `markers` and `markerFailures`.
- The console contract, verification commands, build profiles and operation cases moved to `docs/cli-contract.md`, `docs/verification.md`, `docs/versions.md` and `docs/reference/protocol/operations.csv`. `scripts/check_docs.py` replaces `scripts/check_promptset.py`.

### Fixed

- The example owner's recovery after a lost reply follows Modbus RTU and FieldCore-node timing. On the 15 December bench an unplugged head returned within one polling round of reconnection, where the earlier guard and 10 s horizon had kept it out for about 15 s.
- A request that ends without an attributable reply no longer leaves the example consoles unavailable until a controller restart. The example owner keeps the wire reserved for a late-reply guard of 20 ms (FieldCore-node's inter-request gap), the retired reply's time and one RTU closure. The request's own deadline already covers the documented device maximum, and a Modbus RTU master aborts the transaction when that response time-out expires. `Scheduler::service()` then settles the wire on a quiet line and returns the wake times this needs, so the consoles no longer call `recover()` separately. Until then `recover` reports "Late-reply guard or quiet line pending". Other endpoints proceed once the wire settles. Settlement never confirms a setting or endpoint.
- The retired address and baud stay quarantined until an attribution marker's exact reply arrives, or until 1 s after the last failure at that endpoint. The marker reads `0x0101`×2, else `0x0102`, else `0x0100`×3, the first whose reply length cannot belong to a late reply. It allows one ranging cycle (140 ms, or 750 ms for `0x0100`) within the waiting request's deadline. A late exception never clears a marker's quarantine. A failed marker ends the waiting request with `LINK_LOST` "Endpoint attribution unresolved" and no transfer of its own. When all three marker lengths are at risk, requests to that endpoint end the same way with zero TX until the entry expires. The table holds 16 endpoints and never evicts a live one, so a newly retired wire stays reserved until an entry expires. `recoverIsolated()` also clears a quarantine after the wire has settled.
- An addressed baud change now verifies at the new rate. After a qualified ACK the owner holds the wire for 100 ms before the readback, because a SEN0592 acknowledged at the old rate and then ignored the new rate for up to about 30 ms. A verification read at a quarantined endpoint first sends the marker. If the marker fails, or the deadline ends during the holdoff, the write keeps its FC06 attempt and ACK and ends unverified.
- A late acknowledgement to a vendor send no longer leaves the next reply's origin unqualified and the bus retired. A vendor send that fails after transmission, for example because traffic continues to its deadline, quarantines the isolated unit's unicast endpoint.
- The Python console client and live runner open the board console with DTR and RTS low, so attaching no longer resets an ESP32-S3 native USB console or drops its model selection.
- A machine cancel reply reports pending wire settlement only for the targeted operation, including a watch between reads on a shared bus.
- The live commissioning runner reports `restored=false` when the requested word already matched the original and readback verified it, and `restored=true` after a changed word was written back and verified.
- The example consoles report library and firmware Git identities independently, including when a Git hook starts the build. An installed archive without Git metadata reports an unknown library revision and state.
- PlatformIO builds no longer recompile the framework after every commit. `generate_version.py` also runs as a `post:` script and adds the Git commit and status to project sources only.
- The bench probes check reply length and trailing bytes, validate Modbus exceptions and include transmission time in their deadlines. The Python probe requires the actual model for a live read.
- The reference distinguishes SEN0591 general and per-level response times, calculates serialization times from frame lengths and identifies the delays added by DFRobot's Arduino sketch.

### Removed

- The completed implementation promptset, its sequence and evidence ledger moved to git history (archived at commit 9effb6c); active follow-up prompts remain in docs/prompts.

[Unreleased]: https://github.com/janhavelka/SEN059x/commits/main/
