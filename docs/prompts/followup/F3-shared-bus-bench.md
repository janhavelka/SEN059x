# F3 — Qualify a shared bus and the remaining SEN0592 rows

This follow-up stage sits outside the numbered sequence and does not change it. It carries
the physical rows that an isolated run cannot close: read-only multidrop and acoustic
qualification with several heads on one owner, and the remaining SEN0592 measurement rows
from the stage 28 and 30 bench plans and the stage 30A audit. Apart from the unicast
address assignments the [scope decision](#scope-decision-14-december-2026) allows, it makes no
configuration writes on the shared bus. Record its own entry in [PROGRESS](../PROGRESS.md).

## Start

Follow [COMMON](../COMMON.md) and [PROGRESS](../PROGRESS.md). Commit and sync only when the
user authorizes Git delivery. Otherwise end with local changes and checks. Record the tested
base and the in-scope edits, and preserve unrelated edits. Only the lead commits.

The prerequisite is the F1 corrective revision and a passing CI run on that exact commit,
both recorded in the `bench-remediation` entry in PROGRESS. Review `bench-sen0591` when it is
available. If a SEN0591 head joins the bus and that entry has not qualified ordered replies
for its fixture, report that head's recovery rows as unqualified.

First inventory the heads: SKU marking and identifier, unique address, common serial format,
topology and cable lengths, termination at the two trunk ends, bias, common reference,
transceiver direction control and a supply within each head's rating (SEN0591 3.3–12 V,
SEN0592 3.3–24 V). Own the multidrop report and the remaining SEN0592 rows. Carry out the
rows that the fixture enables.

## Inputs

Consume `bench-remediation`. Review `bench-sen0591` when available. Produce
`bench-shared-bus`.

| Row | Remaining physical observation | Needs |
| --- | --- | --- |
| M1 | Per-head attribution, fairness and cache isolation under interleaved scheduling | Two or more uniquely addressed heads on simultaneously retained bindings |
| M2 | Unplug and replug of one head: guard, quarantine and marker recovery on a real wire while healthy peers continue | As M1 |
| M3 | Acoustic interference between heads at controlled firing intervals | Four heads; a single-head baseline |
| M4 | Target geometry and emitter placement against the single-head baseline | Four heads |
| S1 | SEN0592 distance against a measured reference, with uncertainty | Calibrated reference |
| S2 | SEN0592 no-target capture through the console at range level 1, with an in-range control | One isolated SEN0592 and an authorized range write |
| S3 | Wire-level DE and direction timing | Logic analyser |
| S4 | Whether the constant 41 mm SEN0592 reading after a power cycle recurs | Power-cycle permission |

Background for S2 and S4: one SEN0592 returned `0xFFFD` from `0x0101` and `0x010A` at
range level 1 with a target at about 600 mm, yet the F1 rerun reported a steady 615 mm at
level 1. Once after a power cycle the same unit reported a constant 41 mm with zero variance
over 60 reads, echo 235 µs and a clear face. It cleared when the sensor was moved.
Subzero temperature, the interference word `0xFFFE` and the timing of words in one block
stay open in the [open questions](../../open-questions.md). Record any `0xFFFE` that the
acoustic rows produce, with its schedule.

### Scope decision, 14 December 2026

The bench owner asked to test what is necessary and to skip tests that others essentially
cover. An observation made with two heads is not repeated with three or four unless a new
mechanism appears. The fixture holds three SEN0592 heads, and no SEN0591 is available.

| Row | Decision |
| --- | --- |
| M1 | Closed on two heads. More heads exercise the same owner code, and native tests cover four bindings. |
| M2 | Done on 15 December with three heads. One data-pair unplug with two heads was planned. The supply trial is not planned. The whole-rail interruptions covered quarantine and marker recovery after a power loss, and the data trial covers peers continuing. Power-up bytes from one head can corrupt a peer's exchange, which the owner handles as an ordinary failure. That is recorded as an installation risk. |
| M3 | One controlled run: heads side by side at one measured flat target, each head's baseline, then back-to-back interleaving. Run on 15 December with an uncontrolled scene; an unattributed shift remains. Four heads are not planned. |
| M4 | Not planned. Placement is installation-specific, so applications validate their own geometry. |
| S1 | Optional, in the same session as M3: the flat target at a few tape-measured distances with a stated uncertainty. |
| S2 | Optional, in the same session. `0xFFFD` was seen on raw reads on 11 December, and native decoder tests cover the console's `NoTarget` mapping. |
| S3 | Not planned without an analyser. The wire times of the power-up and switch-off bytes stay open. |
| S4 | Closed on 14 December. |

