# Changelog

Release notes follow [Keep a Changelog](https://keepachangelog.com/en/1.1.0/).

## [Unreleased]

### Added

- Add a SEN0592 bench setup guide, a compatibility comparison for related sensors,
  and optional host-side Modbus byte tracing in the direct read probe.

- Operator walkthroughs cover a first console read, isolated commissioning and recovery after an uncertain write. A C++17 example uses caller-owned buffers and a passive measurement cache and builds from either package archive.

- The package checker verifies PlatformIO and ESP-IDF archives and prepares an isolated C++17 desktop and ESP32-S3 consumer from their installed files.

- A Python client for the example board console supports offline dispatcher replay, correlated live commands and passive lookup after a lost terminal reply.
- The ESP32-S3 bring-up firmware runs the human and machine console on Serial and drives an independent RS485 UART on Serial2. It accepts passive queries throughout sensor startup and TX drain. It waits for the UART to observe RTU silence before accepting a reply or completing an isolated send.
- The shared console accepts schema-1 machine requests alongside human commands. Each live result retains its boot, session, request and operation IDs across reattachment and cancellation.
- The human console can grant one isolated maintenance write, report the grant for the selected binding and session, and release it without sensor traffic.
- The human console reads all twelve documented registers on both models, compares the returned slave address, runs raw FC03 block diagnostics and schedules finite, cancellable measurement watches. Each job retains its terminal result.
- The native human console supports local target selection, passive measurement and configuration reports, driver diagnostics and an offline check of all six published frame vectors.
- The example scheduler previews all eight settings on both SKUs and accepts one confirmed write per isolated maintenance grant. Addressed writes verify by FC03 at the intended endpoint. Vendor sends retain local TX and unsolicited bytes for inspection.
- A shared-bus scheduler queues reads across four bindings, retains each ticket's measurement and terminal status, and requires explicit settlement of late replies before bus reuse.
- A step-driven RS485 exchange example retains TX drain, frame closure and reply-source evidence. Native tests drive its measurement reads, diagnostic reads and addressed writes through a scripted UART.
- Per-binding communication health tracks device replies, failure streaks and recovery. Owner statistics count completed operations, transmitted retries and individual attempt errors.
- Commissioning helpers retain setting and endpoint history across uncertain writes on both models. Addressed FC03 readback verifies the requested word at the intended endpoint, and isolated vendor sends retain their local transmission result.
- Typed configuration reads and checked writes for all eight settings on both models. Descriptors expose units, bounds, factory words and level meanings. The separate vendor write builder requires an explicit isolated address policy.

- A caller-owned measurement cache tracks the latest raw and usable observations separately for each register and binding. Passive queries report age and freshness, and rebinding invalidates earlier requests and samples.
- Typed FC03 reads for processed distance, real-time distance, temperature and echo time on both models. Results carry the raw word, interpreted value when available, quality and caller-supplied completion time. Timing lookups expose the English and Chinese register estimates and SEN0591 range-level intervals.
- Addressed FC06 reply validation checks both echoed words and preserves validated exception codes. Internal FC06 encoders support addressed writes and the fixed DFRobot destination on an isolated link.
- The addressed FC03 codec builds requests and validates complete replies for both models, returning raw register words or the validated Modbus exception code.
- The portable C++17 umbrella exposes explicit model and register selectors, addressed request context, and status and Modbus exception diagnostics. A desktop CTest harness and the ESP-IDF package fixture exercise the linked API.
- A 32-stage implementation promptset with source-pinned API, health, ownership and CLI conventions, both FieldCore-node consumer contracts, and independently resumable software, single-device and multidrop acceptance checks. Each stage identifies its entry check, owned work, independent review and evidence handoff.
- Eleven standalone audit checkpoints are interleaved with those stages. Each names the original range, calls for fresh parallel review of the completed code and diff, and records scoped corrections and rerun results.
- Scheduled Codex runs resume the promptset from its evidence ledger and a local handoff. Each prompt receives a fresh review session, and the shared account's usage determines how much work runs each hour.
- Executable prompt checks tie all 20 addressed operations to the public API and both full examples. The stages cover isolated vendor addressing and bounded multi-word diagnostics, specify both peer Arduino toolchains and native ESP-IDF, and require delegation, self-audit and regression evidence.
- An engineering reference for both models covering electrical limits, panel cutouts, measurement timing, configuration and RTU framing. It identifies where the SEN0592 timing, beam and mounting documents still admit more than one interpretation.
- A register map for all 12 documented addresses and six manufacturer request/reply pairs. The Chinese editions supply the complete baud-code table, the SEN0591 switch-threshold limits and the byte missing from the English address-write example.
- A USB–RS485 probe and an ESP32-S3 Arduino example for read-only bench use. Offline tests check the published Modbus frames, CRCs and request addresses.
- A source index with 30 bundled originals, including both DFRobot China specifications and the matching DYP family mechanical drawings. The fetcher also retrieves 12 supporting references.
- Offline comparisons against the four manufacturer editions cover the register inventory, settings, measurement times, all eight baud-rate timing rows and the six published request/reply pairs.
- PlatformIO and ESP-IDF package metadata, a generated version header, and local checks for the development scaffold.
- Contributor, security and agent guidance for this repository and a description of FieldCore-node’s RS485 bus ownership.
- A shared PlatformIO entry point for the ESP32-S3 sketch, a Doxygen code reference and CI checks for the reference data, package and example build.

### Changed

- Measurement decoding follows a status-word evidence matrix. A new `MeasurementQuality::NoTarget` reports SEN0592 real-time distance and echo time word `0xFFFD`, observed on the bench when no echo arrived inside the selected range level, with no engineering value. Echo words `0xFFFD` and `0xFFFE` on every other model and register row are `OutOfProfile` status words instead of 65533 or 65534 µs durations. Other echo words and the distance rating checks are unchanged. Both consoles and the Python probe label the new quality.
- On SEN0592, the FC03 builder and validator refuse multi-word reads that start in `0x0200`–`0x021F`, so `readregs 0x0205 2` sends nothing. On the bench only the first word of such a block was the requested register. Configuration singletons and the `0x0100`–`0x0102` measurement spans remain available, and SEN0591 keeps its documented spans.
- Before every transmission the example bus owner discards unsolicited RX, counts it as `discardedBytes` and waits for one RTU closure of silence. The wait counts as queue time, so a request whose deadline passes first ends as queue expiry with zero TX.
- A vendor `broadcast set` now listens for 50 ms plus one 8-byte reply time after drain, then waits for a quiet line. A qualified FC06 echo is reported through the additive diagnostics `vendorReply` and `responderAddress` and a human `Vendor reply` line. `acknowledged`, `ackOrigin`, `verified=false` and `effectUncertain` are unchanged, and the setting still needs an addressed read. A SEN0592 acknowledged such writes about 13 ms after TX from its pre-change unicast address.
- `status` reports the late-reply guard end as `guardUntilUs` and the endpoints awaiting an attribution marker as `quarantined`. `stats` adds `discardedBytes`, `settlements`, `markers` and `markerFailures`.

### Fixed

- The Python console client and live runner open the board console with DTR and RTS low, so attaching no longer resets an ESP32-S3 native USB console or drops its model selection.
- A request that ends without an attributable reply no longer leaves the example consoles unavailable until a controller restart. The owner keeps the wire reserved for a late-reply guard: the documented device maximum for the retired register, the reply time and one RTU closure. It then settles the wire on a quiet line and quarantines the retired address and baud. Before the next request to that endpoint it sends one attribution marker, FC03 `0x0101` with count 2 or a span with another reply length, and only that exact reply clears the quarantine. A failed marker ends the waiting request with `LINK_LOST` "Endpoint attribution unresolved" and no transfer of its own. Other endpoints proceed after the guard. Settlement never confirms a setting or endpoint, and `recover` reports "Late-reply guard or quiet line pending" while it waits.
- An addressed baud change now verifies at the new rate. After a qualified ACK the owner holds the wire for 100 ms before the readback. A SEN0592 acknowledged at the old rate and then ignored the new rate for up to about 30 ms, so every console baud change had ended `LINK_LOST` "Post-write endpoint unconfirmed".
- A late acknowledgement to a vendor send no longer leaves the next reply's origin unqualified and the bus retired.

- PlatformIO builds no longer recompile the framework after every commit. `generate_version.py` also runs as a `post:` script and adds the Git commit and status to project sources only.

- The live commissioning runner reports `restored=false` when the requested word already matched the original and addressed readback verified it. It reports `restored=true` after a changed word has been written back and verified.

- The example consoles report library and firmware Git identities independently, including when a Git hook starts the build. An installed archive without Git metadata reports an unknown library revision and state.

- A machine cancel reply now reports pending wire settlement only for the targeted operation, including a watch between reads on a shared bus.
- The reference now distinguishes SEN0591 general and per-level response times, calculates serialization times from frame lengths, and identifies the delays added by DFRobot's Arduino sketch.
- The bench probes check reply length and trailing bytes, validate Modbus exceptions and account for transmission time in their deadlines. The Python probe requires the actual model for a live read.

[Unreleased]: https://github.com/janhavelka/SEN059x/commits/main/
