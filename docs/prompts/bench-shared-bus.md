# F3 — Shared-bus bench record, 12 December 2026

**Offline preflight only.** Zero heads verified or tested for F3. The physical
count is unknown. All eight physical rows are untested. No port was opened,
board flashed, frame sent, setting changed, cable removed or supply cycled.
There is no F3 wire capture, as-found reading, final readback or restoration
result. [Procedure and acceptance](followup/F3-shared-bus-bench.md) ·
[Ledger](PROGRESS.md#physical-evidence)

## Fixture and read-only preflight

The handoff, checkout and evidence directories contain no current installation
record. Python 3.12.10 and pySerial 3.5 listed ten ports with
`python -m serial.tools.list_ports -v`. COM18 was among them. One isolated
SEN0592 used that port on 11 December. Neither the port name nor an addressed
response identifies a head today.

| Required before use | As found on 12 December |
| --- | --- |
| Head count, markings, unit IDs, assigned and original addresses, baud and 8N1 | Unknown for both SKUs. No evidence of unique endpoints or a common rate. |
| Supply measured at each head | Unknown. Verify 3.3–12 V for SEN0591 and 3.3–24 V for SEN0592. |
| Trunk and stub lengths, two end terminations, bias, common reference | Unknown. Record the layout and actual components. |
| Sole master, board, transceiver, DE and /RE wiring, echo suppression | Unverified. Check the receiver is disabled during TX before using the board adapter. |
| Targets, emitter positions, reference calibration and uncertainty | Unavailable. No distance or acoustic comparison. |
| Analyser model, sample rate, resolution and trace channels | Unknown. No TX, DE, RX or independent A/B receiver capture. |
| Permission for isolated address assignment, isolated range change and restoration, power cycles | None established. The shared bus stays read-only. |

After confirming the [installation](../reference/hardware.md#wiring), wait at
least 1 s from power-up. On one isolated head at a time, select the marked
model and actual host rate and address in the [console](../operator-cli.md).
Use `config read address`, `config read baud` and `read realtime` in order.
Stop on an unknown or mismatched endpoint. Any required address assignment
needs separate authorization, an isolated as-found record, preview, one
confirmation and independent addressed verification. Record both endpoints.
Join only unique standard addresses at the same rate. Repeat a read per head
on the trunk. At the end read each head's address and baud again and compare
them with the recorded state. Keep one master throughout.

## External application and evidence

Clean base `48fbba008fbced658dc7fd4756d479cb877beb69`. Run directory
`C:/esp/build/sen059x-loop/f3-20261212-085205/`. Both ESP32-S3 builds used
PlatformIO Core 6.2.0, Espressif 32 8.0.0, Arduino 3.3.12 on IDF 5.5.5,
4 MB flash, USB CDC, TX16, DE17 and RX18. These pins are build choices.
The [board adapter](../../examples/01_basic_bringup_cli/src/ArduinoBus.h)
assumes a point-to-point transceiver with its receiver disabled during TX.
It cannot confirm physical isolation. Its multidrop use remains untested.

| Build | Source identity | Firmware SHA-256 prefix |
| --- | --- | --- |
| External `bench/`, environment `f3` | SHA-256 of `bench.sha256`, the four-file source manifest, is `a877d1ab5fbd2302f8608d7347fc74f8bbffe9666bf18458e767933155ea6c4a`. Uses the base codec, owner and adapter. | `76ec15534b3e` |
| `examples/01_basic_bringup_cli`, environment `sen059x-cli-usb-rs485` | Git tree `ff90b34c25ea03f7689e374aeea70c5d189fdfec` with common sources and core at the same base. | `7480521e4bf3` |

Build logs are `build.log` and `console.log`. Full binary and input hashes
are in `manifest.sha256`. Reproduce with the pinned Python environment and
`python -m platformio run --project-dir <project> -e <environment>`.
Use the run's `core/` as `PLATFORMIO_CORE_DIR` and separate
`PLATFORMIO_BUILD_DIR` paths `board/` and `build/`, respectively.

### Operating limits

- The console's `useaddr` replaces slot 0. For M1 and M2 use the external
  application with one [scheduler](../../examples/common/Scheduler.h).
  It starts idle and requires **115200 baud 8N1**. Use only a matching
  fixture. Send LF-terminated ASCII `add SEN0592 <address>` or
  `add SEN0591 <address>` for each of two to four identified heads. Match
  every `BOUND` line to the inventory. Put the M2 test head in slot 0.
- The first `round` or `peers` locks the bindings. Each `round` polls all
  heads once in slot order. Successive polls per head rotate through
  real-time distance, temperature, address, processed
  distance and baud. Each new ticket follows settlement and gets the owner's
  read and marker budgets plus 5 ms scheduling margin. No automatic retry.
  Wait for `DONE` before another command. Reject incomplete or overflowed
  records. Keep the setup log with each run.
- Run separate trials for the data pair and the authorized supply interruption.
  Record intervention times independently. Run one `round` during the loss.
  After slot 0 times out and settles with `quarantine=1`, use only `peers`
  until reconnection. After restoring power, keep polling peers for at least
  1 s before addressing slot 0. Resume with `round` while the quarantine is
  live (less than 10 s from settlement on the owner clock). Check the marker
  TX and reply before crediting recovery. Two more silent full rounds can
  exhaust both remaining marker lengths. If quarantine expires or no marker
  was sent, record the gap and leave marker recovery unverified.
  [Guard and marker rules](../reference/protocol/Modbus_RTU_notes.md#receiving-a-reply-on-a-shared-bus)
- The app buffers output until settlement. Times are foreground
  `esp_timer_get_time()` readings in 1 µs units. Cache ages use 1 ms ticks.
  TX counts are accepted bytes, RX lines are batches, and DE lines time
  software calls. Zero `gap_us` means no gap reported. These observations
  cannot establish wire edges, acoustic firing times or host delivery times.
  The archived USB JSONL times are rounded to milliseconds.
- Read `START`, TX/RX, `END` and `SETTLED` together by ticket within one
  session. After each settlement, `STATE` lists each binding's address,
  health totals, endpoint trust and quarantine. Measurement fields give
  raw word, sample generation, age in ms and [quality](../../include/SEN059x/Measurements.h).
  Setting fields give raw word, age and trust. A previous word can remain
  visible after a failed ticket. A marker can itself start ranging.

## Offline replay

From the checkout run the external `simulate.ps1` then `python <run>/check.py`.
GCC 15.1.0 compiled the bench logic with the real owner and
[fake port](../../test/native/SchedulerFixture.h). The clock is scripted
in microseconds. The 33 logical requests in `simulated.log` produced 33
terminals and 34 FC03 transmissions including markers. The four sections
below use three independent clocks. The final section resumes the first
owner's clock and tickets at ticket 21.

| Log lines | What the trace establishes |
| --- | --- |
| 1–230 | Four retained slots at addresses 1–4 completed five rounds. Each had five successes. Address 1 returned the published 751 mm real-time reply. Peer histories stayed separate. |
| 231–305 | Slot 0 timed out at 1,162,695 µs and settled quarantined at 1,305,053 µs. Slot 1 then read 800 mm. A stale seven-byte response during the nine-byte marker yielded `LINK_LOST` with zero payload attempts. Peers continued. The eleven-byte marker cleared quarantine before the address read. No marker sample was published. |
| 306–328 | During address 2's read, a CRC-valid late reply from address 1 carried the word 300. Only address 2's own reply updated slot 1 with 900 mm. Slot 0 stayed empty. |
| 329 onward | A corrupt CRC left the prior 751 mm observation in slot 0 with its original generation and increased age. Peers still completed. |

The phase c checker reconstructed all 114 binding snapshots from the
scripted exchanges. It rejected 11 mutations covering wrong addresses,
missing terminals, misplaced replies, changed or copied samples and a
cache update after a CRC error. A separate SHA-256 check matched the
original trace byte for byte. The original checker, manifest and trace are
in `review-c/phase-b/` under the run directory.

The checker also matched the three smoke requests against 18 simulated cases from
`f2-20261212-084245/host/campaign.jsonl` across both SKUs and
three profiles. Neither that campaign nor the fake port exercises a real bus.

## Physical rows

Every row is **Blocked and untested**. M1–M4 lack observations on either
SKU. S1–S4 concern SEN0592 only.

| Row | Missing evidence and conditions for a result |
| --- | --- |
| M1 | Two or more verified heads. Match bytes, units, completion and per-binding state to each scheduled endpoint. Check peer service after each settlement and exactly one terminal per request. |
| M2 | Same fixture, separate data and supply interruptions, timed guard, quiet settlement, quarantine, peer traffic, marker outcome and first successful read. Retain late or malformed bytes. Any injection requires isolated instrumentation as the sole master. SEN0591 recovery remains unqualified without [ordering evidence](bench-sen0591.md#sen0591-observations). |
| M3 | Four heads and one baseline per head with the others silent. Compare distributions under controlled sequences with actual adjacent request intervals. Preserve each head's raw words, including any `0xFFFD` or `0xFFFE`, with its schedule. No cross-talk interval established. |
| M4 | Four heads, baseline, measured target geometry and emitter placements varied independently of schedule. No placement result. |
| S1 | No calibrated flat-target positions or reference uncertainty across 30–5000 mm. Compare processed and real-time distributions separately. Report signed error in mm against the measured reference. DFRobot gives `1 + S × 0.3%` cm without defining S. State any interpretation and keep reference uncertainty separate. [Source limits](../reference/hardware.md#measurement-limits) |
| S2 | No authorized isolated level-1 trial with an in-range control and no target in range. Retain all three raw words and current console qualities for `0x0100`, `0x0101`, `0x010A`. Restore and verify the original `0x021F` by addressed read. |
| S3 | No analyser or known sample rate. Correlate TX start, drain, DE release, first and last reply bytes, frame end and owner deadline at the actual baud. |
| S4 | Zero authorized cycles. Recurrence unknown. After each cycle record supply, face condition, time since power-up, raw words and echo time for at least 60 reads of each distance mode with a clear face. |

## What the isolated archive shows

The following line numbers refer to the unchanged 11 December SEN0592
archive in `C:/esp/build/sen059x-loop/hil-20261211/`. The checker verified
the eight F2 archive hashes. These are historical observations from one head.

- **M1 and M2.** In `hil2.jsonl` lines 352, 359, 363 and 368 the console
  alternated addresses 7 and 1 across generations 6–9. The absent-address
  trial retained no simultaneous peer binding.
- **S2.** After level-1 readback at `hil.jsonl` line 560, lines 562–580
  show `0xFFFD` in 4/8 real-time and 2/8 echo reads. The earlier console
  classified those as `OutOfProfile` and `Usable` respectively. The three
  processed words were 611, 627 and 637 mm. The [current decoder tests](../../test/native/test_measurements.cpp)
  expect `NoTarget` only for those SEN0592 real-time and echo status words.
  In `hil2.jsonl` lines 116–145 and 161–190, both level-1 trials returned
  12 usable real-time and 12 usable echo words each. Distances were 458–473
  and 608–622 mm respectively. The latter median was 615 mm. Neither trial
  included processed distance or established a controlled no-return condition.
- **S4.** In `hil.jsonl` lines 1098–1157 and 1161–1175, 60 real-time and
  15 processed reads all returned 41 mm. Lines 1207–1246 show 40 echo reads
  of 235 µs. These sequences cannot establish a second occurrence, the
  reference distance, or timing relative to a measured supply edge.
