# Status ledger

The SEN059x software delivery is complete. This ledger records the delivered areas, the physical evidence, the active follow-ups and the open items that no follow-up owns. Status words are **Planned**, **In progress**, **Partial**, **Blocked** and **Complete**. The complete per-stage evidence of the 32-stage promptset and its 11 audit checkpoints is archived with the prompts. [Archived full ledger](https://github.com/janhavelka/SEN059x/blob/9effb6c4315634e3c8ba804d8c26888727befb9a/docs/prompts/PROGRESS.md) · [Active follow-ups](README.md) · [Execution contract](COMMON.md) · [Self-audit](AUDIT.md)

## Delivered areas

| Area | Archived stages | Status |
| --- | --- | --- |
| Portable RTU codec and public values | 01–04A | Complete |
| Measurements, settings and device health | 05–09A | Complete |
| Shared-bus owner and commissioning | 10–12A | Complete |
| FieldCore consumer fixtures | 13–14A | Complete |
| Human console and machine protocol | 15–18A | Complete |
| Arduino ESP32-S3 example | 19–20A | Complete |
| Native ESP-IDF example | 21–22A | Complete |
| Host runner and fault campaign | 23–24A | Complete |
| Package exports, version provenance and CI | 25–27A | Complete |
| Operator documentation and delivery review | 31–32A | Complete |

Final software acceptance was checkpoint 32A at `6fede2b`, where all 11 CI jobs passed. [CI run](https://github.com/janhavelka/SEN059x/actions/runs/47082314411) The bench stages 28–30A closed with their physical rows Partial or Blocked. The evidence gathered since then is below, and F2 and F3 carry the remaining rows.

## Physical evidence

### 28 and 29 — SEN0592 bench session, 11 December 2026

**Partial.** One marked SEN0592 on the owner's bench: ESP32-S3 board with a tied DE and /RE transceiver (TX16, DE17, RX18), native USB console on COM18, factory endpoint address 1, 115200 baud 8N1, a person at about 0.4–0.7 m. Builds were the console at `fd46201` plus local edits (`sen059x-cli-usb-rs485`), the read-only probe and a scratch raw-frame tool. Raw logs, campaign scripts and the raw-frame tool are kept outside the library in `C:/esp/build/sen059x-loop/hil-20261211/` (`hil.jsonl`, `raw.log`, `hil2.jsonl`, `rawfw/`). SEN0591 rows stay open. [F1 observations](https://github.com/janhavelka/SEN059x/blob/9effb6c4315634e3c8ba804d8c26888727befb9a/docs/prompts/followup/F1-sen0592-bench-remediation.md#inputs) · [F2 SEN0591 run](followup/F2-sen0591-bench-parity.md)

| Stage | SEN0592 result | Still open |
| --- | --- | --- |
| 28 | 4/4 measurement reads on 60/15/25/40 repeats with no failure. Real-time 109–122 ms, processed 612–659 ms, temperature 26.0 °C, echo/real-time ratio 5.749 µs/mm. 8/8 configuration reads. Measurement blocks `0x0100`×3 and ×11 coherent. Configuration blocks return only their first word. Range level 1 returned `0xFFFD` from real-time distance and echo with no target in range. | Measured reference distance and uncertainty, subzero temperature, wire-level DE timing, the 41 mm reading seen once after a power cycle. |
| 29 | Across the original session and F1 rerun, all eight addressed settings were verified by readback and restored. Threshold at 30 and 5000 mm. Address 1→5→248→1. All eight baud changes received an ACK at the old rate. Immediate verification timed out. The F1 rerun verified each rate after the holdoff. Vendor `0xFF` threshold and address sends took effect and the unit replied from its pre-change unicast address. The session reported that all eight non-default words survived a power cycle. Factory words were address 1, baud 9, polarity 1, threshold 2050 mm, angle 4, uart-unit 0, noise 1, range 5. | [Archive limits on baud timing and pre/post-cycle comparison](bench-sen0591.md#commissioning-and-previous-bench-evidence), physical switch and UART outputs (no such pins on this cable), mode effects, multidrop. |

### F1 — SEN0592 bench remediation

**Complete, output `bench-remediation`.** Base `fd46201`, corrective commit `9effb6c`. All 11 CI jobs passed on that exact commit, including the FieldCore-compatible Arduino 3.3.11 console. [CI run 48819425999](https://github.com/janhavelka/SEN059x/actions/runs/48819425999) [Archived F1 prompt](https://github.com/janhavelka/SEN059x/blob/9effb6c4315634e3c8ba804d8c26888727befb9a/docs/prompts/followup/F1-sen0592-bench-remediation.md)

Changed entry points: `Scheduler::service()`, `recover()` and `recoverIsolated()`, `Scheduler::attributionBudgetUs()`, `guardUntilUs()`, `quarantine()` and `counters()`, the `Exchange` pre-send phase and vendor listener, `MeasurementQuality::NoTarget`, the SKU-aware read spans, `open_console_port()`, and the console `status`, `stats`, vendor and `recover` output.

Independent reviews: the design audit `aud-20261211-135228-32a0aa` (blocking) replaced a timer-only release with a guard plus attribution marker. The implementation audit `aud-20261211-144801-f29647` (blocking) produced 14 findings. Fixed: marker-shape exhaustion, quarantine eviction, exception after a failed marker, pre-send quiet at every transmission, retirement wakes, marker and holdoff deadlines, failed vendor sends, the vendor closure, deadline and overflow, joined vendor frames, isolation after settlement, vendor attribution budgets, guard epoch and the one-cycle marker allowance. Not changed, with reasons in archived F1 item 9: abandoning candidates by selecting a third endpoint, a separate adapter idle query and a separate pre-send budget. Five mutations (marker fallback, eviction, exception attribution, marker deadline, retirement wake) each failed the new recovery tests.

Superseded behaviour: the stage 11 rule that only an attributable late reply or confirmed isolation settles a retired wire (now also the late-reply guard plus quiet line, with an attribution marker before the same endpoint is reused); stage 12 vendor sends (now a reply window and responder diagnostics); and immediate baud verification (now a 100 ms holdoff). Handoffs 11, 12 and 12A, 16–18A, 19–20A, 21–22A and 23–24A described the earlier behaviour. Their recorded revisions stay as history, and the F1 tests below cover the changed rules.

| Check | Result |
| --- | --- |
| Native CTest, Release Ninja, GCC 15.1.0 | 35/35. New: guard settlement and markers, wake-driven settlement, exhausted shapes, table capacity, marker and holdoff deadlines, isolation after settlement, holdoff cancellation, quarantined verification, vendor responder and split frames, pre-send discard, status-word matrix, SKU spans. |
| Python discovery, probe self-test, promptset, 30 snapshots, version | All pass (87 tests) at `9effb6c`. |
| Host fault campaign, three profiles × two SKUs | Addressed 78, vendor 177/181, blocks 27, faults 9 per profile and SKU. |
| Firmware builds | Arduino 3.3.12 primary and bench consoles, both read-only probes and ESP-IDF 5.5.5 console. The FieldCore 3.3.11 console was built in CI only. |
| SEN0592 bench rerun (`hil2.jsonl`) | Absent address and host-baud mismatch recover with no reset. All eight baud changes verify through the console. The 9600 change passes through a real marker. Vendor sends report responder 1 and leave the line clean. Reattach keeps the boot ID and model. Factory words intact. |
| Bench-found regression | On the post-review build the vendor send ended at its 56 ms deadline: the added closure after the listen window and polling latency used up the margin, so no responder was reported. The console now budgets both closures and 5 ms for a vendor send. The rerun reported responder 1 for both sends (15/15 checks). |

Open: SEN0591 for every row (F2); a no-target capture through the new console (F3 row S2), because this run saw a steady target at about 615 mm even at range level 1.

### F2 — SEN0591 bench parity

**Blocked, output [`bench-sen0591`](bench-sen0591.md).** On 12 December 2026 the offline preflight started on clean, synchronized main at `bfa9c3bee579de59d1b7416ba83a9fa21c203d82`. F1's `9effb6c` and passing run 48819425999 are recorded above. Since F1, the native test changes move the operation table references and update comments. The owner, codec and host client are unchanged.

No marked SEN0591 on an isolated single-master bus was verified. The supply at the sensor, wiring, board, endpoint and target geometry remain unknown. No live session began. There was no upload, bus traffic, as-found snapshot or verified final state. Neither restoration nor a safe stop was attempted. The three ESP32-S3 bench builds passed. No software or device-reference changes were made.

All [O1–O10 observations](bench-sen0591.md#sen0591-observations) remain untested, including host reattachment. Without ordering captures, marker recovery remains unqualified on SEN0591. No written operator record covered any of the [16 commissioning rows](bench-sen0591.md#commissioning-and-previous-bench-evidence), eight baud rates, extended addresses 248–254, restoration or power cycling. Resume with the [fixture checks and read-only smoke test](bench-sen0591.md#fixture-gate). Obtain per-change authorization before writes and separate permission for vendor sends and power cycles.

The source review checked the smoke frames and automatic probe startup. Parallel evidence and ordering reviews identified two gaps in the report. It now separates all 16 key/path rows, includes stage 28 in the same table and flags the raw tools' failure to stop after timeout or missing ACK. Both reviewers rechecked the fixes. The offline frame check, bad-CRC control, matrix inventory and `python scripts/check_docs.py` passed. All 11 jobs passed on the [starting revision](https://github.com/janhavelka/SEN059x/actions/runs/48945430612).

**Phase c review, `bfa9c3b` through `d7e5ae8`.** The wrapper confirmed synchronized main at `d7e5ae8`. All 11 [checkpoint CI jobs](https://github.com/janhavelka/SEN059x/actions/runs/48946839231) passed, including 35 native tests, 86 Python tests and 1,758 simulated cases in 534 transcripts.

Fresh parallel reviews checked observations against captures and reconstructed ordering, write authorization and readbacks. The report now flags continued writes after failure, unchecked TX counts and the raw tool's short measurement timeout. The stage 29 summary and report separate the failed original baud checks from the F1 rerun. Archived probe times start after the closure wait and cannot establish the earlier readiness estimates from ACK end. The only overlap captures are from SEN0592. All SEN0591 trials remain open.

Both reviewers rechecked the fixes. With `<run>` set to `C:/esp/build/sen059x-loop/f2-20261212-081008`, `python <run>/check.py` and `python <run>/review.py` from the checkout verified the archived frames, smoke requests, ten overlap records and 16 commissioning rows. The checks rejected a bad CRC, duplicate observation, missing key and false pass.

**Phase d acceptance, `4036c99360a9ccf08323331da54d8255e34cd20e`.** The wrapper verified synchronized main and a clean source tree. Receipt `local-checks/20261212-084246-acceptance-57448/receipt.json` records passing whitespace, Release Ninja configure and build with GCC 15.1.0, and 35/35 CTests. All 11 [CI jobs](https://github.com/janhavelka/SEN059x/actions/runs/48948385845) passed on this revision.

With `<accept>` set to `C:/esp/build/sen059x-loop/f2-20261212-084245`, `python test/native/run_fault_campaign.py --build-dir <accept>/host` passed 1,758 simulated cases in 534 transcripts across both SKUs and three profiles. Python 3.12.10 passed 86 tests with `python -m unittest discover -s test -v`. The two external checks above, three firmware hashes, probe self-test, 30 snapshot hashes, version check and `python scripts/check_docs.py` passed.

Two fresh reviewers checked the observation rows and reconstructed the archived ordering and write evidence. One clarification in the report distinguishes the SEN0592 console's cleanup timeout from a missing reply. The reviewer rechecked it. `python <accept>/verify_capture.py` confirmed matching CRC-valid replies and independent addressed readbacks in both runs. No SEN0591 result was inferred.

**14 December, tools ready and still Blocked.** No SEN0591 is connected yet. The reviewed tool copies the Tools section requires are in `C:/esp/build/sen059x-loop/hw-20261214/`, with diffs against the unchanged archive:
- `hil3.py`: an SKU-neutral console runner. It requires a port and model, keeps an as-found snapshot as the restore target, gates each write and safe-stops.
- `rawfw2` and `raw2.py`: the raw-frame tool checks the TX count, refuses to switch rate without an exact ACK, and adds the single-probe `bc1`. The driver opens without a reset and stops on a timeout, `TXERR` or `NOACK`.
- `frames.md`: the Work item 6 frames, checked by `raw2_selftest.py`.

The Work item 8 procedure was qualified on the isolated SEN0592 in 64 trials, outside F2's own rows. F2 forbids SEN0592 writes, so these baud writes ran under the owner's written permission in the 14 December session to use this bench's hardware, not under an F2 authorization record. No per-frame approval was requested. Each trial started from a rate verified by addressed read, made one transition and sent one probe. It read back at the new rate at least 200 ms after the ACK. The unit finished at its as-found words.

These SEN0592 results replace the stage 29 timing estimate in the [configuration reference](../reference/measurement-and-configuration.md#configuration-on-the-rs485-models), which the archive could not support. The 100 ms `BAUD_SWITCH_HOLDOFF_US` is longer than the slowest first answer, 50 ms at 4800. These trials did not exercise the holdoff path itself; the F1 console rerun did, at all eight rates. Every SEN0591 row remains open, and the SEN0591 run still needs its own authorization record.

### F3 — Shared bus and remaining SEN0592 rows

**Complete under the [scope decision](bench-shared-bus.md#scope-decision-14-december-2026), output [`bench-shared-bus`](bench-shared-bus.md).** Closed on 15 December 2026 with three SEN0592 heads; S1, S2's no-target capture, S3, M4 and any SEN0591 head stay open (see open items). [Archived F3 prompt](https://github.com/janhavelka/SEN059x/blob/3955201ff6a51e2bba9b78520546e1e291072500/docs/prompts/followup/F3-shared-bus-bench.md) Phase b began on 12 December 2026 on clean synchronized main at [`48fbba008fbced658dc7fd4756d479cb877beb69`](https://github.com/janhavelka/SEN059x/actions/runs/48948881911) with passing CI. F1's corrective commit and successful run 48819425999 are recorded above. The owner, adapter, codec and scheduler recovery tests are unchanged since `9effb6c`. F2 closed Blocked. SEN0591 ordering remains unqualified.

On 12 December zero heads were verified or tested. Physical count and installation unknown. No serial session, writes or final readbacks. [M1–M4 and S1–S4](bench-shared-bus.md#physical-rows) remain untested. The report records the external ESP32-S3 application and console builds, fixture requirements and [isolated SEN0592 evidence](bench-shared-bus.md#what-the-isolated-archive-shows). No published software changed.

Evidence in `C:/esp/build/sen059x-loop/f3-20261212-085205/` includes the source manifests, firmware, logs and [offline replay](bench-shared-bus.md#offline-replay). The bench application and console compiled and linked. The external simulation exercised four retained bindings, peer service, late frames, guard settlement, two marker shapes and CRC failure. No physical qualification follows from the simulation.

The source review traced the board adapter and marker dispatch. Independent reviewers reconstructed attribution, challenged late replies and acoustic claims, and checked the SEN0592 archive for reference measurements. The report distinguishes the three simulated clocks. The external checker originally accepted a peer sample moved to the wrong slot. It now compares both histories and rejects moved and duplicated samples. The original trace passed with 33 requests and 33 terminals. No calibrated reference was found.

**Phase c review.** All 11 jobs passed on the synchronized phase b checkpoint [`99a32be`](https://github.com/janhavelka/SEN059x/actions/runs/48950473338). Four fresh reviewers checked the six-file diff from `48fbba0`, manufacturer frames and callers, attribution, late replies, acoustic limits and the S1 reference. The isolated SEN0592 readings have no calibrated reference or stated uncertainty.

The external `check.py` accepted replies outside their ticket, a foreign reply, a copied sample and a cache change after CRC failure. It now checks the receive window and reconstructs every binding history. The [M2 procedure](bench-shared-bus.md#operating-limits) now polls only peers after the first quarantined timeout to avoid [exhausting marker lengths](../../test/native/test_scheduler_recovery.cpp). The attribution and late-frame reviewers rechecked the fixes. The original checker, manifest and trace are preserved under `review-c/phase-b/` in the run directory.

**Phase d acceptance, `b49799bd1ede5580ae05947847ec582a527e7991`.** The wrapper verified clean, synchronized main. Receipt `local-checks/20261212-091258-acceptance-61484/receipt.json` records passing whitespace, Release Ninja configure and build, and 35/35 CTests. All 11 [CI jobs](https://github.com/janhavelka/SEN059x/actions/runs/48951028461) passed on this revision.

Four fresh reviewers checked the changes from `48fbba0`, manufacturer frames and callers, per-binding attribution, late replies, acoustic controls and the S1 reference. No new findings. In phases c and d the external `simulate.ps1` and `python <run>/check.py` reproduced the same 33-ticket trace, verified 114 binding snapshots and 18 simulated smoke cases, and rejected 11 mutations. Three further checks rejected a reset sample age after CRC failure, a cleared quarantine and a peer sample replaced by the late reply. The original trace passed again.

Phase d logs are in `acceptance-d-091258/` under the run directory. With that path as `<accept>`, `python test/native/run_fault_campaign.py --build-dir <accept>/host` passed 1,758 simulated cases in 534 transcripts. All 18 smoke requests matched the expected bytes across both SKUs and three host profiles. Python 3.12.10 passed 86 tests with `python -m unittest discover -s test -v`. The [offline checks](../verification.md#offline-checks) for probe self-test, 30 bundled snapshots, version and `python scripts/check_docs.py` passed.

**14 December, isolated SEN0592: Partial.** The only head was the SEN0592 from 11 December, at address 1 and 115200 on COM18, at base `cb40a08`. The S2 range write was made under the owner's written permission in the session. The following passed:
- the smoke reads and as-found snapshot;
- single-head baselines through the console and through the external `bench2` application (95 requests, 95 terminals, and the capture checker passed);
- S2's in-range control at level 1: the object at 417–421 mm read `Usable` with no `0xFFFD`.

Range was restored to 5 and all eight final words matched the as-found snapshot. [Session record](bench-shared-bus.md#14-december-2026--isolated-sen0592)

In the afternoon the owner moved the supply to 12 V through a GPIO14 MOSFET switch, and the S4 cycles and the address change ran on bench-only builds:
- **Distance reads:** after the supply change all read 32 or 33 mm, with echoes of 184 or 189 µs. That covers 700 raw distance reads and 100 echo reads over five S4 power cycles, and the console reads at levels 1 and 5.
- **S4:** a short reading appeared in all five cycles. It was constant over the first 60 real-time reads in three of them. The bench owner later reported an object facing the sensor during these runs.
- **S2:** the no-target half is inconclusive. It read 32 mm and never returned `0xFFFD`.
- **Power-up bytes:** after each switch-on `rawfw3` delivered a `0x00` byte at about 18 ms and the unsolicited ASCII string `V1.0.13_A21_R4` at about 554 ms. One more byte followed each switch-off; it arrived after the 1 s capture and the next request found it unread, by 3.06 s at the earliest check. These are driver delivery times; the evening's bench adapter saw both single bytes earlier.
- **Address:** the head was moved from address 1 to 2 under the owner's request, verified by addressed reads. It kept address 2 through a power cycle.

[Afternoon record](bench-shared-bus.md#afternoon-switched-12-v-supply-s4-s2-retry-and-address-2) Checks after the doc corrections: 35/35 CTests, Python unittest discovery, the probe self-test and `python scripts/check_docs.py` pass.

In the evening the bench owner removed the object and joined a second SEN0592 at address 1. It shared the bus and the switched 12 V rail. No configuration was written.
- **S4:** five power cycles of both heads gave 1650 valid replies. No head stayed on one word over a cycle's first 60 real-time reads or read a short distance, and none returned a status word. Head B was read from 55 s after switch-on. The face was not inspected and the supply at the heads was not measured.
- **M1:** one example owner with two retained bindings made 1100 requests and got 1100 terminals. Every sample, setting, health counter and quarantine stayed on its own binding. The capture checker passed once its sample-generation rule matched the owner's request sequence.
- **Whole-rail interruptions:** in two trials each head whose request failed was quarantined and recovered with one marker. In trial 1 head A answered 0.11 s after switch-off and stayed trusted through the outage. The owner discarded the power-up bytes before the next request.
- **Still missing:** M1's inventory of termination, topology, supply and head B alone on the bus.

[Evening record](bench-shared-bus.md#evening-two-heads-on-one-bus-m1-and-whole-rail-interruptions)

At the bench owner's request head B then moved from address 1 to 3, by a unicast write on the two-head bus. It was verified by addressed reads, and head A's words were unchanged. Address 1 is free for a third head.

The bench owner then reduced the remaining scope: what two heads show is not repeated with three or four. [Scope decision](bench-shared-bus.md#scope-decision-14-december-2026) Resume as follows:
- **M2:** one data-pair unplug with two heads while the scheduler keeps polling. The plan is `logs4/m2-plan.txt`, and its opening power cycle also confirms head B's address. No supply trial.
- **M3, with S1 and S2 optional in the same session:** heads side by side at one measured flat target, baselines, then back-to-back interleaving. Add a few tape-measured distances, and open space at range level 1.
- **Not planned:** M4, S3 and four-head runs. F2 stays Blocked without a SEN0591.

On 15 December a third SEN0592 joined at address 1, and all three answered with unique addresses after a rail power cycle. [15 December record](bench-shared-bus.md#15-december-2026--three-heads-m2-m3-and-faster-recovery)
- **M2:** the bench owner pulled one head's leads while two peers kept polling. The peers answered every request, and no reply was misattributed. With the 14 December timing the head was out for about 15 s per pull: a timeout, two unanswered markers, then no TX until the 10 s horizon.
- **Owner timing:** at the bench owner's request the late-reply guard after a timeout became 20 ms plus reply time and one closure, and the horizon became 1 s. A request that ends before the documented device maximum has passed keeps the guard until it has. In the retest six outages each ended within one polling round of reconnection.
- **M3:** heads A and B were about 2 cm apart, facing a wall at about 66 cm. Head B read 658–662 mm throughout. Head A read 651–655 mm alone and up to 662 mm in part of the sequences after head C. The scene was not static, so the shift is not attributed. A head lying face down read 29–70 mm with no status word.
- **Still optional:** S1 with tape-measured distances, and S2 no target at level 1 with one head alone.

## Software evidence

### F4 — Write verification and vendor settlement

**Output `bench-console-write-corrections`, 29 December 2026.** [F4](https://github.com/janhavelka/SEN059x/blob/fce7fb6ae7317ea2d8bd6636dabcb6f202e564ea/docs/prompts/followup/F4-write-verification-and-vendor-settlement.md) builds on F1 `bench-remediation` and the guard and horizon changes in `b417133` and `e473d85`. Local verification used synchronized `main` at `e197f52c141f684e56745594a3695f029f7691ec` plus the edits below. The index was clean on entry. The working tree already contained the reviewed [audit](../functional-audit-2026-12-25.md), F4 index and ledger edits, and the untracked prompt. The tested code and tests match `git diff --binary e197f52 fce7fb6 -- examples/common test/native` with SHA-256 `5fe13db1969e1052fc6e50d5127da424567a76db7a453a235a4ecd96ccd9bb90`.

**Findings and replacements.** Replayed separately on SEN0591 and SEN0592 with synthetic UART traffic. Threshold cases use table 2 register `0x0206`. The corrections supersede the following behavior of the shared example owner at the base.

| Case | Failure before correction | Fix and regression evidence |
| --- | --- | --- |
| A · Medium | After expiry, an ACK triggered an unnecessary marker, or immediate `LINK_LOST` with all reply lengths exhausted. Expiry during the baud holdoff also sent a marker. | [Scheduler.cpp](../../examples/common/Scheduler.cpp) checks live entries at verification. [test_scheduler_commissioning.cpp](../../test/native/test_scheduler_commissioning.cpp) now passes all six previously failing cases and four live controls. Readback verifies 750 mm at 35 ms with the ordinary 108,393 µs budget. A live marker alone leaves the value unconfirmed and preserves the ACK. |
| B · Low | [Exchange.cpp](../../examples/common/Exchange.cpp) accepted equality at 53,140 µs, a late poll after RX at 59,500 µs with a 60,000 µs deadline, and premature settlement near the clock limit. | The listener and wake calculation use the later of window end and last delivery, clipping to the exclusive deadline before addition. [test_exchange.cpp](../../test/native/test_exchange.cpp) checks bounded wakes and UART precedence. [test_scheduler_vendor.cpp](../../test/native/test_scheduler_vendor.cpp) checks local TX success, timeout and guard recovery. With a 62,740 µs deadline, final RX at 60,989 µs still succeeds on a late poll. RX at 60,990 or 62,240 µs times out. |
| C · Low | An empty foreground poll established a gap between fragments at 14 and 18 ms, yet they produced responder 5. | [Exchange.h](../../examples/common/Exchange.h) and Exchange.cpp remember closure after a prefix until the next exchange. The exchange tests retain all eight bytes, reject a split across a proven boundary and accept intact or buffered echoes without a proven gap. |

**Review.** One reviewer checked source tables, frames, budgets and callers. Two implementers reproduced A and B/C separately with passing controls before correcting the owner. The lead integrated the fixes and added [test_idf_port.cpp](../../test/native/test_idf_port.cpp) replays through the human and machine dispatchers, covering preview, exact TX, deadlines, lost ACK, independent readback, settings and health. Fresh parallel reviews covered scope, implementation, and tests and simplicity. They found three low-severity gaps. The console replay now checks the human responder label and separate machine settlement fields, the commissioning tests use independent one-second and 100 ms expectations, and shifted [audit](../functional-audit-2026-12-25.md) links point to the original revision. A temporary build suppressing the human responder label failed the new check. The unmodified console passed. All three reviewers rechecked the fixes without further findings.

**Host simulation.** A clean Windows Release build with CMake 4.2.1, Ninja 1.13.2 and MinGW GCC 15.2.0 passed. Used `cmake -S test/native -B .pio/f4-host -G Ninja -DCMAKE_BUILD_TYPE=Release`, `cmake --build .pio/f4-host --config Release` and `ctest --test-dir .pio/f4-host -C Release --no-tests=error --output-on-failure`. The [F4 selection](https://github.com/janhavelka/SEN059x/blob/fce7fb6ae7317ea2d8bd6636dabcb6f202e564ea/docs/prompts/followup/F4-write-verification-and-vendor-settlement.md#acceptance) passed 7/7 and the full suite passed 35/35 after review.

Python 3.13.12 passed `python test/native/run_fault_campaign.py --build-dir .pio/f4-host` with 1,758 cases in 534 transcripts across both models and all three host profiles. Local evidence is in `.pio/f4-host/campaign.jsonl`. All 86 tests passed with `python -m unittest discover -s test -v`. The probe self-test (`python examples/python/sen059x_probe.py --self-test`), `python scripts/fetch_originals.py --verify` (30/30 snapshots), `python scripts/generate_version.py check`, clang-format on the seven changed C++ files and `git diff --check` passed.

**ESP32-S3 builds.** All three consoles compiled and linked with the default pins. The native console built with `C:\esp\idf.cmd 5.5.5 -C examples/espidf_basic -B C:\esp\build\sen059x-f4-cli -D IDF_TARGET=esp32s3 build` using a side-by-side installation of ESP-IDF v5.5.5.

Ran `pio --version`, `pio run --project-dir examples/01_basic_bringup_cli -e <profile> -j 4` and `pio pkg list --project-dir examples/01_basic_bringup_cli -e <profile>` in separate environments for `esp32-s3-devkitc-1` with Xtensa GCC 14.2.0.

| Profile | PlatformIO Core | Platform | Arduino-ESP32 | Result |
| --- | --- | --- | --- | --- |
| `sen059x-cli-esp32s3` | 6.2.0 | 8.0.0 | 3.3.12 (`4.30312.261024`, S3 libs 3.3.12, tool-esptool 2.50400.0) | Passed |
| `sen059x-cli-fieldcore-esp32s3` | 6.1.19 | 55.03.311 | 3.3.11 (IDF libs `5.5.5+sha.b774170ff46`) | Passed |

The initial FieldCore build mixed Python 3.13 with a Python 3.11 LittleFS extension. The next attempt could not locate the nested Xtensa compiler. Using a project-local Python 3.11 environment and the matching package's `xtensa-esp-elf/bin` on the build shell's path resolved both issues. No board configuration changed.

**Handoff.** Updated the [changelog](../../CHANGELOG.md), appended the [audit disposition](../functional-audit-2026-12-25.md#f4-disposition) and synchronized the [index](README.md). `python scripts/check_docs.py` passed. The lead pushed the verified software in [`fce7fb6`](https://github.com/janhavelka/SEN059x/commit/fce7fb6ae7317ea2d8bd6636dabcb6f202e564ea) and confirmed the same revision on `origin/main`. [CI run 52567368255](https://github.com/janhavelka/SEN059x/actions/runs/52567368255) covers that commit. No F4 software cases remain open. No board was flashed or physically tested. The F2 bench status is unchanged.

#### Independent F4 audit

On 29 December 2026 three parallel reviewers checked scope and callers, owner behavior and edge cases, and tests and simplicity. We compared `e197f52` with `fce7fb6` and rechecked the integrated fix. The concurrent instructions and prompt archive changes landed separately in `88ec193`. On each SKU, isolated Release replays against `e197f52` failed three expiry cases (A), five deadline cases (B) and two split echoes (C). Seven controls passed per SKU. All 17 passed per SKU on both `fce7fb6` and [`072b76f`](https://github.com/janhavelka/SEN059x/commit/072b76f0b55c4ab0c11be66d37be879e14e47ce1).

- **B, low.** When the port required its own closure signal and withheld it, [Exchange.cpp](../../examples/common/Exchange.cpp) returned 53,140 µs for 1,000 consecutive polls. A simulated clock following those wakes never reached the 62,740 µs timeout. The listener now uses the normal bounded poll after that first check. A read spanning the boundary still gets an immediate recheck.
- **B and C, low, test coverage.** [test_exchange.cpp](../../test/native/test_exchange.cpp) now follows wakes after late RX and while the receiver stays busy. It distinguishes an empty poll 1,500 µs after a prefix from one at exactly 1,750 µs. The tests rejected the previous owner and four temporary mutations that stalled or overshot a wake or closed a prefix too early or too late. All three reviewers rechecked the correction.

**Host simulation at `072b76f`.** Reran the [F4 acceptance commands](https://github.com/janhavelka/SEN059x/blob/fce7fb6ae7317ea2d8bd6636dabcb6f202e564ea/docs/prompts/followup/F4-write-verification-and-vendor-settlement.md#acceptance) with the tool versions above and fresh build directory `.pio/f4-audit`. Passed 7/7 focused and 35/35 full Release tests, 1,758 campaign cases in 534 transcripts, 86 Python tests, probe self-test, 30/30 snapshots, version, documentation, formatting and whitespace checks.

**ESP32-S3 builds at `072b76f`.** Both Arduino profiles above and the native ESP-IDF 5.5.5 console (`C:\esp\build\sen059x-f4-audit-cli`) linked with default pins. The initial FieldCore package check mixed Python 3.11 with the managed Python 3.13 environment and triggered its recreation. The successful run used a separate `PLATFORMIO_CORE_DIR` for each profile. The restored managed Core 6.1.19 passed `pip check`, project configuration and all 30 archive checks. No devices were accessed.

Confirmed `072b76f` on `origin/main`. All 11 jobs passed in [CI run 52569902095](https://github.com/janhavelka/SEN059x/actions/runs/52569902095). F4 remains Complete.

## Follow-ups

Each active follow-up has one row here. Set its status when work starts or stops. Record software checks separately from physical observations. [F2 — SEN0591 bench parity](followup/F2-sen0591-bench-parity.md)

| Follow-up | Output | Status |
| --- | --- | --- |
| F2 | `bench-sen0591` | Blocked |
| F3 | `bench-shared-bus` | Complete |
| F4 | `bench-console-write-corrections` | Complete |

F2 depends on `bench-remediation`, whose CI run on `9effb6c` passed. [CI run 48819425999](https://github.com/janhavelka/SEN059x/actions/runs/48819425999)

F4 closes the three confirmed issues in the [functional audit](../functional-audit-2026-12-25.md#f4-disposition) of the shared example bus owner. The [independent F4 audit](#independent-f4-audit) also covers wake scheduling when the receiver stays busy.

## Open items

These stay open until a source or a physical observation establishes them. [Open questions](../open-questions.md)

- **Subzero temperature encoding** on both SKUs. The decoder keeps ambiguous high words raw.
- **Word timing within one block read.** Whether the words of one contiguous FC03 come from one acquisition is unverified on both SKUs.
- **`0xFFFE` semantics.** The interference word has not been observed, including in the three-head acoustic run.
- **SEN0592 rows left open by F3.** A tape-referenced distance check (S1), a no-target capture through the console with one head alone (S2), wire times of the power-up bytes (S3), placement (M4), a controlled acoustic scene, and the fixture's termination, topology and supply at each head.
- **Product integration.** Neither pinned FieldCore product profile links SEN059x.