Addressing may use a unicast write on the shared bus when every head on the bus has a
verified unique address and the target address is silent. Read the other heads' words before
and after the write. A head at an unknown or duplicated address is still commissioned alone.

**Evidence rules.** Fairness and cross-device cache or health isolation need two
simultaneously retained bindings. Sequential address selection supports only individual
addressed transfers or acoustic observations whose firing sequence is controlled and
recorded. Keep USB timestamps, on-wire timing and acoustic measurements distinct. A fake
transport supplies software evidence only.

**Firmware.** The example console binds slot 0 only, and `useaddr` replaces that binding.
The [owner](../../../examples/common/Scheduler.h) retains up to `Scheduler::BINDINGS` = 4
bindings, which the native [scheduler tests](../../../test/native/test_scheduler.cpp)
exercise. M1 and M2 need a bench application that binds two to four slots on one owner with
the board adapter and reports timestamped per-binding results. Provide it before the run.
Either keep it outside the published library with the run evidence and record its source
hash, or add it as an example with tests under Work item 6.

**Addressing.** Give each head a unique address before the run, one isolated head at a time
or as the [scope decision](#scope-decision-14-december-2026) allows, under a separate
authorization. For each head, read the as-found words by address, preview
the change, confirm it once and verify it by addressed read. Record the as-found and
assigned addresses. The range write for S2 is a separate authorized step on an isolated
SEN0592 with verified restoration. These are the only configuration writes.

Supporting sources: the [hardware guide](../../reference/hardware.md) for wiring,
termination and measurement limits, the
[Modbus notes](../../reference/protocol/Modbus_RTU_notes.md) for shared-bus timing, the
[measurement reference](../../reference/measurement-and-configuration.md) and the
[operator reference](../../operator-cli.md).

## Work

1. **Preflight and inventory.** Record the repository revision, the identity and source hash
   of the bench application and console builds, the capture tools, the analyser sample rate
   and channels, and each timestamp source and its resolution. Keep exactly one master on the
   wire. Read each head alone at its address with `config read address`, `config read baud`
   and one `read realtime`. Repeat one read per head on the joined bus. If the bench
   application, the analyser or a head is unavailable, mark the dependent rows Blocked and
   name the missing item.
2. **Interleaved scheduling (M1).** With one owner and two or more retained bindings,
   interleave processed, real-time, temperature and settings reads across the heads. Record
   request order, timestamps, returned bytes, target, units, completion, sample age and
   counters per binding. Check that each sample lands only on the binding whose address
   matched. Check that each binding keeps its own cache, health counters and endpoint trust,
   and that a healthy peer is scheduled after each settlement.
3. **Unplug and replug (M2).** While the others are polled, disconnect one head's data pair
   and reconnect it. In a separate trial, remove and restore its supply and respect the 1 s
   power-on delay. Record the retirement, the guard end, the quiet-line settlement, the
   quarantined endpoint, the peers' dispatch and results, the marker before the next request
   to that head, its outcome and the first successful read. Record any late or malformed
   frame with its time. Inject such frames only with isolated instrumentation that is then
   the only master. Record duplicate terminals, unconfirmed state or stale data without
   upgrading an ambiguous observation.
4. **Acoustic interference and geometry (M3, M4).** Capture a single-head baseline for each
   head while the others do not range. Then vary the firing sequence, the actual interval
   between requests to adjacent heads, the target geometry and the emitter placement.
   Record the actual intervals, the head that produced each reading, the raw words including
   any `0xFFFD` or `0xFFFE`, and the distributions against the baseline. The product manuals
   give no guaranteed cross-talk interval. Keep acoustic results separate from electrical and
   protocol results. With fewer than four heads, report the supported electrical rows and
   mark the four-head acoustic rows untested.
5. **Remaining SEN0592 rows (S1–S4).**
   - S1: place a flat target at measured distances across the 30–5000 mm rating with a
     stated reference uncertainty. Record processed and real-time distributions and the
     error against the reference and the documented `1 + S × 0.3%` cm accuracy.
   - S2: under its range-write authorization, set range level 1 on the isolated SEN0592.
     Capture `0x0100`, `0x0101` and `0x010A` through the console with no target inside the
     level and with an in-range control. Record each raw word and console quality. Restore
     the level and verify it by addressed read.
   - S3: with a logic analyser on TX, DE and RX and a separate receiver on A/B, record TX
     start, drain, DE release, the first and last reply byte, the frame end and the owner
     deadline at the as-found rate.
   - S4: after each authorized power cycle, read real-time and processed distance at least
     60 times with a clear face. Record raw words, echo time, supply, face condition and time
     since power-up. Report the number of cycles and whether the constant reading recurred.
6. **Software changes.** Default to evidence and documents only. Do not tune shared owner
   constants such as `BAUD_SWITCH_HOLDOFF_US`, `LATE_REPLY_HORIZON_US` or the guard
   allowances on one fixture's evidence. A late frame attributed to the wrong binding, or an
   observation that contradicts ordered replies, goes to design review. A bench application
   added as an example, or any other change, needs native positive and failure cases, the
   affected human, machine and Python checks, the probe self-test, snapshot verification,
   the documentation check (`scripts/check_docs.py`), the three console builds (two Arduino profiles and ESP-IDF 5.5.5), a
   changelog entry under Unreleased and CI on the final revision.
7. **Evidence and documents.** Record results with fixture, date and evidence path in the
   hardware guide, the measurement reference and the open questions. Keep single-fixture
   results fixture-specific. Keep raw captures and bench-only application sources outside
   the library.

## Acceptance

- The inventory gives the exact head count, identifiers, SKUs, addresses, supplies, topology
  and termination. Each head has a read-only smoke read alone and on the joined bus.
- Each multidrop claim has at least one attributable exchange per participant, with the
  schedule, firmware revision and capture resolution. Fairness and cache isolation rest on
  two or more simultaneously retained bindings, not on `useaddr`.
- The M2 timelines show retirement, guard end, settlement, quarantine, peers continuing, the
  marker and the first successful read. No frame is published to the wrong binding, and
  each request has exactly one terminal.
- The acoustic rows have a single-head baseline and controlled sequences with actual
  intervals. Four heads support them, or they are untested with the head count.
- S1–S4 are each pass, fail or untested with a reason. S1 states the reference uncertainty
  and S3 the analyser sample rate.
- No configuration write occurred on the shared bus other than unicast address assignments
  under the scope decision. At the end, addressed reads of each
  head's address and baud match its recorded state, and the S2 range word matches its
  as-found value.
- A missing row makes the entry Partial or Blocked with the setup needed. Any software
  change meets Work item 6, and the native and Python suites and the documentation check (`scripts/check_docs.py`) pass on
  the final revision.

## Delegation and self-audit

Re-read original prompt F3 in full and perform a fresh, independent audit of the completed
work.

Use subagents in parallel to inspect requirements coverage, implementation correctness, edge
cases, tests, scope, and code simplicity. Verify their findings against the actual code and
diff, not the previous summary.

Apply [AUDIT](../AUDIT.md). Ask a subagent to reconstruct attribution from the capture and
the schedule. Have an independent reviewer try to associate a late frame with the wrong
binding and challenge any cross-talk claim that lacks a controlled sequence. Have another
check the S1 distances against the reference measurement.

Fix every confirmed gap or bug within the original scope. Prefer simple, readable
corrections and remove unnecessary complexity. Repeat the required verification and
continue until the implementation fully satisfies the original prompt.

## Handoff

Record `bench-shared-bus` in [PROGRESS](../PROGRESS.md) with the exact device count, the
fixture, tool and firmware revisions, the tested recovery cases, the raw evidence path,
per-row results and the open installation conditions. When the user authorizes Git
delivery, the lead commits and syncs the verified change and records its CI run.

Finish with a concise report of the audit findings, fixes made, and final verification
results.
