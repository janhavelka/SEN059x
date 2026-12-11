# F1 — Remediate the SEN0592 bench findings

**Status: implemented and verified on the SEN0592 bench** (rerun `hil2.jsonl`). The F1 entry
in [PROGRESS](../PROGRESS.md) holds the results. This text is kept as the record of the
decisions.

This follow-up stage sits outside the numbered sequence. It applies the first physical
observations to the library, the shared example owner and the host tools. Run it after
32A on `main`. It does not change the numbered manifest or require a replay of unaffected
stages. The checkpoints whose behaviour it supersedes keep their prior results as history.
The F1 ledger entry links the corrective revision and the tests that now cover them. Record
its own entry in [PROGRESS](../PROGRESS.md).

## Start

Follow [COMMON](../COMMON.md) and [PROGRESS](../PROGRESS.md). Commit and sync only when the
user authorizes Git delivery. Otherwise end with local changes and checks. Check the branch,
upstream and local edits. Rerun the native and Python suites from
[verification](../VERIFICATION.md) and record the base revision. Read the bench evidence
listed under Inputs. Own the changes listed under Work and the tests and documents they
invalidate. Leave SEN0591 behaviour unchanged wherever only SEN0592 has been observed. The
one exception is the conservative echo status-word rule in Work item 5.

## Inputs

Consume `delivery-audit`. The physical evidence comes from one marked SEN0592 on an
ESP32-S3 board with a tied DE and /RE transceiver (TX16, DE17, RX18). The sensor was at
address 1 and 115200 baud 8N1 and sat at about 0.4–0.7 m from a person at a bench.
Raw logs, the campaign script and the raw-frame tool are archived outside the library in
`C:/esp/build/sen059x-loop/hil-20261211/` (`hil.jsonl`, `raw.log`, `rawfw/`).

| ID | Observation on the SEN0592 | Behaviour before F1 |
| --- | --- | --- |
| O1 | Real-time distance `0x0101` and echo time `0x010A` return `0xFFFD` when no echo arrives inside the selected range level. Observed at range level 1 with a target at about 600 mm. Processed distance did not return it in that run. | Distance `0xFFFD` is rejected as `OutOfProfile`. Echo `0xFFFD` is published as a fresh, usable 65533 µs. |
| O2 | A baud write is acknowledged at the **old** rate. The device then ignores requests at the new rate for a short time. Single probes at 2, 10 and 20 ms after the ACK failed for 4800, 9600 and 14400; 30 ms succeeded. 19200–76800 answered at 15 ms. A change to 115200 answered within about 5 ms. | `beginVerification()` sends the FC03 at the new rate immediately. Every console baud change ends `LINK_LOST`, "Post-write endpoint unconfirmed", and leaves the bus retired. The change itself takes effect. |
| O3 | FC03 to `0xFF` is answered with the device's own unicast address in byte 0. FC06 to `0xFF` is acknowledged about 13 ms after TX with the **pre-change** unicast address (`05 06 02 00 00 01` after an address change from 5 to 1). | The vendor send finishes 1.75 ms after drain as send-only. The late ACK stays in the FIFO, makes the next reply's origin unqualified (`FRAME_ERROR`), and retires the bus permanently. |
| O4 | Any request that receives no reply leaves the bus retired. The sensor never sends a Modbus exception: undocumented registers, count 0, FC01, FC04, FC2B and a bad CRC all produce silence. | `Scheduler::recover()` settles only on an attributable late reply. Both board adapters return false from `confirmIsolation()`. One read to an absent address, a mismatched host baud or an undocumented register locks the console until the controller restarts. |
| O5 | In a multi-word FC03 that starts in `0x0200`–`0x021F`, only the first word is the requested register. Later words are measurement values or zero (`0x0205`×2 → `[1, 663]`, `0x0200`×2 → `[1, 0]`, `0x021A`×6 → `[1, 562, 559, 260, 0, 0]`). `0x0100`×3 and `0x0100`×11 are coherent: processed, real-time, temperature, zeros, echo. | `readregs 0x0200 2`, `0x0205 2` and `0x0208 2` are admitted and print misleading words. |
| O6 | Pyserial asserts DTR and RTS on open. On the ESP32-S3 USB-Serial-JTAG console this resets the board, changes the boot ID and drops the model selection. Opening with both lines low keeps the running firmware. | `sen059x_console.py` and `sen059x_live.py` reset the board on every invocation. |
| O7 | All eight settings survived a power cycle (address 5, 9600, polarity 0, threshold 1234, angle 2, uart-unit 1, noise 3, range 4). Factory values on this unit: address 1, baud code 9, polarity 1, **threshold 2050**, angle 4, uart-unit 0, noise 1, range 5. | Documents leave persistence and the factory threshold open. |
| O8 | The range level sets the measurement time. Real-time reads took about 19, 70, 86, 96 and 115 ms at levels 1–5. Processed reads took about 150, 425, 495, 540 and 630 ms. Temperature and echo take the full ~110 ms cycle at level 5. Reads of settings reply in about 6–7 ms. FC06 acknowledgements arrive after about 13 ms at 115200. | Deadlines use the manufacturer maxima, which remain valid. No code change is required. |
| O10 | With a second request sent 5–600 ms into a processed or real-time read, the sensor ignored it or answered it after the first reply. A request sent 2–3 ms into a settings read or write suppressed both replies. A request sent 20 ms after one to an absent address was answered normally. | The owner sends one request at a time; nothing relies on ordering yet. |
| O9 | Once after the power cycle the unit reported a constant 41 mm (zero variance over 60 reads, echo 235 µs) with a clear face. It cleared when the sensor was moved. | Record only. Cause unknown. |

