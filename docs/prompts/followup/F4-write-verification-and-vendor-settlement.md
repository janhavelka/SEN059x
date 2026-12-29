# F4 — Correct write verification and vendor settlement

Fix the three reproduced bus-owner defects in one execution. Deliver the corrections,
permanent regression tests and one independently reviewed handoff for both sensor models.

## Start

Read [AGENTS.md](../../../AGENTS.md), this prompt in full, [COMMON](../COMMON.md),
[AUDIT](../AUDIT.md) and [PROGRESS](../PROGRESS.md). Execute F4 only. This is software
work with simulated UART traffic. Leave the F2 bench run and all physical devices alone.

1. Inspect the branch, upstream, incoming changes, working tree, index and untracked files.
   Fast-forward only when safe. Stay on the existing branch and preserve local work,
   including any uncommitted audit revisions. Record the base SHA and initial diffs.
2. Check the [reviewed audit](../../functional-audit-2026-12-25.md) against the current
   sources and callers. The review used `e197f52`. Inspect later changes to the owner,
   fixtures and console. If a case already passes, verify why and retain regression coverage.
3. Declare the output below, set F4 to In progress in the ledger and index, then spawn
   the implementation team described below. The lead integrates changes and owns Git.
   Keep the work local unless the user authorizes delivery. Do not tag or publish.

## Inputs

Consume `bench-remediation` and the subsequent guard and horizon changes in
`b417133` and `e473d85`. Produce `bench-console-write-corrections`.

- Review [Exchange](../../../examples/common/Exchange.cpp), the [port and result contracts](../../../examples/common/Exchange.h),
  [RTU timing](../../../examples/common/ExchangeTiming.h), [Scheduler](../../../examples/common/Scheduler.cpp)
  and its [public contract](../../../examples/common/Scheduler.h). Trace [job budgets](../../../examples/common/HumanJobs.cpp),
  [machine output](../../../examples/common/MachineData.cpp) and [write evidence](../../../src/Configuration.cpp).
