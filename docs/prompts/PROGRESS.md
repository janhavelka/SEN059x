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

### F3 — Shared bus and remaining SEN0592 rows

**Blocked, output [`bench-shared-bus`](bench-shared-bus.md).** Phase b began on 12 December 2026 on clean synchronized main at [`48fbba008fbced658dc7fd4756d479cb877beb69`](https://github.com/janhavelka/SEN059x/actions/runs/48948881911) with passing CI. F1's corrective commit and successful run 48819425999 are recorded above. The owner, adapter, codec and scheduler recovery tests are unchanged since `9effb6c`. F2 closed Blocked. SEN0591 ordering remains unqualified.

Zero heads verified or tested. Physical count and installation unknown. No serial session, writes or final readbacks. [M1–M4 and S1–S4](bench-shared-bus.md#physical-rows) remain untested. The report records the external ESP32-S3 application and console builds, fixture requirements and [isolated SEN0592 evidence](bench-shared-bus.md#what-the-isolated-archive-shows). No published software changed.

Evidence in `C:/esp/build/sen059x-loop/f3-20261212-085205/` includes the source manifests, firmware, logs and [offline replay](bench-shared-bus.md#offline-replay). The bench application and console compiled and linked. The external simulation exercised four retained bindings, peer service, late frames, guard settlement, two marker shapes and CRC failure. No physical qualification follows from the simulation.

The source review traced the board adapter and marker dispatch. Independent reviewers reconstructed attribution, challenged late replies and acoustic claims, and checked the SEN0592 archive for reference measurements. The report distinguishes the three simulated clocks. The external checker originally accepted a peer sample moved to the wrong slot. It now compares both histories and rejects moved and duplicated samples. The original trace passed with 33 requests and 33 terminals. No calibrated reference was found.

**Phase c review.** All 11 jobs passed on the synchronized phase b checkpoint [`99a32be`](https://github.com/janhavelka/SEN059x/actions/runs/48950473338). Four fresh reviewers checked the six-file diff from `48fbba0`, manufacturer frames and callers, attribution, late replies, acoustic limits and the S1 reference. The isolated SEN0592 readings have no calibrated reference or stated uncertainty.

The external `check.py` accepted replies outside their ticket, a foreign reply, a copied sample and a cache change after CRC failure. It now checks the receive window and reconstructs every binding history. The [M2 procedure](bench-shared-bus.md#operating-limits) now polls only peers after the first quarantined timeout to avoid [exhausting marker lengths](../../test/native/test_scheduler_recovery.cpp). The attribution and late-frame reviewers rechecked the fixes. The original checker, manifest and trace are preserved under `review-c/phase-b/` in the run directory.

**Phase d acceptance, `b49799bd1ede5580ae05947847ec582a527e7991`.** The wrapper verified clean, synchronized main. Receipt `local-checks/20261212-091258-acceptance-61484/receipt.json` records passing whitespace, Release Ninja configure and build, and 35/35 CTests. All 11 [CI jobs](https://github.com/janhavelka/SEN059x/actions/runs/48951028461) passed on this revision.

Four fresh reviewers checked the changes from `48fbba0`, manufacturer frames and callers, per-binding attribution, late replies, acoustic controls and the S1 reference. No new findings. In phases c and d the external `simulate.ps1` and `python <run>/check.py` reproduced the same 33-ticket trace, verified 114 binding snapshots and 18 simulated smoke cases, and rejected 11 mutations. Three further checks rejected a reset sample age after CRC failure, a cleared quarantine and a peer sample replaced by the late reply. The original trace passed again.

Phase d logs are in `acceptance-d-091258/` under the run directory. With that path as `<accept>`, `python test/native/run_fault_campaign.py --build-dir <accept>/host` passed 1,758 simulated cases in 534 transcripts. All 18 smoke requests matched the expected bytes across both SKUs and three host profiles. Python 3.12.10 passed 86 tests with `python -m unittest discover -s test -v`. The [offline checks](../verification.md#offline-checks) for probe self-test, 30 bundled snapshots, version and `python scripts/check_docs.py` passed.

Resume with the [fixture inventory and isolated smoke reads](bench-shared-bus.md#fixture-and-read-only-preflight). M1–M2 require at least two uniquely addressed heads on one owner. M3–M4 require four heads, individual baselines and controlled sequences. For SEN0592, S1 lacks a calibrated reference and uncertainty, S2 an authorized isolated range trial with restoration, S3 an analyser capture and sample rate, and S4 authorized power cycles. No physical recovery or restoration was verified.

## Follow-ups

Each active follow-up has one row here. Set its status when work starts or stops, and add its evidence entry under the physical evidence above. [F2 — SEN0591 bench parity](followup/F2-sen0591-bench-parity.md) · [F3 — Shared bus and remaining SEN0592 rows](followup/F3-shared-bus-bench.md)

| Follow-up | Output | Status |
| --- | --- | --- |
| F2 | `bench-sen0591` | Blocked |
| F3 | `bench-shared-bus` | Blocked |

Both depend on `bench-remediation`, whose CI run on `9effb6c` passed. [CI run 48819425999](https://github.com/janhavelka/SEN059x/actions/runs/48819425999)

## Open items

These stay open until a source or a physical observation establishes them. [Open questions](../open-questions.md)

- **Subzero temperature encoding** on both SKUs. The decoder keeps ambiguous high words raw.
- **Word timing within one block read.** Whether the words of one contiguous FC03 come from one acquisition is unverified on both SKUs.
- **`0xFFFE` semantics.** The interference word has not been observed. F3 records any occurrence during its acoustic rows.
- **Product integration.** Neither pinned FieldCore product profile links SEN059x.