Public sources checked on 11 December 2026:

- DFRobot documents `0xFFFD` as "no object detected" and `0xFFFE` as co-frequency
  interference for registers `0x0100`, `0x0101` and `0x010A` on the related SEN0754, which
  uses the same register map. [SEN0754 wiki](https://wiki.dfrobot.com/sen0754/docs/24696).
  A DYP-A22 V1.0 Chinese specification (the probable OEM part of the SEN0591; third-party
  copy, provenance unverified) carries the same note. The DYP A21/A22 English datasheets
  mention only `0xFFFE`. Neither SEN0591 nor SEN0592 page lists a sentinel.
- No source documents the baud-change dead time, the `0xFF` reply behaviour, configuration
  block reads, exception frames or persistence of the Modbus registers. DFRobot says a baud
  change takes effect immediately. A third-party SEN0591 driver (GulliLuft) waits 50 ms
  before talking at a new rate and notes that 4800 baud needs it.
- DFRobot's SEN0754 sample reads `0x0101` with count 2, so a measurement block is a
  vendor-demonstrated pattern.
- The DYP datasheets state that the module enters a low-power state after 5 s without an
  instruction and that waking adds 12 ms in UART-controlled mode. This is untested on RS485.

Supporting sources: the [register map](../../reference/protocol/registers.csv), the
[Modbus notes](../../reference/protocol/Modbus_RTU_notes.md), the
[open questions](../../open-questions.md) and the sibling owners' recovery designs in
MotorControl-RS (`docs/bus_owner.md`, `RtuBusOwner.cpp` recovery guard) and MotorControl-CAN
(`docs/canopen_services.md`, automatic marker resync). FieldCore-node discards RX before
each transmit and never retires its bus on a silent timeout.

## Work

Design decisions follow the independent review recorded in the F1 ledger entry
(`aud-20261211-135228-32a0aa`). Additional bench evidence (O10) supports ordered replies:
on the SEN0592 a request sent while a measurement is ranging is either dropped or answered
after the earlier reply; no older reply followed a newer one in ten overlap probes. A request
sent 2–3 ms after a settings read or write suppressed both replies.

1. **Settle a retired wire and restore attribution with a marker (O4).** Keep the stage-11
   rule that an old reply must not publish as a later result. Separate wire availability
   from endpoint attribution and from configuration trust. The rule holds under two stated
   assumptions. First, an old reply never overtakes a successful marker: no older reply
   arrives after the marker's reply (O10). Second, no attributable late traffic arrives
   more than `LATE_REPLY_HORIZON_US` = 10 s after the failed request's settlement (item 9).
   Residual case: an old reply with the same shape as the next request that arrives after a
   successful marker, or after the horizon, publishes as that request's result. Both
   contradict an assumption, and the owner cannot detect them because an FC03 reply omits
   the register.
   - *Retirement.* A transmitted request that ends without an attributable reply or exception
     retires the wire as now. Record the retired endpoint (address and baud) and the
     retirement time: the later of the terminal time and the physical drain/DE release.
   - *Guard.* Keep the wire reserved until the guard ends: the retirement time plus the
     documented device maximum for the retired register (750 ms processed, 140 ms other
     measurements, the 50 ms owner allowance for settings and writes), the reply
     serialization time and one closure. Use saturating arithmetic. This is owner policy,
     not an attribution bound. During the guard a complete, device-origin, CRC-valid reply of
     the exact length under the sole old context settles the wire at once. It publishes
     nothing and leaves no quarantine, so no marker follows. Discard and count any other
     bytes.
   - *Wire settlement.* After the guard, settle the wire once TX has drained, DE is in
     receive, the RX FIFO is empty and one RTU closure of silence has passed. Detect quiet
     with the existing `read()` evidence (item 9). Schedule service wakes for the guard end
     and quiet checks. A failed hardware drain stays unavailable until drained.
   - *Endpoint quarantine.* A settled wire that never received an attributable reply leaves
     the retired endpoint quarantined. Requests to other endpoints proceed. Before the next
     request to a quarantined endpoint, the owner sends one marker: FC03 `0x0101` with count
     2 (real-time plus temperature, the frame of DFRobot's SEN0754 sample; one ranging
     cycle, 9-byte reply). If a 9-byte reply may still arrive late, it uses `0x0102`×1
     (7-byte reply) or `0x0100`×3 (11-byte reply), so the marker's reply length always
     differs from every reply still at risk. The configuration pairs are not used because
     the SEN0592 answers them with misleading words (O5). Only a closed, device-origin,
     CRC-valid reply of the selected marker's exact length from the same address clears the
     quarantine. A write's verification FC03 at a quarantined intended endpoint waits for
     the same marker. The marker never updates caches, settings, health successes or
     endpoint trust. A marker timeout, exception, frame error or reply whose length differs
     from the selected marker's keeps the quarantine, retires the wire under the same guard
     and ends the waiting operation with a distinct `LINK_LOST` "Endpoint attribution
     unresolved" result. A request that never transmitted ends with zero TX of its own. A
     write whose verification marker fails keeps its FC06 attempt, ACK evidence and
     uncertain candidate endpoint. It sends no verification FC03 and reports no observed
     value. Budget the marker into reads and writes admitted for a quarantined endpoint
     (`attributionBudgetUs()`).
   - *Trust.* Settlement, guard expiry, the marker and endpoint selection never confirm a
     setting or promote endpoint trust. A lost address/baud ACK keeps both candidates and
     the measurement block; only an explicit addressed `config read` resolves it.
   - *Operator paths.* `recover` reports the guard end, quiet state and quarantined endpoint.
     `recoverIsolated()` keeps its immediate path and clears the quarantine.
2. **Idle line before every transmission (O3, O4).** Dispatch a request only when `read()`
   shows an empty FIFO and one closure of silence at the request's baud (item 9). While
   settled, discard and count unsolicited bytes in bounded steps and never attribute them.
   Waiting counts as queue time and consumes the request's own deadline. A request whose
   deadline passes first ends with queue expiry and zero TX.
3. **Baud-change holdoff (O2).** After a qualified ACK of an addressed write that changes the
   rate, enter a nonblocking owner phase that holds the wire with DE in receive for
   `BAUD_SWITCH_HOLDOFF_US` = 100 ms before the verification FC03 at the new rate. Budget the
   holdoff for rate changes only. Its expiry does not skip the marker or the pre-send quiet
   line. Address and same-rate writes skip only the holdoff. Cancel, reset or rebind during
   the holdoff ends the operation once with the ACK evidence, no readback and the endpoint
   left uncertain.
4. **Listen after a vendor send (O3).** Keep the vendor `0xFF` FC06 an isolated, unverified
   send. After drain, listen for a reply window of 50 ms plus the 8-byte reply serialization,
   then require one closure of silence. The console budgets the window, two closures and
   5 ms for a vendor send (bench-found regression, see the F1 ledger entry).
   Qualify a reply only as one closed, gap-free, device-origin, CRC-valid 8-byte FC06 echo of
   the sent register and value from a unicast address. Report it with additive diagnostics
   `vendorReply` (boolean) and `responderAddress` (number or null). Keep `acknowledged=false`,
   `ackOrigin`, `verified=false`, `effectUncertain=true`, health and endpoint trust
   unchanged. Traffic still present at the deadline retires the wire under item 1.
5. **Status words (O1).** Add `MeasurementQuality::NoTarget` at the end of the enum. Apply
   this matrix. Rows not listed, including temperature `0x0102`, keep their behaviour from
   before F1.

   | Model | Register | Word | Quality and value | Basis |
   | --- | --- | --- | --- | --- |
   | SEN0592 | `0x0101`, `0x010A` | `0xFFFD` | `NoTarget`, no value (changed) | Bench (O1), consistent with the SEN0754 and DYP notes |
   | SEN0592 | `0x010A` | `0xFFFE` | `OutOfProfile`, no value (changed) | Conservative software decision; unobserved |
   | SEN0591 | `0x010A` | `0xFFFD`, `0xFFFE` | `OutOfProfile`, no value (changed) | Conservative software decision. Not evidence that the SEN0591 emits either word |
   | Both | `0x0100`, `0x0101` | Any out-of-rating word not listed above, such as `0xFFFD` and `0xFFFE` | `OutOfProfile`, no value (unchanged rating check) | DFRobot rating; SEN0592 processed reads did not return `0xFFFD` |
   | Both | `0x010A` | Any other word, including an ordinary large echo | Usable duration (unchanged) | DFRobot table 1 |

   The related-model documents describe `0xFFFD` and `0xFFFE` as status words, not
   durations. Each changed cell keeps the raw word visible and leaves the previous usable
   sample in the cache. Label the new quality in both reports and in the Python probe; the
   probe's serial opening stays unchanged. Keep the subzero temperature encoding open and
   record the signed/unsigned conflict between the DFRobot and DYP tables.
6. **Configuration block reads (O5).** For the SEN0592, reject multi-word FC03 spans that
   start in `0x0200`–`0x021F` in the portable builder and response validator; keep every
   configuration singleton and the `0x0100`–`0x0102` measurement spans. Leave the SEN0591
   rules unchanged and documented as unverified. The owner marker in item 1 is an internal
   attribution frame and does not use `readregs`.
7. **Host serial without reset (O6).** Add one console port opener that sets DTR and RTS low
   on a closed port and then opens it. Use it in `sen059x_console.py` and `sen059x_live.py`.
   Leave the USB–RS485 probe unchanged.
8. **Evidence and documents (O1–O10).** Record the SEN0592 observations with their fixture
   and archive path in the register map, measurement and Modbus references, open questions,
   README, operator reference, CLI contract and both example guides. Keep SEN0591 rows open,
   the 2050 mm threshold and persistence unit-specific and O8 timings observational. In the
   ledger, add SEN0592 rows to stages 28 and 29 and an F1 entry that lists the prior handoffs
   whose behaviour it supersedes (11, 12, 12A, 16–18A, 19–20A, 21–22A, 23–24A) with the
   corrective revision and the tests that now cover them. Their prior results remain
   history. Record the changes under Unreleased in the changelog.

9. **Decisions from the implementation review** (`aud-20261211-144801-f29647`).
   - *Late-reply horizon.* A quarantine entry expires `LATE_REPLY_HORIZON_US` = 10 s after the
     settlement of the last failed request at its endpoint (`settledUs`), not after its
     terminal. No unresolved entry is ever evicted: when all 16 entries
     are live, a newly retired wire stays reserved until one expires. When the 7-, 9- and
     11-byte replies are all at risk, no marker can be told apart, so requests to that
     endpoint end `LINK_LOST` without TX until the entry expires. A failed marker's late
     exception never clears the quarantine. `recoverIsolated()` also clears a quarantine
     after the wire settled. A failed vendor send quarantines the isolated unit's own unicast
     endpoint for its possible echo.
   - *Pre-send quiet line.* Every exchange, including a marker, the request after it and a
     verification after an ACK or holdoff, discards unsolicited RX and waits one closure at
     its own rate before DE goes high. This uses the existing `read()` evidence contract
     (an empty successful read with `wireFrameClosed`, or foreground closure where the port
     allows it), so no adapter API was added. This supersedes the passive port query once
     planned in item 1. The wait is not budgeted separately and consumes the request's own
     deadline. It is zero unless unsolicited bytes arrived or the host rate just changed. One
     closure (at most 7.3 ms at 4800) fits the slack between the table 1 maxima and the
     observed SEN0592 times. That slack is not guaranteed for a device near its documented
     maximum at a slow rate, or for the SEN0591. A request that loses its deadline to the
     wait ends in queue expiry with zero TX.
   - *Deadlines and wakes.* A marker and the holdoff never outlive the waiting ticket. The
     service step that retires a wire returns its guard and quiet-check wakes.
   - *Selecting a third endpoint* after a lost address or baud ACK remains an explicit
     operator action that rebinds and abandons the unresolved candidates. Selecting either
     candidate preserves them, as before.

## Acceptance

- A native timeline retires a silent `0x0100`×1 FC03 (8-byte request) and refuses dispatch
  during the guard. Service wakes settle the wire after the guard on a quiet line without an
  operator call. A peer at another address then completes. A same-address temperature
  request first sends the `0x0101`×2 marker. Separate timelines inject the old 7-byte
  distance reply, each with its time and frame evidence:
  - complete, device-origin and CRC-valid inside the guard: the wire settles at once, nothing
    is published, no quarantine remains and no marker is sent;
  - partial or corrupted inside the guard: it is discarded and counted, and the guard and
    later quarantine remain;
  - after settlement, before the marker: the pre-send phase discards it as idle RX, never
    attributes it and keeps the quarantine;
  - during the marker: the marker fails because the length differs, nothing is published
    and the quarantine remains.
- An answered marker clears the quarantine and the temperature read completes. Valid
  markers of each shape (9-, 7- and 11-byte replies) clear it. A silent marker, an exception
  and a reply whose length differs from the selected marker's each keep the quarantine and
  leave zero setting or trust changes. Tests also cover a late exception after a failed
  marker, all three shapes at risk, all 16 entries live plus a new retirement, horizon
  expiry and a stuck drain, which stays unavailable.
- A request that fails before its own TX ends with zero TX. A write whose verification
  marker fails, including at an exclusive deadline during the marker, keeps its FC06
  attempt, ACK and uncertain candidate and sends no verification FC03.
- After a lost address or baud ACK, passive status keeps both candidates and untrusted
  endpoint after settlement; measurements stay blocked until an addressed read resolves it.
- Stale RX before a request is discarded, counted and never attributed. A line that stays
  busy until the deadline ends in queue expiry without TX.
- A baud write sends its verification FC03 no earlier than 100 ms after the ACK and
  verifies. Cancellation inside the holdoff leaves one terminal and an uncertain endpoint.
  Address writes keep their immediate verification.
- A vendor send that receives the exact FC06 echo from address 5 reports `vendorReply=true`
  and `responderAddress=5` with the existing ACK and verification fields unchanged. Silence
  reports `vendorReply=false`. A partial or corrupted reply is retained as raw evidence only.
  The next request after either case completes normally. Traffic that continues through
  the deadline retires the wire and quarantines the possible unicast responder.
- Decoding tests cover each matrix row for both SKUs, including an ordinary large echo
  staying usable. Each changed cell checks the raw word, the absent value and the cache
  keeping the previous usable sample.
- On the SEN0592, `readregs 0x0205 2` is rejected with zero TX and `readregs 0x0100 3`
  succeeds. The SEN0591 keeps its current spans.
- Unit tests check that the console opener sets DTR and RTS low before opening.
- Native CTest, Python discovery, the probe self-test, the fault campaign, snapshot
  verification, the promptset check and the three console builds (two Arduino profiles and
  ESP-IDF 5.5.5) pass.
- On the bench, with an expected result per phase: a read at an absent address fails and the
  next read at address 1 succeeds without a reset; a host baud mismatch recovers after the
  marker; each of the eight rates verifies by addressed readback; vendor threshold and address
  sends report the responder and verify by addressed reads; the range-1 no-target word is
  never published as a usable value; reattaching the host keeps the boot ID and model.

## Delegation and self-audit

Re-read original prompt F1 in full and perform a fresh, independent audit of the completed
work.

Use subagents in parallel to inspect requirements coverage, implementation correctness, edge
cases, tests, scope, and code simplicity. Verify their findings against the actual code and
diff, not the previous summary.

Apply [AUDIT](../AUDIT.md). Give the owner changes to one implementer and the library,
Python and documentation changes to others on disjoint paths. Have an independent reviewer
replay a timed-out distance read followed by a same-address temperature read with the old
reply injected inside and after the guard, and check that only the residual case in Work
item 1 can publish.

Fix every confirmed gap or bug within the original scope. Prefer simple, readable
corrections and remove unnecessary complexity. Repeat the required verification and
continue until the implementation fully satisfies the original prompt.

## Handoff

Record `bench-remediation` in [PROGRESS](../PROGRESS.md) with the corrective revision, the
changed entry points, the tests and builds run, the bench reruns and the remaining SEN0591
observations. When the user authorizes Git delivery, the lead commits and syncs the
verified change and records its CI run. Otherwise record the tested base and the local
in-scope edits.

Finish with a concise report of the audit findings, fixes made, and final verification
results.
