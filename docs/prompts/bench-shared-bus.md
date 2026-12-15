# F3 — Shared-bus bench record, 12, 14 and 15 December 2026

**Two SEN0592 heads on one bus.** The 12 December preflight was offline.
On 14 December one SEN0592 was first tested alone. S2's in-range control
passed. In the afternoon it read 32–33 mm; the bench owner later
reported an object facing it. In the evening, with the object removed, a
second SEN0592 joined the bus and the switched rail. Over five power
cycles neither head stayed on one short reading. M1 held on two retained
bindings, and after whole-rail interruptions every quarantined head
recovered. On 15 December a third SEN0592 joined at address 1 (heads at
1, 2 and 3). M2 passed with one head's data pair pulled while two peers
kept polling. The owner's recovery timing was then shortened, and the
unplugged head returned within one polling round of reconnection instead
of after about 14 s. One M3 run showed no clear interaction between two
adjacent heads. S2's no-target half, M4, S1 and S3 remain untested. No
analyser, calibrated reference or separate supply was used.
[Archived procedure and acceptance](https://github.com/janhavelka/SEN059x/blob/3955201ff6a51e2bba9b78520546e1e291072500/docs/prompts/followup/F3-shared-bus-bench.md) ·
[Ledger](PROGRESS.md#physical-evidence) ·
[14 December session](#14-december-2026--isolated-sen0592) ·
[Evening, two heads](#evening-two-heads-on-one-bus-m1-and-whole-rail-interruptions) ·
[15 December, three heads](#15-december-2026--three-heads-m2-m3-and-faster-recovery)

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
  live (less than `LATE_REPLY_HORIZON_US` after the last failure on the owner
  clock, 1 s since 15 December and 10 s before). Check the marker
  TX and reply before crediting recovery. Two more silent full rounds can
  exhaust both remaining marker lengths. If quarantine expires or no marker
  was sent, record the gap and leave marker recovery unverified.
  [Guard and marker rules](../reference/protocol/Modbus_RTU_notes.md#receiving-a-reply-on-a-shared-bus)
- The 12 December app buffers each command's output until its `DONE`. Times are foreground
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

## 14 December 2026 — isolated SEN0592

The SEN0592 from 11 December was the only head and the only master, on the ESP32-S3 board at
COM18 (USB serial `1C:DB:D4:80:C9:5C`), with TX16, DE17 and RX18 and a tied DE and /RE
transceiver. Address 1, 115200 baud 8N1. The supply at the sensor, the termination
and the cable length were not measured. The target was a static object that read
417–421 mm, with no calibrated reference. Base `cb40a08`.

**Authorization.** The owner gave written permission in the session to use this bench's
hardware. The only configuration writes were:
- S2 range 5 → 1 → 5;
- 64 baud-code changes at address 1 for the F2 tool qualification below, each returned to code 9.

In the morning there were no address writes, vendor sends or power cycles. The afternoon
is recorded [below](#afternoon-switched-12-v-supply-s4-s2-retry-and-address-2).

**Builds.** All were made with `scripts\pio.cmd` (PlatformIO Core 6.1.19, Espressif 32 8.0.0, Arduino 3.3.12):
- the console `sen059x-cli-usb-rs485` `cf0583637ac1`, used for every console result below;
- the reviewed raw-frame tool `rawfw2` `5b334e09c1c0`;
- the external multi-head bench `bench2` `32202a5151ca`.

The console left on the board after the morning, `afee519a1418`, was rebuilt from the edited working tree. The afternoon replaced it with `consolepwr`. It differs only in version metadata and a comment. Evidence directory: `C:/esp/build/sen059x-loop/hw-20261214/`, with `hil3.py`, `raw2.py`, `baud_trials.py`, `bench2/`, `logs/` and the hashes.

| Check | Result |
| --- | --- |
| Smoke and as-found | `config read address` 1, `config read baud` code 9 and `read realtime` 419 mm. Host reattach kept the boot ID and model. As-found words: address 1, baud 9, polarity 1, threshold 2050, angle 4, uart-unit 0, noise 1, range 5. |
| Single-head baseline at range 5 | 30 reads of each kind, all `Usable`. Processed 417–421 mm in 616–643 ms. Real-time 417–421 mm in 109–120 ms. Temperature 25.0 °C. Echo 2397 µs. Each setting read took 11 ms. Console elapsed times. |
| S2, in-range control | Range set to 1 and verified by addressed read. Processed: 8 reads of 417 mm in 150–151 ms. Real-time: 24 reads of 417–421 mm in 18–19 ms. Echo: 24 reads of 2397–2415 µs. All `Usable`, with no `0xFFFD` or `0xFFFE`. Range restored to 5 and verified. |
| S2, no target in level 1 | **Untested.** Needs a field with nothing inside about 0.5 m, and nothing at the 0.6 m reported on 11 December. |
| Final state | All eight words equal the as-found snapshot, read through the console after the raw trials. |
| `bench2` single-head baseline | One head bound, `base` commands, read only. 95 requests and 95 terminals. Real-time 416–420 mm and echo 2392–2415 µs, temperature 24.5 °C, no status words. Request intervals logged on the board clock in µs. `check_capture.py` passed. This is the M3 baseline for this head at this geometry. |
| Console smoke after reflash | Address 1, baud code 9, real-time 417 mm. |

The F2 baud-readiness procedure was also tested on this unit with `bc1`: 64 single-probe
trials and readbacks, recorded in the
[configuration reference](../reference/measurement-and-configuration.md#configuration-on-the-rs485-models).

### Afternoon: switched 12 V supply, S4, S2 retry and address 2

**Fixture change.** The owner moved the sensor supply from 5 V to 12 V. The supply ran
through an N-channel MOSFET switched by GPIO14, high for on. The owner described it and
did not measure the voltage at the sensor. The owner reported open space in front of
the sensor for S2. Nobody checked the face or the space within 0.5 m. The head, board,
pins and bus were unchanged.

**Authorization.** The owner gave control of the supply switch and asked for the head to be
moved off address 1. The configuration writes were:
- S2 range 5 → 1 → 5 at address 1;
- address 1 → 2.

The controlled power cycles were:
- four switch checks;
- one power-up capture;
- five S4 cycles;
- one persistence check.

Each of six reflashes also released GPIO14. With GPIO14 undriven the head did not answer.

**Builds.** All were built with the same toolchain as the morning builds:
- `rawfw3` `d26200bace11`: `rawfw2` with `pwr` and `pwrl` (switch, then log each received
  byte for a set time) and an absolute drain time on every frame. Two earlier images of it
  were overwritten. They ran only the first four switch checks.
- `consolepwr` `daf158b1145b`: the repository console at `cb40a08`. Its `setup()` drives
  GPIO14 high before the owner's 1 s power-on interval starts. Its version metadata reads
  `cb40a08+consolepwr`.

The host scripts were `power_s4.py`, `addr_change.py` and `hil3.py`. Hashes are in
`tools-20261214b.sha256`. Logs are in `logs2/`, in the same evidence directory. All
times below are UART driver delivery on the board's µs clock.

| Check | Result |
| --- | --- |
| Supply switch | With GPIO14 high the address read answered. After 3 s low, three reads each got no reply (4 trials). No byte arrived within 1 s of any of the 6 captured switch-offs. In each off period one byte arrived later. The next request discarded it unread, by 3.06 s after switch-off in the switch checks and by 5.06 s in the S4 cycles. |
| Power-up bytes | In 6 captures, the receiver delivered one `0x00` byte 18.4–18.5 ms after every switch-on. It may be a line transient rather than a sent character. 14 unsolicited ASCII bytes, `V1.0.13_A21_R4`, followed 535.8 ms later, delivered at 554.2–554.5 ms and received cleanly at the configured 115200 baud. Their delivery spacing is shorter than one character time, so the string was on the wire from about 553 ms. |
| First reply after switch-on | An address read transmitted 123.2–126.2 ms after switch-on was answered in each of 3 trials, on an overwritten `rawfw3` image. Earlier times were not probed. |
| S4, five cycles at address 1 | Each cycle: 5 s off, then on. The `pwrl` capture took 1.2 s, then came 60 real-time, 60 processed, 20 echo, 5 temperature and 20 more real-time reads, 1.24–55.4 s after switch-on. All 825 replies were valid, with no `0xFFFD` or `0xFFFE`. Real-time read 32 mm (33 mm in 5 of 400 reads). Processed read 32 mm every time. Echo read 184 µs (189 µs in 2 of 100 reads). Temperature read 25.0 °C. Replies arrived 104–117 ms after drain for real-time and 605–648 ms for processed. The 32 mm reading was constant over all 60 real-time reads in cycles 1, 2 and 5. |
| S2, no-target attempt | Range 5 → 1, verified by addressed read. Processed: 8 reads of 32 mm in 354–375 ms. Real-time: 24 reads of 32 mm. Echo: 24 reads of 184 µs, both kinds in 56–65 ms. All `Usable`, with no `0xFFFD`. At level 1 the morning control took 150–151 ms and 18–19 ms. Range was restored to 5 and verified. |
| Address 1 → 2 | Address 2 was silent first. As-found address 1 and baud code 9 were read, the change was previewed, then confirmed once with `maintenance on isolated`. The device sent the ACK and the console verified address 2 by readback. Independent reads at address 2 gave address 2, baud code 9 and real-time 32 mm. Address 1 was silent. |
| Persistence | After 5 s off, address 2 answered 3/3 address reads and one baud read gave code 9. Address 1 was silent 3/3. |
| Final state | `consolepwr` is on COM18 and the head is powered. As-found at address 2: baud 9, polarity 1, threshold 2050, angle 4, uart-unit 0, noise 1, range 5. Ten console reads of each kind gave 32 mm, 32 mm, 25.0 °C and 184 µs. |

**Reading.** In the morning the head read 417–421 mm. After the supply change every
distance read gave 32 or 33 mm, and every echo 184 or 189 µs. Every console read gave
32 mm and 184 µs, at range levels 1 and 5. Of the raw reads, all but 5 real-time and
2 echo reads did. Every one of those reads followed a power-up.
The bench cannot tell whether an object sat about 32 mm from the face or the reading was
an artifact like the 41 mm reading of 11 December. So S2's no-target half is inconclusive.
S4 shows the short reading after each of five cycles. It was constant over the first 60
real-time reads in three of them. S4 does not show that the power cycle caused it.
In the evening the bench owner reported an object facing the sensor during the afternoon
and removed it. The head then read about 0.3–1.4 m ([evening record](#evening-two-heads-on-one-bus-m1-and-whole-rail-interruptions)).

### Evening: two heads on one bus, M1 and whole-rail interruptions

**Fixture.** The bench owner removed the object from in front of the afternoon head, called
head A here, at address 2. A second SEN0592, head B, was joined to the same RS485 pair and the same
switched 12 V rail, so GPIO14 switches both heads. Head B arrived at address 1, which is
probably its factory setting, and was not written. The fixture holds at most three heads.
Nobody recorded the termination, cable lengths, head spacing or emitter placement.
The supply at the heads was not measured. The scene in front of the heads was not
recorded; head A's readings moved within and between cycles. No configuration write
was made. Head B was read only with head A idle, never alone on the bus, so the
preflight's read of each head alone is missing for B. "Owner" below means the example
scheduler owner unless it says bench owner.

**Builds and tools.** `rawfw3`, `consolepwr` and `bench3` are byte-identical to the
afternoon builds: `d26200bace11`, `daf158b1145b` and `669f18ee73ea`. `bench3` is `bench2`
plus a `pwr 0|1` command. That command switches GPIO14 at once, stamps a `MARK` and
blocks measurement commands for 1 s after switch-on. `power_s4b.py` is `power_s4.py`
reading several addresses in turn after each power-up. Hashes are in
`tools-20261214c.sha256` and logs in `logs2/s4b*`, `logs2/diag3.jsonl` and `logs3/`.

| Check | Result |
| --- | --- |
| Re-attach | Head A, left disconnected by mistake, gave no reply, and a 3 s off and 1.5 s on capture received no byte at all, so the power-up bytes come from the head, not the switch. After the bench owner reconnected it, the first request found 21 stale bytes. |
| Both heads, raw reads | Address 2 returned address 2 and baud code 9. Address 1 returned address 1 and baud code 9. Head A read 1422 mm with an echo of 8176 µs, and head B read 1783 mm with an echo of 10252 µs. Both read 25.5 °C. |
| S4, five cycles, both heads | Each cycle was 5 s off, then on with a 1.2 s capture. Then head A and head B in turn each got 60 real-time, 60 processed, 20 echo, 5 temperature and 20 more real-time reads, while the other head stayed idle. All 1650 replies were valid, with no `0xFFFD` or `0xFFFE`. No head stayed on one word over a cycle's first 60 real-time reads (head A 2–11 distinct words per cycle, head B 3–5), and none read a short distance. Head A read 366–503 mm real-time and 370–576 mm processed, plus one processed read of 1373 mm, with echoes of 2110–2587 µs. Head B read 1776–1786 mm, apart from two real-time reads of 1388 and 1383 mm, with echoes of 10212–10252 µs. Head B's reads ran 55–108 s after switch-on, so the first minute after power-up was observed for head A only. |
| Power-up with two heads | In 6 captures the receiver again delivered 15 bytes per switch-on: `0x00` at 18.47–18.52 ms and one `V1.0.13_A21_R4` at about 554.3 ms. Only one string arrived from two heads, clean and with no lost byte. The bench cannot tell whether the two heads sent identical, overlapping strings or only one sent. A single byte followed each switch-off. `rawfw3` timed it once, 1.57 s after switch-off. In the S4 cycles it arrived after the 1 s capture and the next request found it unread. |
| Console, joined bus | `hil3` select, smoke and as-found at each address. Head A matched its stored as-found words. Head B as-found: address 1, baud 9, polarity 1, threshold 2050, angle 4, uart-unit 0, noise 1, range 5. Ten reads of each kind, all `Usable`: head A 430–434 mm, 26.0 °C, echo 1058–2259 µs. Head B 350–373 mm, 25.0 °C, echo 2029–2133 µs, unlike its 1.78 m before and after. |
| M1, two bindings | One owner kept both bindings: slot 0 for head A at 2 and slot 1 for head B at 1. There were 15 commands and 1080 requests, with 1080 terminals, all `OK` and 540 per binding. Settings reads returned each binding's own address and baud code 9. Temperatures stayed per binding: 26.0 °C for A and 25.0 °C for B. `check_capture.py` passed attribution, per-binding cache and health, plan order, gaps and one terminal per request. The first request discarded the 15 power-up bytes the boot had left in the FIFO. |
| Two-head firing (supplementary) | Single-head real-time baselines were taken before and after. Head A read 313–454 mm (120 reads) and head B 1777–1781 mm (120 reads). Interleaved real-time sequences ran A then B with actual adjacent TX-start intervals of about 115 ms (back to back), 150 ms, 300 ms and 1000 ms, and B then A back to back. Head B stayed at 1776–1781 mm in every one, though the proportions of its words differed from the baselines. In the interleaved processed sequence one head B read gave 1366 mm. An interleaved echo sequence was also run. During the first rotation, head B returned 347–387 mm in 3 of 8 real-time and 2 of 8 processed reads. Those values lie inside head A's range at the time, but the console had just read head B at 350–373 mm. With an unrecorded scene these reads separate neither cross-talk nor an object. |
| Whole-rail interruption, trial 1 | `pwr 0` while both bindings were trusted. A temperature request to head A, sent 2 ms after switch-off, got a valid reply 0.11 s after switch-off. The request to head B, sent 112 ms after switch-off, got one `0x00` byte with a UART receive error (framing, parity or break; the log records only `IO`) 225 ms after switch-off. It ended `IO`, then came a guard of 142 ms, settlement and quarantine of B only. Head A stayed trusted with no failure. After 5.4 s off came `pwr 1`. The bench reported idle RX at 2.0 ms and 556 ms. 1.36 s after switch-on the first request, to head A, discarded 15 bytes (`0x00` and the string, UART status `IO`). It then succeeded without a marker. Head B's first request sent the `0x0101`×2 marker, accepted its reply, completed and cleared the quarantine. |
| Whole-rail interruption, trial 2 | 250 ms after `pwr 0` the bench reported idle RX. After 4 s, the request to head A discarded that byte (`0x00`, `IO`), then timed out. So did head B's. Both were quarantined after guard and settlement. After `pwr 1` the bench reported idle RX at 1.95 ms and 556 ms. The first request, 1.06 s after switch-on, discarded the 15 bytes. Each head's first request then sent its marker and completed, and both quarantines cleared. |
| Captures | One boot: 1100 requests, 1100 terminals, 3 settlements, 3 markers, 46 discarded bytes. `check_capture.py` passed after the correction below. |
| Final state | `consolepwr` is on COM18. By addressed read through the console, head A gives address 2 and head B address 1. Each gives baud 9, polarity 1, threshold 2050, angle 4, uart-unit 0, noise 1 and range 5, matching its as-found snapshot. |

**Checker correction.** Trial 1 first failed `check_capture.py` on head B's next published
generation: 519 where the checker expected 518. The owner's sample generation counts
measurement requests on the binding (`MeasurementCache::buildRead`, documented as "Request
sequence within this binding"), so head B's failed `0x0102` request used up 518. The
checker had assumed the generation moves only when a sample is published. The `bench3`
copy now requires a published generation to exceed the last one and not to exceed the number
of measurement requests started on that binding. The diff is `logs3/check_capture.diff`.
Its self-test passes the legacy and `bench2` traces and rejects all 14 mutations.

**Reading.**
- **S4 with the object removed** (face not inspected). Over five power cycles neither head
  stayed on one short reading. Head B was read only from 55 s after switch-on.
- **M1 on two SEN0592.** Interleaved scheduling kept every sample, setting, health counter
  and quarantine on its own binding.
- **Supply interruption.** The owner sees one only through a failed request. A request
  sent 2 ms after switch-off still succeeded, while head B's, sent 112 ms after it, failed.
  Head A then stayed trusted through a 5 s outage, and its next request needed no marker.
- **Byte timing.** The two instruments disagree for the single bytes.
  - Switch-off byte: the bench adapter saw it 225–250 ms after switch-off, with a UART
    receive error. `rawfw3` timed it once, at 1.57 s. Otherwise `rawfw3` found it unread at
    the next request, by 3.06 s in the afternoon switch checks and by 5.06 s in the S4
    cycles.
  - Power-on `0x00`: the adapter found it buffered 1.95–2.0 ms after switch-on, while
    `rawfw3` delivered it at 18.5 ms. Two of the adapter's three power-on batches carried
    `IO`; the batch left from boot was `OK`. `rawfw3` records no error flags.
  - The string's timing agrees in both.
  - Without the S3 analyser the wire times stay unresolved, so the afternoon's `0x00` and
    switch-off times are delivery times only.

**Head B moved to address 3.** Later that evening the bench owner asked for address 1 to be
freed for a third head, without disconnecting head A. Under the new
[scope decision](#scope-decision-14-december-2026) this was a unicast write on the two-head bus:
- Head A read address 2 and baud 9 first. Address 3 was silent.
- Head B's as-found address 1, baud 9 and range 5 were read, and the change was previewed.
- The change was confirmed once with `maintenance on isolated`. That is the console's only
  write gate, and here it was given on a bus with verified unique addresses.
- The device acknowledged the write, and the console verified address 3.
- Independent reads at 3 gave address 3, baud 9 and 934 mm. Address 1 was silent (9/9
  checks).
- Afterwards all eight of head A's words still matched its as-found snapshot. Head B's eight
  words at address 3 are stored as its new snapshot.

Persistence was not tested separately, because head A had already shown it on the same model
and firmware. The next power cycle of the rail will confirm it. Logs are in `logs4/`.

## 15 December 2026 — three heads, M2, M3 and faster recovery

The bench owner added a third SEN0592, head C, at its factory address 1 on the same RS485
pair and switched 12 V rail. The fixture holds three heads. Builds were `rawfw3`, `bench3`
and `consolepwr`, first with the owner as on 14 December and then with the shortened
recovery timing below. Logs are in `logs5/`. Slots: 0 = head C (1), 1 = head A (2),
2 = head B (3).

| Step | Result |
| --- | --- |
| Inventory | After one rail power cycle, addresses 1, 2 and 3 each returned their own address and baud code 9 in 8 of 8 reads. Address 4 was silent. Head B therefore kept address 3 across a power cycle. Head C's eight setting words equal heads A and B's. The power-up listen held 16 bytes whose printable part was `.13_A21_R4`, consistent with three overlapping boot strings. |
| First M2 window, 11:36–11:40 | 1674 requests including setup, all `OK`. The bench owner was away from the fixture, so nothing was unplugged. |
| Second window | `round 1200` was rejected before any request: `bench3` caps one command at 1000 rounds. |
| M2, 14 December timing, 11:41–11:51 | 3600 requests. Heads A and C: all `OK`. The bench owner pulled head B's A wire briefly, then B, then both. Two outages followed, 11:43:26–11:43:41 and 11:43:43–11:43:58. Each began with a `TIMEOUT`. A 9-byte and an 11-byte marker went unanswered within about 2.1 s, and then requests to head B ended `LINK_LOST` "Endpoint attribution unresolved" with no TX until the 10 s horizon expired. The first request after it succeeded. The brief A-wire pull left no failure, so whether one open wire breaks the link is not established. No byte was discarded and no reply was misattributed. |
| M3 | Heads A and B side by side about 2 cm apart, facing a wall the bench owner placed at about 66 cm (no tape reference). Head C lay face down on the table. 1530 requests, all `OK`. Details below. |
| Owner timing | The bench owner judged about 14 s of recovery too slow and asked for standard timing in the style of FieldCore-node. The late-reply guard became `RETIRED_GUARD_US` (20 ms) plus the reply time and one closure, instead of the whole device maximum again. `LATE_REPLY_HORIZON_US` became 1 s instead of 10 s. A later review added that a request ending before the device maximum has passed after its TX drain (cancel, reset, short deadline) keeps the guard until it has. A timeout that has waited out the device maximum is unchanged by that. [Modbus notes](../reference/protocol/Modbus_RTU_notes.md#receiving-a-reply-on-a-shared-bus) |
| M2, shortened timing, 12:52–13:01 | 3018 requests including setup. The bench owner unplugged head C's leads in two passes of A, B, then both. In the first pass the B step pulled both. Six outages lasted 6.2, 11.2, 8.8, 4.4, 6.2 and 7.8 s from first failure to first success. During them every request to head C was transmitted: 18 timeouts and 51 unanswered markers. Six markers succeeded, one per recovery, so head C returned within one polling round of reconnection. Heads A and B were `OK` in 1006 of 1006 requests each. Outside the outages a peer's median read interval was 355 ms (90th percentile 1.3 s). During them it was 407 ms, at most 1.4 s. Apart from boot, no byte was discarded. |
| Checks | `check_capture.py` passed both board sessions: 6804 requests with 6804 terminals, then 3018 with 3018. |
| Final state | `consolepwr` with the shortened timing, heads powered, console smoke 4/4 at addresses 1, 2 and 3. After the early-end guard fix, `consolepwr` was rebuilt from `e473d85` and flashed. Console select and smoke passed 4/4 again at addresses 1, 2 and 3 (`logs5/console-e473d85.jsonl`). |

M3 readings:
- **Alone.** Head A read 651–655 mm real-time, 651–659 mm processed and 3743–3766 µs echo.
  Head B read 661–662 mm, 662 mm and 3806 µs.
- **Back to back.** Sequences ran head C, A, B at 0, 150, 300 and 1000 ms TX-start
  intervals, and head B, A, C at 0 ms. Head B stayed within 658–662 mm. Head A read 658–662 mm
  in 32 of 60 reads at 0 ms, 22 of 60 at 150 ms, 1 of 60 at 300 ms and 5 of 30 at 1000 ms,
  each time after head C. It never did so after head B, or in 120 solo reads. The bench owner
  was at the fixture, and head C's readings moved between 29 and 70 mm, so the scene was not
  static. A shift at a 1000 ms interval is unlikely to be acoustic, so its cause stays open.
- **Face down.** Head C read 29–70 mm real-time, 32–70 mm processed and 166–184 µs echo.
  All replies were `Usable`, with no `0xFFFD` or `0xFFFE`. A blocked face reads as a short
  distance, not as no target.
- **Reference.** Both wall readings lie within about 1 cm of the bench owner's estimate.
  Without a tape reference this is not an S1 result.

## Scope decision, 14 December 2026

The bench owner asked to test what is necessary and to skip tests that others essentially
cover. An observation made with two heads is not repeated with three or four unless a new
mechanism appears. The fixture holds three SEN0592 heads, and no SEN0591 is available. F3
closed on 15 December 2026 under this decision.
[Archived F3 prompt](https://github.com/janhavelka/SEN059x/blob/3955201ff6a51e2bba9b78520546e1e291072500/docs/prompts/followup/F3-shared-bus-bench.md)

| Row | Decision | Outcome |
| --- | --- | --- |
| M1 | Closed on two heads. More heads exercise the same owner code, and native tests cover four bindings. | Two heads on 14 December, three on 15 December. |
| M2 | One data-pair unplug. No supply trial: the whole-rail interruptions covered recovery after a power loss. | Done on 15 December with three heads, before and after the recovery timing change. |
| M3 | One controlled run: heads side by side at one measured flat target, each head's baseline, then back-to-back interleaving. No four-head run. | One run on 15 December. The scene was not static, and a small shift on one head stays unattributed. |
| M4 | Not planned. Placement is installation-specific, so applications validate their own geometry. | Not run. |
| S1 | Optional: a flat target at tape-measured distances with a stated uncertainty. | Not run. Two heads read within about 1 cm of an estimated 66 cm. |
| S2 | Optional. `0xFFFD` was seen on raw reads on 11 December, and native decoder tests cover the console's `NoTarget` mapping. | Not run through the console. A face-down head read 29–70 mm. |
| S3 | Not planned without an analyser. | The wire times of the power-up and switch-off bytes stay open. |
| S4 | Closed on 14 December. | No recurrence with the object removed. |

Power-up bytes from a head can corrupt a peer's exchange, which the owner handles as an
ordinary failure. That is recorded as an installation risk. Addressing may use a unicast
write on the shared bus when every head on the bus has a verified unique address and the
target address is silent. A head at an unknown or duplicated address is still commissioned
alone.

## Physical rows

M1, M2 and S4 have multi-head SEN0592 results, and M3 has one run with an uncontrolled scene.
S2 is partial. M4, S1 and S3 are **Blocked and untested**. The multidrop rows have no SEN0591
observation. S1–S4 concern SEN0592 only. The
[scope decision](#scope-decision-14-december-2026) leaves S1 and
S2 optional and plans no M4, S3 or four-head runs.

| Row | Missing evidence and conditions for a result |
| --- | --- |
| M1 | **Observed on two and three SEN0592; inventory incomplete.** On 14 December evening ([record](#evening-two-heads-on-one-bus-m1-and-whole-rail-interruptions)) two retained bindings on one owner gave 1100 requests with 1100 terminals. Every sample, setting, health counter and quarantine stayed on its own binding, and the scheduler issued the peer's next request after each settlement. With the whole rail switched, no powered peer was served during a settlement. On 15 December ([15 December record](#15-december-2026--three-heads-m2-m3-and-faster-recovery)) three retained bindings ran 9822 requests through M2 and M3 with the same checks passing. Still missing: termination, topology and cable lengths, the supply measured at each head, head B alone on the bus, and any SEN0591 head. |
| M2 | **Observed: data pair, three heads; supply trial not planned.** On 15 December ([15 December record](#15-december-2026--three-heads-m2-m3-and-faster-recovery)) one head's leads were pulled while two peers on the same pair kept polling. With the 14 December timing, head B's two outages each began with a timeout and two unanswered markers, then zero TX until the 10 s horizon, about 15 s in all. With the shortened timing, head C's six outages ended within one polling round of reconnection, each by a marker. The peers answered every request, no byte was discarded and no reply was misattributed. A brief single-wire pull showed no failure, so a single open wire is not characterized. The power-up bytes of a head rejoining a live bus were not captured, because only the shared rail switches. SEN0591 recovery remains unqualified without [ordering evidence](bench-sen0591.md#sen0591-observations). |
| M3 | **One run, scene not controlled; no cross-talk interval established.** On 15 December ([15 December record](#15-december-2026--three-heads-m2-m3-and-faster-recovery)) heads A and B sat about 2 cm apart, facing a wall at about 66 cm, and head C lay face down. Head B read 661–662 mm alone and 658–662 mm in every sequence. Head A read 651–655 mm alone and 658–662 mm in part of the sequences in which head C ranged just before it: 32 of 60 reads at 0 ms, 22 of 60 at 150 ms, 1 of 60 at 300 ms and 5 of 30 at 1000 ms. It never did so after head B. The bench owner was at the fixture and head C's readings moved, so the shift is not attributed. Four heads are not planned. |
| M4 | Four heads, baseline, measured target geometry and emitter placements varied independently of schedule. No placement result. |
| S1 | No calibrated flat-target positions or reference uncertainty across 30–5000 mm. Compare processed and real-time distributions separately. Report signed error in mm against the measured reference. On 15 December ([15 December record](#15-december-2026--three-heads-m2-m3-and-faster-recovery)) two heads read within about 1 cm of a wall the bench owner estimated at 66 cm, without a tape reference. DFRobot gives `1 + S × 0.3%` cm without defining S. State any interpretation and keep reference uncertainty separate. [Source limits](../reference/hardware.md#measurement-limits) |
| S2 | **Control passed, no-target untested.** On 15 December a head lying face down on the table read 29–70 mm with no status word, so a blocked face is not reported as no target. The in-range control passed on 14 December (above). The afternoon retry read 32 mm at level 1 while, as the bench owner later reported, an object faced the sensor (distance not recorded). Still missing is a no-target capture with no object inside 0.5 m. Its range write needs the head alone on the bus, so the other heads must be disconnected first. Keep all three raw words and console qualities for `0x0100`, `0x0101` and `0x010A`. Restore and verify `0x021F` by addressed read. |
| S3 | No analyser or known sample rate. Correlate TX start, drain, DE release, first and last reply bytes, frame end and owner deadline at the actual baud. |
| S4 | **No recurrence with the object removed; supply unmeasured.** The afternoon's 32–33 mm in 5 of 5 cycles came while an object faced the sensor, as the bench owner reported. In the evening ([record](#evening-two-heads-on-one-bus-m1-and-whole-rail-interruptions)) the owner removed the object and five cycles were run on two heads. Each head got 60 real-time and 60 processed reads per cycle. No head-cycle stayed on one word over its first 60 real-time reads or read a short distance, and none of the 1650 replies was a status word. Head B was read from 55 s after switch-on. Nobody inspected the face, measured the supply at the heads or recorded the scene. |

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
