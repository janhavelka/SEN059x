# Status ledger

The portable C++17 library, shared bus owner, example consoles, host tools and offline tests are implemented. The [README](../../README.md) lists the entry points. The [FieldCore checks](../fieldcore_handoff.md) exercise consumer fixtures. Neither pinned product profile links this library.

## Follow-ups

| Follow-up | Output | Status |
| --- | --- | --- |
| F2 | `bench-sen0591` | Blocked |

[F2](followup/F2-sen0591-bench-parity.md) needs a marked, isolated SEN0591, a verified fixture and the [authorization record](followup/F2-sen0591-bench-parity.md#inputs) for commissioning. Resume at the [fixture gate](bench-sen0591.md#fixture-gate). The [execution contract](COMMON.md) and [audit](AUDIT.md) apply. Set the row to Planned when the prerequisites change.

## Physical evidence

### F1 — SEN0592 bench remediation

**`bench-remediation`** started at `fd46201`. All 11 jobs passed on the corrective revision [`9effb6c`](https://github.com/janhavelka/SEN059x/commit/9effb6c4315634e3c8ba804d8c26888727befb9a) in [CI run 48819425999](https://github.com/janhavelka/SEN059x/actions/runs/48819425999). This satisfies the F2 software prerequisite.

| Changed entry points at F1 | Coverage |
| --- | --- |
| `Scheduler::service()`, `recover()`, `recoverIsolated()`, `attributionBudgetUs()`, `guardUntilUs()`, `quarantine()` and `counters()` | Native scheduler recovery, settings and commissioning tests cover guard settlement, wake times, marker lengths, capacity and baud holdoff. |
| `Exchange` pre-send quiet and vendor listener, console `status`, `stats`, vendor and `recover` output | Exchange, scheduler vendor, human console and machine protocol tests, plus the simulated fault campaign. |
| `MeasurementQuality::NoTarget`, model-specific read spans and `open_console_port()` | Native measurement and read codec tests, Python console tests and the SEN0592 rerun. |

The [commissioning matrix](bench-sen0591.md#commissioning-and-previous-bench-evidence) identifies the captures from one SEN0592 on 11 December 2026.

| Stage | Observed on the isolated SEN0592 |
| --- | --- |
| 28 | Four measurement types and eight settings read. Real-time reads took 109–122 ms and processed reads 612–659 ms across two series. At range level 1, real-time distance and echo returned `0xFFFD`. Configuration blocks conveyed only the first requested word. |
| 29 | All eight addressed settings were written, verified by readback and restored across the original and F1 runs. Baud writes were acknowledged at the old rate. Immediate verification failed, then the console rerun passed at all eight rates with a 100 ms holdoff. Vendor threshold and address sends were confirmed by separate addressed reads. |

The session reported that all eight changed settings survived power loss. The [archive review](bench-sen0591.md#commissioning-and-previous-bench-evidence) could not independently compare the complete changed state across a marked cycle. The 14–15 December runs did verify address retention on two units.

### F2 — SEN0591 bench parity

The 12 December [preflight](bench-sen0591.md) covered firmware builds and archived SEN0592 frames. [Acceptance at `4036c99`](https://github.com/janhavelka/SEN059x/actions/runs/48948385845) covered 35 native tests, 86 Python tests and 1,758 simulated cases. No SEN0591 was identified or contacted. All ten observations and 16 commissioning rows remain untested.

The 14 December tool review covered `hil3.py`, `rawfw2`, `raw2.py` and `frames.md` in the external `C:/esp/build/sen059x-loop/hw-20261214/` directory. The 64 single-probe baud trials used a separately authorized **SEN0592**. See the [timing observations](../reference/measurement-and-configuration.md#configuration-on-the-rs485-models). Verify the fixture, tool copies, current software and authorizations before any live session.

### F3 — Shared bus and remaining SEN0592 rows

The [bench record](bench-shared-bus.md) covers two SEN0592 units on 14 December and three on 15 December. After the recovery timing change, each of two peers completed 1,006 of 1,006 requests during a run with six interruptions to the third head. The [physical rows](bench-shared-bus.md#physical-rows) distinguish measured results from untested cases. Distance accuracy, acoustic spacing, a controlled no-target console capture and wire timing remain open. See [open questions](../open-questions.md) for the other evidence limits.

## Software evidence

### F4 — Write verification and vendor settlement

[`fce7fb6`](https://github.com/janhavelka/SEN059x/actions/runs/52567368255) corrected three [audit findings](https://github.com/janhavelka/SEN059x/blob/71e74db138f776532406021980389579f1801feb/docs/functional-audit-2026-12-25.md#f4-disposition). Verification skips expired quarantine entries, the vendor window and final quiet interval must finish before the deadline, and a known gap separates reply fragments.

#### Independent F4 audit

[`072b76f`](https://github.com/janhavelka/SEN059x/actions/runs/52569902095) fixed repeated immediate polls while the receiver stayed busy. The [exchange](../../test/native/test_exchange.cpp) and [commissioning](../../test/native/test_scheduler_commissioning.cpp) tests cover both models. All 35 native tests, 1,758 simulated cases, 86 Python tests, both Arduino profiles and the ESP-IDF console passed. This was software verification only.

[Full historical ledger and verification records](https://github.com/janhavelka/SEN059x/blob/71e74db138f776532406021980389579f1801feb/docs/prompts/PROGRESS.md) · [Earlier stages and F1](https://github.com/janhavelka/SEN059x/tree/9effb6c4315634e3c8ba804d8c26888727befb9a/docs/prompts)