- Use the [CLI contract](../../cli-contract.md#configuration-commands-for-both-example-applications),
  [recovery policy](../../operator-cli.md#recover-after-an-uncertain-write),
  [RTU notes](../../reference/protocol/Modbus_RTU_notes.md#receiving-a-reply-on-a-shared-bus),
  [operation cases](../../reference/protocol/operations.csv) and [reference frames](../../reference/protocol/modbus_vectors.csv).
  Select SEN0591 and SEN0592 separately. Use the table 2 switch threshold register
  `0x0206` on both. All times below are synthetic microseconds relative to write
  submission with immediate TX at 115200 baud, 8N1, unless stated otherwise.
- Limit production edits to the shared example owner, principally `Scheduler.cpp`,
  `Exchange.cpp` and any necessary private state in `Exchange.h`. Preserve the portable
  API, board adapters, wire formats, console schema, timing constants, guard, retries,
  one-use grants and one outstanding request per bus. Keep operations bounded.

## Work

First add tests that fail on the original implementation for each defect. Record the
observed failure and a passing control before applying each fix. Use the real public
entry points and existing native fixtures. Keep tests active in Release. Use independent
expected frames and clock values. Never seed private scheduler or exchange state directly.

### A. Skip expired entries when verifying an addressed write

In `Scheduler::startVerification()`, use the same `live(entry)` and intended-address
and baud match as normal dispatch and `attributionBudgetUs()`. Evaluate liveness when
verification starts, including after a baud holdoff. Leave live entries protected.
Keep the existing ticket, binding generation, absolute deadline and ACK evidence.
Avoid extra delays, table sweeps and larger budgets.

Extend [commissioning](../../../test/native/test_scheduler_commissioning.cpp) with the
[timeline fixture](../../../test/native/SchedulerFixture.h). Reuse the patterns in
[recovery](../../../test/native/test_scheduler_recovery.cpp) for guard settlement and
exhausted reply lengths.

1. Bind address 1. Transmit a single-word threshold read, drain TX, let the read time out,
   then service the guard until the wire settles. From that settlement, check `quarantined()` one
   microsecond before and exactly at `LATE_REPLY_HORIZON_US` (1,000,000). At expiry
   require an empty public quarantine for the endpoint and zero attribution budget.
2. Read threshold 100 mm successfully. Preview `config set threshold 750` with zero TX,
   grant `maintenance on isolated` and issue `config set threshold 750 confirm`.
   Use the ordinary 108,393 µs console budget. Complete the addressed FC06 ACK at
   +5,000. The very next request must read the same register. Complete the 750 mm
   reply 30,000 µs after that read starts. Assert the exact sequence, no marker
   counter increment and a verified terminal at +35,000. These times include closure.
   In the ESP-IDF fixture, `Firmware::reply()` advances 1,750 µs itself, so inject
   at +3,250 and +33,250.

   | Transfer | Expected bytes in hex |
   | --- | --- |
   | FC06 and device ACK | `01 06 02 06 02 EE E9 5F` |
   | Verification FC03 | `01 03 02 06 00 01 65 B3` |
   | Readback | `01 03 02 02 EE 39 68` |
   | Unexpected marker after expiry | `01 03 01 01 00 02 94 37` |

3. Repeat after a silent one-word read and two silent markers exhaust the 7-, 9- and
   11-byte shapes. Settle each failure while the previous entry is live. Wait one horizon
   from the last settlement. Require direct verification again. Before the fix this case
   can end `LINK_LOST` immediately after the ACK. Check the marker counter delta for the
   write, since setup already sent markers.
4. Adapt `quarantinedVerification()` for a 115200 to 9600 baud change. Quarantine
   the intended 9600 endpoint. Arrange for the entry to expire during the 100 ms
   holdoff after the ACK at the old rate. Repeat with an entry that stays live.
   Only the live case needs a marker before readback. A marker alone never verifies a
   write. A missing readback keeps the ACK, the historical value and unconfirmed state.

### B. Enforce the exclusive vendor cleanup deadline

Correct `Exchange::receive()` and `nextWake()` together. After DE release, preserve
the 50,000 µs listen allowance plus one eight-byte reply time. A successful empty poll
must start at least one full RTU closure after the later of the listen-window end and
the most recent RX delivery. That interval must have finished **strictly before**
`deadlineUs`. Keep the port's closure requirement and UART error precedence.

Use checked elapsed-time comparisons or equivalent overflow-safe arithmetic. Guard
subtractions when the anchor is in the future. Preserve `UINT64_MAX` for no wake.
A late poll can still succeed if the interval fit. When it cannot fit, keep listening
through the deadline and report timeout on expiry. Preserve successful local TX evidence
and scheduler recovery ownership. Do not change the addressed receive rules.

Extend [exchange](../../../test/native/test_exchange.cpp) and
[vendor scheduler](../../../test/native/test_scheduler_vendor.cpp) tests. For the
console replay, select `profile dfrobot-isolated`, read the threshold, grant isolated
maintenance and issue `broadcast set threshold 750 confirm`. Expect one vendor FC06
(`FF 06 02 06 02 EE FC 81`), TX drain and DE release at +695, window end +51,390,
gap 1,750. For incidental bytes in the ESP-IDF fixture, set `uart.rx` and call
`pump()` at the specified time without advancing the clock through a closure.

| Case | Expected cleanup |
| --- | --- |
| No RX, follow returned wakes, deadlines 53,139 / 53,140 / 53,141 | `TIMEOUT` / `TIMEOUT` / `OK` |
| Deliberately skip earlier settlement polls, deliver a byte at 59,500, deadline 60,000, next empty poll at 60,000 or 61,250 in separate runs | Both `TIMEOUT` |
| Console deadline 62,740. Feed one byte every 1,500 from 53,000 through 62,000, then one at 62,240. Poll at 62,740 or 63,990 | Both `TIMEOUT`, recovery required |
| Same console deadline. End periodic bytes at 60,500, final byte at 60,989 / 60,990, poll at 63,990 | `OK` / `TIMEOUT` |
| Start at `UINT64_MAX - 30000`, deadline `UINT64_MAX - 1`, no RX | Pending at drain +1,750, no wrapped wake or early success, `TIMEOUT` at deadline |

At exchange level assert status, drain, completion time and bounded wakes. At scheduler
level require successful write primary, `TIMEOUT` cleanup, pending recovery and eventual
guard settlement on a quiet line after a missed deadline. For a valid late poll
require successful cleanup and a released wire. Use the exchange fixture alone for
the synthetic clock limit.

### C. Keep separate foreground frames out of the responder diagnostic

Preserve the accepted single-echo behavior. The original audit's blanket requirement
for `wireFrameClosed` on every vendor echo was rejected. Fix only the joining of
fragments across an observed boundary during the vendor listen window.

When an allowed empty foreground poll establishes a full gap after a nonempty prefix,
remember the boundary for this exchange. Further bytes disqualify that candidate even
if the final fragment has wire closure. Keep collecting bounded RX evidence and settle
the local send normally. Reset any new state on reuse. Keep `wireFrameClosed` reserved
for port evidence. Elapsed time between two nonempty buffered deliveries alone cannot
prove a wire gap. Preserve the stricter addressed FC06 checks and the supplied adapters'
disabled foreground fallback.

Extend `checkVendorResponder` or an equivalent native fixture. Send threshold 800 mm
(`FF 06 02 06 03 20 7C 85`) with deadline 100,000. Drain at +695 and poll from
+750 every 250 µs through settlement. Use device origin unless the case says otherwise.

| Input | Expected diagnostic |
| --- | --- |
| Intact `05 06 02 06 03 20 68 DF` at 14,000 with permitted foreground closure, then repeat with explicit wire closure | Responder 5 in both cases |
| Same echo in two contiguous batches without an observed boundary | Responder 5 |
| `05 06 02 06` at 14,000 and `03 20 68 DF` at 18,000, with empty polls spanning the gap and no wire flags | No responder, all eight bytes retained |
| Same two deliveries at 14,000 and 18,000, skip intervening empty polls and supply no wire flags or gap evidence | Responder 5 under the foreground fallback |
| Repeat the split with intervening empty polls and only the final end flag, then with both fragments explicitly framed | No responder in either case |
| Local echo, unknown origin, bad CRC, wrong register or value, observed excessive gap, overflow | No responder |

For the final-end-only case, set `wireFrameClosed=true` and `wireFrameStarted=false`
on the second batch. The scheduler fixture's framed delivery sets both flags.
Keep the existing busy-receiver control. With foreground closure disabled, silence on
the foreground clock cannot substitute for port closure. Reuse an exchange after a
split failure and verify that a fresh intact echo qualifies.

## Acceptance

- Cover A, B and C for **both** explicit SKUs. Exercise applicable operations through
  the [human](../../../test/native/test_human_commissioning.cpp) and
  [machine](../../../test/native/test_machine_protocol.py) console dispatchers. Include
  an end-to-end addressed expiry case and a vendor deadline case using the actual
  console budgets. Use the [ESP-IDF fake UART](../../../test/native/test_idf_port.cpp)
  for exact timing and a foreground-capable test port for C. Check that the supplied
  ESP-IDF adapter still accepts the intact echo and rejects the separated fragments.
- Verify zero preview TX, the exact confirmed frames and the next passive `settings`
  or `status` after success and failure. Simulate a lost addressed ACK and preserve
  uncertainty until independent readback. A vendor echo never changes health, trust,
  `acknowledged=false`, `verified=false` or `effectUncertain=true`. Inspect
  `vendorReply`, `responderAddress`, cleanup and `settlementRequired` separately.
  No automatic rewrite, broadcast read or retry is allowed.
- Use the [workflow](../../../.github/workflows/ci.yml), [build profiles](../../versions.md)
  and [verification commands](../../verification.md). Use a clean build directory.
  Rebuild and run the focused tests after each correction. Run the full checks on
  the integrated result and repeat them after any subsequent audit fix.

```sh
cmake -S test/native -B .pio/f4-host -G Ninja -DCMAKE_BUILD_TYPE=Release
cmake --build .pio/f4-host --config Release
ctest --test-dir .pio/f4-host -C Release --no-tests=error --output-on-failure -R '^(exchange|scheduler_recovery|scheduler_commissioning|scheduler_vendor|human_commissioning|machine_protocol|idf_port)$'
ctest --test-dir .pio/f4-host -C Release --no-tests=error --output-on-failure
python test/native/run_fault_campaign.py --build-dir .pio/f4-host
python -m unittest discover -s test -v
python examples/python/sen059x_probe.py --self-test
python scripts/fetch_originals.py --verify
python scripts/generate_version.py check
python scripts/check_docs.py
git diff --check
```

Build both Arduino ESP32-S3 console profiles (`sen059x-cli-esp32s3` and
`sen059x-cli-fieldcore-esp32s3`) and the native `examples/espidf_basic` console
with ESP-IDF 5.5.5. Follow the isolated toolchain instructions in verification.
Record missing prerequisites and continue independent checks. Do not flash boards.

## Delegation and self-audit

The lead owns integration, console tests and evidence. At the start, spawn one
read-only subagent to check the sources, timings, frames and actual callers, one to own
A and its scheduler tests, and one to own B and C together with their exchange and
vendor tests. Give each the full prompt, base, test commands and exclusive edit paths.
Use separate build directories for concurrent builds. Only the lead edits shared fixtures.
Have each implementer demonstrate the failures before changing their production files.

Re-read original prompt F4 in full and perform a fresh, independent audit after
integration. Apply [AUDIT](../AUDIT.md). Spawn fresh subagents in parallel to review
requirements coverage and scope, implementation correctness and edge cases, tests
and code simplicity. Give each the base, current diff including new files, source
paths, positive and failing cases and actual commands. Do not rely on a previous summary.

The lead must verify each finding against the actual code and diff, reproduce it, and
record its file, symptom, severity, evidence and disposition. For each of A, B and C,
require a regression that fails before and passes after the fix, with positive controls
passing on both versions. Fix every confirmed issue within the original scope.
Use simple, readable fixes and remove unnecessary complexity.
Repeat the required verification and independent review until the integrated result satisfies every
verifiable requirement. If delegation is unavailable, follow the fallback in AUDIT.

## Handoff

Add the corrections under Unreleased in the [changelog](../../../CHANGELOG.md). Preserve
the audit's original observations and append a short disposition for A, B and C with
test references. Record `bench-console-write-corrections` in [PROGRESS](../PROGRESS.md)
under a software evidence heading. Update the F4 row and [index](../README.md).
Name the base, tested revision and local edits, prior behavior superseded, changes by
file, delegated roles, regression failures before the fix, final commands and outcomes,
tool versions and remaining gaps. Separate host simulations from firmware builds.
Rerun the documentation check after recording the handoff.

Mark Complete only when the required cases and checks pass. Use Partial or Blocked
with the exact remaining work otherwise. Follow the user's Git scope and the repository
CI rules. Finish with a concise report of findings, fixes and final verification
results. Stop at this handoff.
