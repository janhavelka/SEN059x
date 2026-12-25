# SEN059x functional bug audit

2026-12-25 · [`main` at `5d00dc1cd005`](https://github.com/janhavelka/SEN059x/commit/5d00dc1cd0051985329190a768d3215224299e48)

**3 confirmed functional bugs.**

## Scope and evidence

Portable FC03/FC06 codecs, typed measurement decoding and cache, configuration tokens, health and statistics, shared exchange and scheduler state transitions, UART adapter evidence, and related native fixtures and machine console contracts.

Read-only source and contract review plus two focused C++17 probes compiled with local g++ against the unchanged source and the repository's native fake-port fixture. At 115200 baud the vendor probe reported done=1, ok=1, completed=61250 for a 60000 us deadline after one byte delivered at 59500 us. A separate exact FC06 echo without wire closure yielded ok=1, wireClosed=0, responder=5. The scheduler probe established an expired quarantine, confirmed quarantined=false and attributionBudgetUs=0, then captured one unnecessary marker with bytes 01 03 01 01 00 02 94 37 after a successful addressed FC06. Full suite and hardware not run.

A separate Debug build with CMake, Ninja and MinGW GCC 15.1 on Windows passed all 31 selected native CTest cases that directly launch built executables.

[`src/ReadCodec.cpp:69-151`](https://github.com/janhavelka/SEN059x/blob/5d00dc1cd0051985329190a768d3215224299e48/src/ReadCodec.cpp#L69-L151) · [`src/WriteCodec.cpp:97-167`](https://github.com/janhavelka/SEN059x/blob/5d00dc1cd0051985329190a768d3215224299e48/src/WriteCodec.cpp#L97-L167) · [`src/Measurements.cpp:36-95`](https://github.com/janhavelka/SEN059x/blob/5d00dc1cd0051985329190a768d3215224299e48/src/Measurements.cpp#L36-L95) · [`src/MeasurementCache.cpp:24-121`](https://github.com/janhavelka/SEN059x/blob/5d00dc1cd0051985329190a768d3215224299e48/src/MeasurementCache.cpp#L24-L121) · [`src/Configuration.cpp:64-307`](https://github.com/janhavelka/SEN059x/blob/5d00dc1cd0051985329190a768d3215224299e48/src/Configuration.cpp#L64-L307) · [`src/DeviceHealth.cpp:31-113`](https://github.com/janhavelka/SEN059x/blob/5d00dc1cd0051985329190a768d3215224299e48/src/DeviceHealth.cpp#L31-L113) · [`examples/common/Exchange.cpp:41-366`](https://github.com/janhavelka/SEN059x/blob/5d00dc1cd0051985329190a768d3215224299e48/examples/common/Exchange.cpp#L41-L366) · [`examples/common/Scheduler.cpp:514-833`](https://github.com/janhavelka/SEN059x/blob/5d00dc1cd0051985329190a768d3215224299e48/examples/common/Scheduler.cpp#L514-L833) · [`examples/common/Scheduler.cpp:916-1137`](https://github.com/janhavelka/SEN059x/blob/5d00dc1cd0051985329190a768d3215224299e48/examples/common/Scheduler.cpp#L916-L1137) · [`examples/common/Scheduler.cpp:1144-1214`](https://github.com/janhavelka/SEN059x/blob/5d00dc1cd0051985329190a768d3215224299e48/examples/common/Scheduler.cpp#L1144-L1214) · [`examples/espidf_basic/main/IdfBus.cpp:47-148`](https://github.com/janhavelka/SEN059x/blob/5d00dc1cd0051985329190a768d3215224299e48/examples/espidf_basic/main/IdfBus.cpp#L47-L148) · [`examples/01_basic_bringup_cli/src/ArduinoBus.cpp:118-215`](https://github.com/janhavelka/SEN059x/blob/5d00dc1cd0051985329190a768d3215224299e48/examples/01_basic_bringup_cli/src/ArduinoBus.cpp#L118-L215) · [`docs/cli-contract.md:73`](https://github.com/janhavelka/SEN059x/blob/5d00dc1cd0051985329190a768d3215224299e48/docs/cli-contract.md#L73)

## 1. Vendor settlement can succeed after its deadline despite late receive activity

[`examples/common/Exchange.h:59-63`](https://github.com/janhavelka/SEN059x/blob/5d00dc1cd0051985329190a768d3215224299e48/examples/common/Exchange.h#L59-L63) · [`examples/common/Exchange.cpp:155-213`](https://github.com/janhavelka/SEN059x/blob/5d00dc1cd0051985329190a768d3215224299e48/examples/common/Exchange.cpp#L155-L213) · [`examples/common/Scheduler.h:141-143`](https://github.com/janhavelka/SEN059x/blob/5d00dc1cd0051985329190a768d3215224299e48/examples/common/Scheduler.h#L141-L143) · [`docs/cli-contract.md:73`](https://github.com/janhavelka/SEN059x/blob/5d00dc1cd0051985329190a768d3215224299e48/docs/cli-contract.md#L73)

**Reproduction** At 115200 baud drain a vendor FC06 at 695 us with an exclusive deadline of 60000 us. Deliver an incidental byte at 59500 us, then next service the empty UART at 61250 us.

**Observed behavior** The required 1750 us quiet interval after the byte cannot finish by the deadline. The exchange nevertheless returns OK because its successful settlement branch checks only listenUntilUs plus closure against the deadline and runs before the timeout branch. The scheduler treats the bus as settled without reporting the missed cleanup deadline.

**Recommended fix** Include the latest observed RX delivery and required post-window silence in the deadline check using overflow-safe arithmetic. Keep timeout and physical settlement evidence distinct.

**Regression test** Replay the late-byte timeline above and expect a TIMEOUT cleanup, successful local TX evidence, and retained recovery ownership. Also test a late service poll where the full quiet interval did fit before the deadline.

## 2. Unqualified frame closure can identify a vendor responder

[`examples/common/Exchange.h:24-35`](https://github.com/janhavelka/SEN059x/blob/5d00dc1cd0051985329190a768d3215224299e48/examples/common/Exchange.h#L24-L35) · [`examples/common/Exchange.h:82-93`](https://github.com/janhavelka/SEN059x/blob/5d00dc1cd0051985329190a768d3215224299e48/examples/common/Exchange.h#L82-L93) · [`examples/common/Exchange.cpp:190-210`](https://github.com/janhavelka/SEN059x/blob/5d00dc1cd0051985329190a768d3215224299e48/examples/common/Exchange.cpp#L190-L210) · [`examples/common/Exchange.cpp:264-277`](https://github.com/janhavelka/SEN059x/blob/5d00dc1cd0051985329190a768d3215224299e48/examples/common/Exchange.cpp#L264-L277) · [`examples/common/Exchange.cpp:134-138`](https://github.com/janhavelka/SEN059x/blob/5d00dc1cd0051985329190a768d3215224299e48/examples/common/Exchange.cpp#L134-L138) · [`docs/cli-contract.md:73`](https://github.com/janhavelka/SEN059x/blob/5d00dc1cd0051985329190a768d3215224299e48/docs/cli-contract.md#L73)

**Reproduction** Deliver the CRC-valid device-origin vendor FC06 echo 05 06 02 06 03 20 68 DF without qualified wire closure, using a port that permits foreground silence detection. After the listen window and foreground quiet interval, poll the port.

**Observed behavior** The result names responder address 5 even while wireFrameClosed is false. The qualifier checks origin, lengths, CRC and observed gap errors but omits the required qualified wire closure. A foreground-only observation is enough to settle local TX but cannot establish one closed echo frame.

**Recommended fix** Require qualified wire closure when setting vendorResponder, consistent with addressed FC06. Continue retaining incidental bytes and local settlement independently.

**Regression test** Extend checkVendorResponder in test/native/test_exchange.cpp with a CRC-valid unframed device-origin echo, then check successful local settlement and an empty vendorResponder. Preserve the existing framed-echo success case.

## 3. Expired quarantine still triggers an attribution marker during write verification

[`examples/common/Scheduler.h:37-43`](https://github.com/janhavelka/SEN059x/blob/5d00dc1cd0051985329190a768d3215224299e48/examples/common/Scheduler.h#L37-L43) · [`examples/common/Scheduler.h:197-208`](https://github.com/janhavelka/SEN059x/blob/5d00dc1cd0051985329190a768d3215224299e48/examples/common/Scheduler.h#L197-L208) · [`examples/common/Scheduler.cpp:717-730`](https://github.com/janhavelka/SEN059x/blob/5d00dc1cd0051985329190a768d3215224299e48/examples/common/Scheduler.cpp#L717-L730) · [`examples/common/Scheduler.cpp:857-859`](https://github.com/janhavelka/SEN059x/blob/5d00dc1cd0051985329190a768d3215224299e48/examples/common/Scheduler.cpp#L857-L859) · [`examples/common/Scheduler.cpp:916-937`](https://github.com/janhavelka/SEN059x/blob/5d00dc1cd0051985329190a768d3215224299e48/examples/common/Scheduler.cpp#L916-L937) · [`examples/common/Scheduler.cpp:1060-1070`](https://github.com/janhavelka/SEN059x/blob/5d00dc1cd0051985329190a768d3215224299e48/examples/common/Scheduler.cpp#L1060-L1070)

**Reproduction** Timeout an addressed read, settle the wire and advance the clock beyond LATE_REPLY_HORIZON_US. Confirm the endpoint using a successful addressed FC03, then perform an addressed FC06 to that endpoint. The scheduler reports no quarantine and zero marker budget before the write.

**Observed behavior** After the FC06 echo, startVerification still sees the expired entry in its backing array and dispatches a measurement marker instead of the verification FC03. This adds an unexpected ranging transaction and can consume the deadline budget reserved for readback, leaving the actual write unverified.

**Recommended fix** Apply the same live(entry) predicate in startVerification as normal dispatch and attributionBudgetUs.

**Regression test** Adapt the expired-quarantine timeline to test_scheduler_commissioning.cpp. Verify the immediate next frame after the FC06 echo is the matching-register FC03 with no extra marker, and the write succeeds within its ordinary verification budget.
