# F2 — Repeat the bench findings on a SEN0591

This follow-up stage sits outside the numbered sequence and does not change it. It repeats
the SEN0592 bench observations on one marked SEN0591 on an isolated bench. It uses the
console firmware and host tools from `bench-remediation` and the archived raw-frame tools.
Every configuration change needs the owner's authorization. Record its own entry in
[PROGRESS](../PROGRESS.md).

## Start

Follow [COMMON](../COMMON.md) and [PROGRESS](../PROGRESS.md). Record the tested base and
the in-scope edits, and preserve unrelated edits. The lead follows the repository's
[Git workflow](../../../AGENTS.md#git-workflow). Git permission does not authorize bench operations.

The prerequisite is the F1 corrective revision and a passing CI run on that exact commit,
both recorded in the `bench-remediation` entry in PROGRESS with the changed entry points and
the tests that cover them. Rerun the native and Python suites from
[verification](../../verification.md) on the current revision. Without the recorded revision
and CI run, only the read-only preflight in Work item 1 may proceed.

Confirm the SKU marking, a supply within 3.3–12 V (24 V exceeds the SEN0591 rating) and the
transceiver wiring. Take the current endpoint from the installation record or a read at the
documented default (address 1, 115200 baud). Own the SEN0591 observation report, the unit's
addressed state through restoration or a recorded safe stop, and any software change that
Work item 9 allows. F2 does not reopen earlier handoffs. If a software change alters
behaviour that an earlier handoff recorded, record the prior result, the corrective revision
and the reruns.

## Inputs

Consume `bench-remediation`. Produce `bench-sen0591`.

**Authorization record.** Before any write, obtain a written record from the authorized
operator. It names the identified, physically isolated unit and the operator. It lists each
permitted key, destination (addressed or vendor `0xFF`), old and new endpoint and test word,
and the rollback for each change. Vendor sends and power cycles need separate permissions. A
row that the record does not cover stays untested with the reason "not authorized". A script
never supplies this authority.

**Legal SEN0591 test words** ([register map](../../reference/protocol/registers.csv)):
address 1–247 (248–254 only under `profile dfrobot-isolated`), baud codes 2–9, polarity
0–1, threshold 30–3000 mm, angle 1–4, uart-unit 0–1, noise 1–5 and range 1–4. DFRobot gives
defaults for address 1, baud code 9, polarity 1, angle 4, noise 1 and range 4, and none for
threshold or uart-unit. Do not reuse the SEN0592 test words threshold 5000 or range 5.

**Tools.** Keep exactly one bus master on the wire. Flash one firmware at a time and
disconnect any USB–RS485 adapter from the wire.

- Console firmware: env `sen059x-cli-usb-rs485` in the
  [console PlatformIO file](../../../examples/01_basic_bringup_cli/platformio.ini) (TX16,
  DE17, RX18, native USB console). Commands are in the
  [operator reference](../../operator-cli.md) and the [CLI contract](../../cli-contract.md).
- Read-only probe firmware: env `sen059x-probe-usb-rs485` in the root
  [PlatformIO file](../../../platformio.ini).
- Archive outside the library in `C:/esp/build/sen059x-loop/hil-20261211/`: `hil.py`
  (pre-F1 console campaign), `hil2.py` (F1 rerun with phases `select`, `absent`, `mismatch`,
  `baud`, `vendor`, `notarget` and `final`), `raw.py` (host driver) and `rawfw/` (raw-frame
  firmware, env `raw`, with `x`/`xr` single frames, `x2` overlap and `bc` baud commands).
  Keep the archive unchanged. Adapt copies in the run's evidence directory and record their
  diffs. Build and flash each firmware with
  `pio run --project-dir <dir> -e <env> -t upload --upload-port <port>`
  (see the [Windows toolchain setup](../../verification.md#arduino-esp32-s3)).
  Reflash the console after the raw phases.
- Remove SEN0592-only content from the copies before any TX: `MODEL = "SEN0592"`, the
  SEN0592 `FACTORY` words, thresholds 5000 and 2050, range-5 restores and the
  `config set range 5` preview check, the default port `COM18`, and the log path in `raw.py`
  that points into an old scratch directory. `hil.py` also opens the port with DTR and RTS
  asserted, which restarts the board. It scans endpoints with `find_endpoint` and expects
  the pre-F1 retirement. Both campaign scripts grant maintenance inside their write helper.
  `raw.py` restarts the raw firmware at 115200 host baud on every invocation, so keep one
  trial's commands in one invocation. Inspect each script for further fixed addresses, rates
  and words.

**SEN0592 observations to repeat.** One marked SEN0592 on an ESP32-S3 board with tied DE and
/RE, address 1, 115200 baud 8N1, 11 December 2026.
[SEN0592 evidence](../../reference/measurement-and-configuration.md) ·
[Open questions](../../open-questions.md)

| ID | SEN0592 observation | Establish on the SEN0591 | Disposition |
| --- | --- | --- | --- |
| O1 | At range level 1 with a target at about 600 mm, `0x0101` and `0x010A` returned `0xFFFD`. `0x0100` did not. | Words from `0x0100`, `0x0101` and `0x010A` with no echo inside the level and with an in-range control. Any `0xFFFE`. | Run (item 5); needs a range write |
| O2 | Baud ACK at the old rate. On 14 December, after changes from 115200, of single probes 2, 10, 20, 30 and 50 ms after the ACK's driver delivery, the first to answer was 50 ms at 4800, 30 ms at 9600 and 14400, 20 ms at 19200–57600 and 10 ms at 76800. Back to 115200 the unit answered 4/4 at 10 ms. At 2 ms it answered 4/5 from 4800 and 0/21 from faster rates. | ACK origin and rate, the first tested offset that answers at each rate, and console readback after the 100 ms holdoff at each rate. | Run (items 7 and 8); needs baud writes |
| O3 | FC03 to `0xFF` came back from the unicast address. FC06 to `0xFF` was acknowledged about 13 ms after TX from the pre-change unicast address. | Responder address and delay for each. | FC03 run (item 6). FC06 conditional on vendor-send permission (item 7) |
| O4 | No exception frame. Undocumented register, count 0, FC01, FC04, FC2B and a bad CRC produced silence. | Reply or bounded silence for each probe. Console recovery after an absent address and a host-baud mismatch. | Run (items 5 and 6) |
| O5 | FC03 blocks starting in `0x0200`–`0x021F` returned the requested register only in the first word. `0x0100`×3 and ×11 were coherent. | Each block word compared with singleton reads. | Run (item 6) |
| O6 | Pyserial's default open restarted the board. On that board the F1 opener retained the boot ID and model. | Host-side and independent of the SKU. One reattach check. | Host-only (item 5) |
| O7 | The session reported eight retained settings. The [archive](../bench-sen0591.md#commissioning-and-previous-bench-evidence) lacks a full pre/post-cycle comparison. Initial words were address 1, baud code 9, polarity 1, threshold 2050, angle 4, uart-unit 0, noise 1, range 5. | As-found words, and persistence of each authorized change. | As-found run (item 2). Persistence conditional on power-cycle permission (item 7). "Factory" only with provenance |
| O8 | Real-time about 19–115 ms and processed about 150–630 ms at levels 1–5. Settings reads 6–7 ms. FC06 ACK about 13 ms at 115200. | Time distributions per register and range level 1–4. | Run at the as-found level (item 5). Other levels conditional on range writes |
| O9 | Once after a power cycle, a constant 41 mm with zero variance over 60 reads, echo 235 µs and a clear face. | Whether it occurs. | Conditional: record only if seen (item 5) |
| O10 | A request 5–600 ms into a measurement was ignored or answered after the first reply. One sent 2–3 ms into a settings read or write suppressed both replies. One sent 20 ms after a request to an absent address was answered. No reordering was identified in ten overlap records. One same-length reply is ambiguous. | Reply order for each case, with both requests and every reply identified. | Run (item 6). Settings-write case conditional on write permission |

Supporting sources: the [Modbus notes](../../reference/protocol/Modbus_RTU_notes.md), the
[hardware guide](../../reference/hardware.md) and the
[operation cases](../../reference/protocol/operations.csv).

## Work

1. **Preflight, no writes.** Record the repository revision and local edits, the firmware
   build identity, the PlatformIO and framework versions, the archive file hashes and copy
   diffs, the board, port, transceiver and its echo behaviour, termination, the supply
   measured at the sensor and the target geometry. Record the timestamp source, its
   resolution and how device origin is shown. The raw firmware stamps UART driver delivery on
   the MCU clock relative to TX drain. With DE and /RE tied, the receiver is off during TX.
   Use a logic analyser where a row needs wire timing. List which phases transmit as soon as
   they start. Run a read-only smoke test first: `model SEN0591`, `config read` of each key
   and one `read realtime`, each answered from the expected endpoint with a legal word. If
   the archive, a firmware build or the timing capability is unavailable, mark the dependent
   rows Blocked and name the missing item.
2. **As-found snapshot.** Read all eight settings and all four measurements by address at
   the current endpoint. This snapshot and endpoint are the restore target. Call them factory
   values only with provenance, such as a sealed new unit. Otherwise label them as-found. If
   a row needs a factory unit and provenance is missing, leave it untested.
3. **Per-change gate.** Before each change, confirm that the authorization record covers it.
   Read the original word by address in this session. Record the requested legal word, the
   old and intended endpoints, the rollback and the stop condition. On the console, preview
   the change, then confirm it once with `maintenance on isolated` and
   `config set <key> <value> confirm`. Run script writes one change at a time after this
   gate. For a raw FC06, the operator approves each frame before it is sent.
4. **Safe stop.** Stop all mutating phases after a missing ACK, a partial TX, a failed read
   at the intended endpoint, an unexpected endpoint after power-up or a failed restoration.
   Keep the TX, drain and RX evidence. Let the wire settle, and wait at least 1 s after a
   power-up. Then make at most two addressed setting reads at each of the old and intended
   candidates. Select the host rate for each candidate and respect the guard, the marker and
   the 100 ms holdoff. Send no blind rewrite, vendor send or automatic reset. Do not select
   or scan a third endpoint, because that abandons both candidates. If one candidate
   verifies, resume only its authorized restoration. If neither does, record the last
   verified state and the current state as unknown, leave restoration blocked and hand the
   unit to the operator. A safe stop is not a passing restoration.
5. **Console measurement rows (O1, O4, O6, O8, O9).** At the as-found settings, read each
   measurement repeatedly and record raw words, decoded values and elapsed times. Record the
   settings read times. With authorized range writes, record real-time and processed times
   at levels 1–4. At level 1, record `0x0100`, `0x0101` and `0x010A` with no target inside
   the level (beyond about 0.6 m) and with an in-range control target. Restore the level.
   Check that a read at an absent address and a read at a mismatched host baud each fail and
   that the next read at the true endpoint succeeds without a reset. Check that reattaching
   the host keeps the boot ID and model. If a constant reading with zero variance appears
   after power-up, record the raw words, echo time, supply, face condition and time since
   power-up.
6. **Raw-frame rows (O3, O4, O5, O10).** With the raw firmware:
   - FC03 to `0xFF`: record the responder address and the delay.
   - Blocks: `0x0200`×2, `0x0205`×2, `0x0208`×2, `0x021A`×6, `0x0100`×2, `0x0100`×3,
     `0x0100`×11 and `0x0101`×2. Compare every block word with singleton reads of the same
     registers taken just before and after.
   - Silence probes: `0x0103`×1, count 0, FC01, FC04, FC2B and a bad CRC. Bracket each with
     known-good addressed reads before and after, and listen to a bounded deadline.
   - Ordering: use `x2` with requests whose replies differ in length, for example a 7-byte
     and a 9-byte reply. Send the second request (a) 5–600 ms into a processed and into a
     real-time read, (b) 2–3 ms into a settings read and, if authorized, into a write of the
     original word, and (c) 20 ms after a request to an absent address. Record both requests
     and every reply with its time and length. Keep overlaps out of the production owner.
     The owner's marker assumes that an old reply never overtakes a newer one. If an older
     reply follows a newer one, or the order cannot be evaluated, do not qualify
     marker-based recovery for this fixture. Record that and escalate for design review.
7. **Commissioning matrix (O2, O3, O7).** Keep one row per key and path: eight addressed
   rows and eight vendor rows. Each authorized row records the original word, the requested
   word, the FC06 bytes, the ACK and its origin or the uncertainty, an independent
   same-register FC03 at the relevant endpoint and the verified restoration. Vendor rows also
   record TX, drain, any RX and the responder address. Only an independent addressed FC03
   establishes the setting. For baud, list all eight rates. Each shows console readback after
   the owner's 100 ms holdoff or the specific untested condition. For address, list 248–254
   under `profile dfrobot-isolated` separately from 1–247 and mark each untested address. For
   polarity, threshold and uart-unit, record register evidence only. The four-wire cable has
   no switch or UART output, and RS485 distances must stay in millimetres after uart-unit 1.
   With power-cycle permission, set the authorized non-default words and confirm each by
   addressed read. Power-cycle, wait at least 1 s, read at the expected endpoint or the
   candidates only, then restore. Record the pre-cycle values, the post-cycle reads and the
   restoration separately. Reconcile the SEN0592 bench rows recorded in PROGRESS for stages
   28 and 29 in the same table. Mark each SEN0592 row without a capture as open, for example
   vendor sends of the six keys other than threshold and address. Do not write to a SEN0592
   here.
8. **Baud readiness timing (O2).** Run a separate authorized raw experiment with one
   controlled transition per trial. Start each trial from a verified rate different from the
   target rate and send one FC06 to `0x0201`. Show that the ACK has device origin by its
   delay after drain with the receiver off, and show its rate by a CRC-valid decode at the
   host rate in use. Time from the ACK's last byte to the actual TX start of exactly one
   probe at the new rate, at offsets of 2, 10, 20, 30 and 50 ms. Record the actual delay, the
   timestamp resolution, the bounded listen deadline, the repetitions and the failures.
   Before the next trial, confirm the endpoint by addressed readback at the new rate at least
   100 ms after the ACK, or apply the safe stop. The archived `bc` command probes repeatedly
   until its maximum and starts its clock after the ACK's closure wait, not at the ACK's last
   byte. Use a copy that sends one probe and prints both times on one clock, or an analyser
   trace. Report the first tested offset that answered, not a dead time or a worst case.
   Record an unmeasurable ACK or a missed offset as such.
9. **Software changes.** Default to evidence and documents only for unit defaults,
   persistence and sampled timings. Change a decoder or an admitted span only on controlled,
   repeatable evidence for that SKU and register. Otherwise keep the raw word and the
   existing behaviour. Owner policy constants such as `BAUD_SWITCH_HOLDOFF_US`,
   `LATE_REPLY_HORIZON_US`, `RETIRED_GUARD_US` and the device allowances in
   [Scheduler.h](../../../examples/common/Scheduler.h) and
   [Scheduler.cpp](../../../examples/common/Scheduler.cpp) apply to both SKUs. The guard
   covers the documented device maximum after the TX drain, then 20 ms. Never shorten that
   coverage on one unit's evidence. Raise a bound only after reproducing the failure through
   the public path, and keep the SEN0592 behaviour and the conservative bounds. An observation that
   invalidates the ordering assumption in item 6 goes to design review, not to a delay
   change. Any change needs native positive and failure cases on both SKUs, the affected
   human, machine and Python checks, the probe self-test, snapshot verification, the
   documentation check (`scripts/check_docs.py`), the three console builds (two Arduino profiles and ESP-IDF 5.5.5), a
   changelog entry under Unreleased and CI on the final revision.
10. **Evidence and documents.** Record the SEN0591 results with fixture, date and evidence
    path in the register map, the measurement and Modbus references and the open questions.
    Keep single-unit results unit-specific. Keep raw logs, tool copies and captures outside
    the library.

## Acceptance

- Every result row records the row and O-ID, SKU and fixture, build and tool revisions,
  settings verified before the trial, target and geometry, the request and its expected
  outcome, TX/drain and timestamped RX or bounded silence, controls, repetitions, the
  observed result, and the capture offset and resolution.
- Every observation O1–O10 has the disposition from the table: run, host-only, conditional
  or untested with its reason. A missing required row makes the entry Partial or Blocked
  with the evidence needed. A filled table alone is not a pass.
- The no-echo row has an in-range control. Block rows list exact start/count pairs and the
  singleton comparison. Silence rows are bracketed by known-good transfers and report "no
  exception in these trials", not "never".
- The ordering trials cover the three cases with both requests and every reply identified.
  The entry states whether marker-based recovery is qualified for this fixture.
- The commissioning matrix covers all eight keys on both paths, all eight rates and
  addresses 248–254, each pass, fail or untested with its reason. Restoration and
  persistence are recorded separately. No change exceeded the authorization record.
- Each baud timing trial records the ACK origin and rate, the actual offset, the resolution
  and the repetitions.
- Addressed reads of all eight words at the as-found endpoint equal the verified as-found
  snapshot, or the entry records a safe stop with the last verified state.
- Any software change meets Work item 9. The native and Python suites and the documentation
  check (`scripts/check_docs.py`) pass on the final revision.

## Delegation and self-audit

Re-read original prompt F2 in full and perform a fresh, independent audit of the completed
work.

Use subagents in parallel to inspect requirements coverage, implementation correctness, edge
cases, tests, scope, and code simplicity. Verify their findings against the actual code and
diff, not the previous summary.

Apply [AUDIT](../AUDIT.md). Have a reviewer compare each SEN0591 row with the raw frames and
challenge any conclusion that rests on a single read. Have another reconstruct the ordering
trials from their timestamps and check every write against the authorization record, the
as-found snapshot and an addressed readback.

Fix every confirmed gap or bug within the original scope. Prefer simple, readable
corrections and remove unnecessary complexity. Repeat the required verification and
continue until the implementation fully satisfies the original prompt.

## Handoff

Record `bench-sen0591` in [PROGRESS](../PROGRESS.md) with the fixture, the authorization
record, tool and firmware revisions, the raw evidence path, per-row results, the marker
qualification decision, the final state or safe stop, software changes and any remaining
open behaviour. The lead commits and syncs verified work and records CI results under
the [repository policy](../../../AGENTS.md#ci-and-local-verification).

Finish with a concise report of the audit findings, fixes made, and final verification
results.
