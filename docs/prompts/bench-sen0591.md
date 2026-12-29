# F2 — SEN0591 bench record, 12 December 2026

[F2 procedure and acceptance](followup/F2-sen0591-bench-parity.md) · [Ledger and F1 prerequisite](PROGRESS.md#physical-evidence)

## Fixture gate

**Offline preflight only.** The checkout, run handoff and bench archive supplied no
record identifying a marked SEN0591 on an isolated, single-master bus. Available
COM names cannot establish the board, sensor, wiring or endpoint. No measurement
at the sensor confirms a supply within 3.3–12 V. The board and port assignment,
transceiver, DE and /RE wiring, local echo, termination, target geometry, reference
distance and analyser availability are all unverified. There is no operator record
covering a unit, changes, destinations, endpoints, test words and rollbacks, or
separate vendor-send and power-cycle permissions.

No serial open, flash, bus traffic or power cycle took place. There is no SEN0591
capture, smoke result, as-found snapshot or verified final state. The documented
default of address 1 at 115200 baud 8N1 is only a candidate. Restoration and safe
stop were never entered. Start with the [read-only smoke test](followup/F2-sen0591-bench-parity.md#work)
after verifying the fixture. The eight addressed settings and four measurements
must then be captured at the actual endpoint before any commissioning.

The [14 December tool review](PROGRESS.md#f2--sen0591-bench-parity) and
[baud trials](../reference/measurement-and-configuration.md#configuration-on-the-rs485-models)
postdate this preflight. Those trials used a SEN0592. The SEN0591 rows below
are still open.

## Offline evidence

Base `bfa9c3bee579de59d1b7416ba83a9fa21c203d82`, clean main. Evidence directory
`C:/esp/build/sen059x-loop/f2-20261212-081008/`. The immutable SEN0592 archive
is its sibling `hil-20261211/`. Line numbers below are one-based in that archive.
`archive.sha256` covers all eight original files. The two inputs in the compile-only
`rawfw/` copy match byte for byte. No archived host scripts were copied or run. Any live
campaign needs new, reviewed copies and their diffs.

The three ESP32-S3 builds used PlatformIO Core 6.2.0 in a local virtual environment
(the managed wrapper supplied 6.1.19), Espressif 32 8.0.0, Arduino 3.3.12 and
IDF 5.5.5. Each used `python -m platformio run --project-dir <dir> -e <env>`
with native USB, TX16, DE17 and RX18. Full binary hashes are in `firmware.sha256`.

| Project | Environment | SHA-256 prefix | RS485 at startup |
| --- | --- | --- | --- |
| `examples/01_basic_bringup_cli` | `sen059x-cli-usb-rs485` | `7dfea342fb71` | Idle. Model selection is local. |
| Repository root | `sen059x-probe-usb-rs485` | `a2607aacb542` | Automatic FC03 at address 1, 115200, register `0x0101` after 1.2 s, with 500 ms between attempts. |
| External `rawfw/` | `raw` | `e19df8e5cd53` | Idle at 115200 until commanded. |

| Check on the base | Result |
| --- | --- |
| Python 3.12.10, `python -m unittest discover -s test -v` | 86 passed. |
| `python examples/python/sen059x_probe.py --self-test`, `python scripts/fetch_originals.py --verify`, `python scripts/generate_version.py check` | Passed, 30/30 snapshots and synchronized versions. |
| `python test/native/run_fault_campaign.py --build-dir <evidence>/host` | 1,758 simulated cases in 534 transcripts across three profiles and both SKUs. |
| External `python <evidence>/check.py` from the checkout | Checked archive and copy hashes, historical frames below and all nine SEN0591 smoke request bytes against the [live command fixtures](../../test/native/test_human_live.cpp) in each simulated profile. A corrupted CRC failed and [example 2](../reference/protocol/modbus_vectors.csv) decoded to 751 mm. |

### Transmit and timing limits

- In `hil.py`, even `phase_ident` reaches a live diagnosis. Measurement, watch,
  configuration, block and final phases read the bus. The negative phase can write.
  Settings, address, baud, vendor and persistence phases can change the unit.
  Opening the port can reset the board. The script scans endpoints and assumes
  pre-F1 recovery.
- In `hil2.py`, `select` is local with a reattach. `absent`, `mismatch` and
  `final` initiate reads. `baud`, `vendor` and `notarget` can write. Both campaigns
  grant maintenance internally and assume COM18, fixed endpoints and SEN0592
  words. Neither supplies authorization or a SEN0591 restore target.
  A failed check in `hil2.py` lines 56–59 only logs the result. In
  `hil2.jsonl` lines 292–297 cleanup timed out after the vendor threshold send,
  the addressed read returned 800, and the script granted another write and sent a vendor
  address change. F2 requires a safe stop even if a later read finds the change.
- `raw.py` opens the default port with reset risk, uses an old log path and
  immediately executes its command list after startup. Keep each trial in one
  invocation. `baud` and `tmo` are local. `x` and `xr` send one frame, `x2` sends
  two and `bc` writes baud and can probe repeatedly. Its clock starts after the
  ACK closure wait, so it cannot establish the required single-probe offsets.
  In `raw.py` lines 19–28 the loop advances after a timeout. In
  `rawfw/src/main.cpp` lines 95–110, `bc` switches host rate and probes even
  when the ACK is missing. Lines 39 and 125 ignore the UART write count.
- **Do not run these tools unchanged.** In reviewed copies, check the accepted
  byte count for each TX. Stop further mutations on a partial TX, missing ACK,
  failed intended-endpoint read or failed restoration. Follow the
  [F2 safe stop](followup/F2-sen0591-bench-parity.md#work) for recovery,
  including any unexpected endpoint after power-up.
- For O5, set and record a bounded `tmo` in the same invocation as `x` or `xr`.
  The raw firmware defaults to 300 ms. DFRobot table 1 gives
  [190–750 ms for SEN0591 `0x0100`](../reference/protocol/registers.csv).
  Budget for the measurements in the block, serial time and frame closure.
  A premature timeout can leave a late reply for the next request. On SEN0592,
  `raw.log` line 23 set 900 ms and lines 38 and 40 show first bytes at about
  643 and 631 ms. SEN0591 block latency remains unknown.
- The raw MCU uses `micros()` in 1 µs units. Single-frame first/last times measure
  UART driver delivery relative to TX drain and DE release. Overlap bursts print
  whole milliseconds relative to A's drain and can combine replies. Host JSONL
  timestamps are rounded to milliseconds. Verify receiver disable during TX and
  echo behaviour before attributing a delayed, CRC-valid ACK to the sensor.
  Wire timing requires an analyser. No wire resolution was established here.

## SEN0591 observations

Every physical row below is untested. **Blocked** refers to the fixture gate above.
**Not authorized** applies to all changes, vendor sends and power cycles.
There were zero trials, including controls. No silence, exception, timing bound
or sensor failure can be inferred.

| ID | Open evidence and disposition |
| --- | --- |
| O1 | Level 1 change not authorized. No out-of-range and in-range control pairs for `0x0100`, `0x0101`, `0x010A`. Both `0xFFFD` and `0xFFFE` remain unobserved. |
| O2 | Baud changes not authorized. All rates and offsets below remain open. |
| O3 | Vendor FC03 responder and delay blocked. Vendor FC06 not authorized. |
| O4 | Blocked for absent address and host-baud mismatch followed by recovery, and for `0x0103`×1, count zero, FC01, FC04, FC2B and bad CRC with good reads on both sides and bounded listening. |
| O5 | Blocked for `0x0200`×2, `0x0205`×2, `0x0208`×2, `0x021A`×6, `0x0100`×2, ×3 and ×11, and `0x0101`×2. No before/after singleton comparisons. |
| O6 | Host-only reattach blocked without an identified running board. Boot ID and selected model retention untested. |
| O7 | As-found reads blocked. Persistence and restoration trials not authorized. |
| O8 | Blocked for repeated measurements and setting read times at the as-found level. Changes for levels 1–4 and write ACK timing not authorized. |
| O9 | Conditional observation blocked. No power-up series or evidence about a constant 41 mm reading. |
| O10 | Blocked for overlaps during processed and real-time reads (5–600 ms), a setting read (2–3 ms) and after an absent request (20 ms). Setting-write overlap not authorized. |

**Marker recovery is unqualified on SEN0591.** There are no paired requests
and timestamped replies from this fixture to reconstruct. The SEN0592 archive
cannot establish ordering here. Refer ordering to design review before relying
on the marker. No change to owner timing or decoding is supported.

## Commissioning and previous bench evidence

The write rows cover O2, O3 and O7. For SEN0591, “not authorized” means
untested, including any restoration write. For the one
SEN0592 in [stages 28 and 29](PROGRESS.md#physical-evidence), H denotes
`hil.jsonl`, F denotes `hil2.jsonl` and R denotes `raw.log`. H and F are console
records. R contains raw frames. An open cell has no supporting capture here.

| Stage | Key or observation | Path | SEN0591 | SEN0592 evidence |
| --- | --- | --- | --- | --- |
| 28 | O8 measurements | FC03 | Blocked | H84, 102, 130, 173 record 60/15/25/40 real-time, processed, temperature and echo reads. H207–208 gives a median 5.749 µs/mm. |
| 28 | O7 settings | FC03 | Blocked | All eight words, H237–244 |
| 28 | O1 level 1 | FC03 | Blocked | H558–580 includes raw 65533 on real-time and echo. |
| 28 | O5 blocks | FC03 | Blocked | R25–42 includes configuration blocks and `0x0100`×3 and ×11. |
| 28 | O9 constant reading | FC03 | Blocked | H1158–1247 records 41 mm and 235 µs. Cause open. |
| 29 | address | addressed | not authorized | 1 → 5 → 248 → 1, H808–811, 850–853, 868–871 |
| 29 | baud | addressed | not authorized | H901–995 lost verification at all eight rates. F240–283 verified all eight, ending at 115200. |
| 29 | polarity | addressed | not authorized | 0 → 1, H522–530 |
| 29 | threshold | addressed | not authorized | 30, 5000, 750 → 2050 mm, H502–520 |
| 29 | angle | addressed | not authorized | 1, 2, 3 → 4, H663–714 |
| 29 | uart-unit | addressed | not authorized | 1 → 0, H532–551. H536–540 report RS485 real-time distances in mm with word 1. |
| 29 | noise | addressed | not authorized | 2, 3, 4, 5 → 1, H716–783 |
| 29 | range | addressed | not authorized | 1, 2, 3, 4 → 5, H558–661 |
| 29 | address | vendor `0xFF` | not authorized | R13–16, 5 → 1. F335–339, 1 → 5 |
| 29 | baud | vendor `0xFF` | not authorized | Open |
| 29 | polarity | vendor `0xFF` | not authorized | Open |
| 29 | threshold | vendor `0xFF` | not authorized | R9–12 and F330–333, 800 mm |
| 29 | angle | vendor `0xFF` | not authorized | Open |
| 29 | uart-unit | vendor `0xFF` | not authorized | Open |
| 29 | noise | vendor `0xFF` | not authorized | Open |
| 29 | range | vendor `0xFF` | not authorized | Open |

- **Addresses.** SEN0591 standard addresses 1–247 and, under `profile dfrobot-isolated`,
  248, 249, 250, 251, 252, 253 and 254 are untested on both write paths, not authorized. SEN0592
  249–254 remain open. H824 and H830 were refused before the later successful
  addressed changes. No physical switch or UART output is established by reads.
- **Baud.** SEN0591 codes 2–9 (4800, 9600, 14400, 19200, 38400, 57600, 76800
  and 115200 baud) are each untested on both paths, not authorized. No console
  readback after 100 ms and no ACK origin, rate or single-probe trials at 2, 10,
  20, 30 or 50 ms.
- **SEN0592 baud evidence.** In H901–995 all eight writes received an ACK,
  but immediate readback timed out (`LINK_LOST`). The script rediscovered
  each endpoint by reading the address. The F1 console verified the baud
  word at each new rate after its 100 ms holdoff (F240–283).
  The archived `bc` clock starts after the closure wait and reports whole
  milliseconds before probe TX. At 9600 the displayed 2, 10 and 20 ms probes
  went unanswered (R89, 97, 105). At 4800 and 14400 the missed probes show
  15 ms (R129, 145). All three answered at displayed 30 ms (R113, 137, 153).
  R161, 177, 193 and 209 show replies to probes at displayed 15 ms for
  19200–76800, and R221 shows 0 ms for 115200. These samples cannot establish
  the stage 29 estimate of readiness under 15 ms from the ACK's last byte.
- **Vendor readback.** SEN0592 R9–16 shows vendor replies from 5 and separate
  addressed reads. At F292 and F297 the console recorded a successful send
  and eight device-origin bytes with a valid CRC each time. Cleanup timed out
  at 56 ms, so the console reported no responder. At F330 and F335 it identified
  responder 1 from identical frames. Separate addressed reads confirmed
  threshold 800 mm (F294, F332) and address 5 (F300, F338) in both runs.
- **Persistence.** In table order, SEN0592 R249–284 shows changes and reads
  of 5, 3, 0, 1234, 2, 1, 3, 4.
  R299–332 shows restoration and reads of 1, 9, 1, 2050, 4, 0, 1, 5, matching
  H237–244 and F373–380. The original session reported persistence. R lacks a
  marked power-cycle boundary and a distinct second complete changed-state
  snapshot, so independent per-key pre/post-cycle comparison remains open.
- **Stage 28 limits.** The SEN0592 timing ranges in the ledger span two series.
  H84 and H102 give 109–121 ms real-time and 612–643 ms processed. H1158 and
  H1176 give 110–122 and 629–659 ms during the constant reading. Measured
  reference distance and uncertainty, subzero encoding and wire timing remain open.
- **Ordering cross-check, SEN0592 only.** R335–354 shows five 7-byte replies
  to A alone. R355–358 shows A then B (7 and 9 bytes) in one burst at 115 ms.
  R359–364 records no burst during either settings overlap. R365–368 shows
  B alone at 27 ms after A to address 7. In R369–372 both requests expect
  7-byte replies, so the single burst at 107 ms cannot identify its request
  by length. Use distinct reply lengths for every SEN0591 pair.
