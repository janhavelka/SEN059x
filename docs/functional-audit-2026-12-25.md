# SEN059x functional bug audit

Reviewed 2026-12-29 on [`e197f52`](https://github.com/janhavelka/SEN059x/commit/e197f52c141f684e56745594a3695f029f7691ec). The implementation and tests are unchanged since the audited revision `5d00dc1`.

**Two original findings hold up, one medium and one low.** The original responder claim stays closed. A separate low-severity diagnostic error can affect ports that allow foreground closure.

| [Dec 25 audit](https://github.com/janhavelka/SEN059x/blob/d983b3e7ad4fee3cbd33afc950a690007c7cfb5f/docs/functional-audit-2026-12-25.md) | [Dec 26 review](https://github.com/janhavelka/SEN059x/blob/20ac6471dbc5d7cb87939088aca43b0d80de9439/docs/functional-audit-2026-12-25.md) | Disposition | Demonstrated impact |
| --- | --- | --- | --- |
| 1 · Vendor deadline | 1 · Medium | [Downgrade to low](#1-vendor-cleanup-deadline) | Poll timing can change the cleanup result and whether the scheduler enters recovery. |
| 2 · Unqualified responder | Removed | [Reject as stated](#vendor-responder-evidence) | A single valid echo can qualify under the port contract. Joining two separated fragments is a distinct, low-severity diagnostic error. |
| 3 · Expired quarantine | 2 · Medium | [Keep at medium](#2-expired-quarantine-during-write-verification) | A stale entry can consume the readback budget or prevent readback entirely after a valid acknowledgement. |

All three issues are in the shared example bus owner. None of the replays falsely verified a setting or demonstrated a fault in the portable FC03/FC06 codecs.

## 1. Vendor cleanup deadline

**Low.** A vendor send can finish with `OK` when the required quiet interval ended too late. [The deadline is exclusive](../examples/common/Scheduler.h#L178-L183). [The listener](https://github.com/janhavelka/SEN059x/blob/e197f52c141f684e56745594a3695f029f7691ec/examples/common/Exchange.cpp#L190-L216) checks silence since the last delivery at poll time, but compares only the end of the nominal listen window plus one frame gap with the deadline. It also accepts equality. [The scheduler](../examples/common/Scheduler.cpp#L668-L698) releases the wire on success and retains it for recovery on timeout.

At 115200 baud with TX drained and DE released at 695 µs, the earliest possible settlement is 53,140 µs (695 + 50,000 + 695 + 1,750). Times below are relative to the start of the write.

| Replay | Observed | Assessment |
| --- | --- | --- |
| No RX, follow every wake after drain. Deadlines 53,139 / 53,140 / 53,141 µs. | `TIMEOUT` / `OK` / `OK` | The middle case must time out even with timely service. |
| Original 60,000 µs budget. Deliver one byte at 59,500 µs, then poll at 60,000 or 61,250 µs. | `TIMEOUT` / `OK` | Both should time out. This single-byte replay needs [delayed service](../examples/common/Exchange.h#L120-L122) to keep the listener open past 53,140 µs. |
| [Console budget](../examples/common/HumanJobs.cpp#L13-L39) of 62,740 µs. Deliver a byte every 1,500 µs from 53,000 through 62,000 µs, then one at 62,240 µs. Poll at 62,740 or 63,990 µs. | `TIMEOUT` / `OK` | Traffic keeps the listener open. The final quiet interval cannot fit. Only the timeout enters recovery. |
| Same console budget, stop periodic bytes at 60,500 µs with one final byte at 60,989 µs and next poll at 63,990 µs. | `OK` | Correct. Silence completed at 62,739 µs, before the deadline. |

The late poll already saw a quiet line. No transmission over an active reply was observed. [Local TX succeeded](../src/Configuration.cpp#L125-L143) in both outcomes. The send remained unacknowledged and unverified.

**Regression target.** Require a full gap after the later of the listen window and last delivery, ending strictly before the deadline. Keep the valid late-poll control. Use overflow-safe arithmetic for both [settlement](https://github.com/janhavelka/SEN059x/blob/e197f52c141f684e56745594a3695f029f7691ec/examples/common/Exchange.cpp#L204-L212) and [wake scheduling](https://github.com/janhavelka/SEN059x/blob/e197f52c141f684e56745594a3695f029f7691ec/examples/common/Exchange.cpp#L288-L300). With a synthetic start of `UINT64_MAX - 30000` and deadline of `UINT64_MAX - 1`, adding the gap to the [saturated window](https://github.com/janhavelka/SEN059x/blob/e197f52c141f684e56745594a3695f029f7691ec/examples/common/Exchange.cpp#L325-L331) wrapped. The send returned `OK` just 1,750 µs after drain.

## 2. Expired quarantine during write verification

**Medium.** The scheduler ignores expired entries during [ordinary dispatch](../examples/common/Scheduler.cpp#L1059-L1070), [status reporting and budgeting](../examples/common/Scheduler.cpp#L899-L938). [`startVerification()`](https://github.com/janhavelka/SEN059x/blob/e197f52c141f684e56745594a3695f029f7691ec/examples/common/Scheduler.cpp#L715-L730) checks only whether a matching slot is occupied. A successful read after expiry leaves the old slot in place.

1. At address 1 and 115200 baud, let `config read threshold` time out. Service the guard until the wire settles, then advance exactly [1,000,000 µs](../examples/common/Scheduler.h#L33-L44) from [settlement](../examples/common/Scheduler.cpp#L857-L859). The scheduler reports no quarantine and zero marker budget.
2. Repeat the read successfully with 100 mm in register `0x0206`. Issue `maintenance on isolated` and `config set threshold 750 confirm`. Complete the FC06 acknowledgement 5 ms after submission.
3. Inspect the next transmission. The expected readback is `01 03 02 06 00 01 65 B3`. With the expired entry the scheduler first sends `01 03 01 01 00 02 94 37`, an extra [attribution marker](operator-cli.md#recover-after-an-uncertain-write) that reads real-time distance and temperature instead of the threshold.

The [console](../examples/common/HumanJobs.cpp#L122-L143) allowed 108,393 µs for the write and readback. The [marker shares that deadline](../examples/common/Scheduler.cpp#L765-L775). The original probe stopped at the extra frame. The recheck followed each ticket through completion with a simulated 30 ms readback delay.

| Prior state and marker response | Terminal result |
| --- | --- |
| No prior failure | Direct readback, verified at 35 ms. |
| Expired entry, marker answered in 50 ms | Extra request, verified at 85 ms. |
| Expired entry, marker answered in 80 ms | Only 23,393 µs remain. Readback returns `TIMEOUT`. After injecting the late reply, `settings` still showed the old value as historical and unconfirmed. |
| Expired entry, silent marker | `LINK_LOST` at the deadline, no readback. |
| Expired entry after a silent one-word read and two silent markers exhausted the 7-, 9- and 11-byte reply lengths | [No distinct marker is available](../examples/common/Scheduler.cpp#L745-L748). Immediate `LINK_LOST` after the ACK, no further TX. |

All cases retained the valid FC06 acknowledgement. Only a matching readback verified the write. In a temporary copy, changing only the verification check to `live(entry)` restored direct readback and verification at 35 ms after both a single timeout and exhaustion of all marker lengths. The commissioning and recovery tests still passed.

**Regression target.** Assert that the first frame after the ACK reads the written register when the entry has expired, including the exhausted case. Preserve the [live quarantine case](https://github.com/janhavelka/SEN059x/blob/e197f52c141f684e56745594a3695f029f7691ec/test/native/test_scheduler_commissioning.cpp#L452-L488). The existing [expiry test](../test/native/test_scheduler_recovery.cpp#L244-L268) exercises ordinary reads.

## Vendor responder evidence

**Reject original finding 2 as stated.** `wireFrameClosed=false` alone does not establish a bad diagnostic. When the [port permits foreground closure](../examples/common/Exchange.h#L26-L34), an empty poll after sufficient silence can close a candidate. The [vendor diagnostic](cli-contract.md#configuration-commands-for-both-example-applications) requires one closed, gap-free device echo. [Addressed FC06 acknowledgement](https://github.com/janhavelka/SEN059x/blob/e197f52c141f684e56745594a3695f029f7691ec/examples/common/Exchange.cpp#L127-L138) explicitly requires wire closure. A single valid device echo from address 5 produced the expected diagnostic under the permitted fallback.

**Separate low-severity defect.** During the listen window, [`receive()`](https://github.com/janhavelka/SEN059x/blob/e197f52c141f684e56745594a3695f029f7691ec/examples/common/Exchange.cpp#L155-L210) observes foreground silence but forgets that boundary when further bytes arrive. [`qualifyVendorReply()`](https://github.com/janhavelka/SEN059x/blob/e197f52c141f684e56745594a3695f029f7691ec/examples/common/Exchange.cpp#L264-L277) can then accept two fragments as one echo.

- Send an isolated vendor FC06 for `0x0206` = 800 mm at 115200 baud. With foreground closure enabled, deliver device bytes `05 06 02 06` at 14 ms and `03 20 68 DF` at 18 ms. Poll every 250 µs, including empty polls after the 1,750 µs frame gap. Supply no wire boundary flags.
- The result named responder 5 despite the intervening silence. Flagging both fragments as separate wire frames or marking the bytes as local echo suppressed the diagnostic. Flagging only the end of the second fragment still produced 5.
- [Arduino](../examples/01_basic_bringup_cli/src/ArduinoBus.cpp#L185-L196) and [ESP-IDF](../examples/espidf_basic/main/IdfBus.cpp#L115-L130) disable foreground closure. The simulated ESP-IDF UART accepted the intact echo and rejected the split one. Neither case acknowledged or verified a setting.

**Regression target.** Preserve an observed foreground boundary after a nonempty prefix. Further bytes must disqualify that candidate even if the last batch has wire closure. Keep the intact echo and [wire-framed split controls](https://github.com/janhavelka/SEN059x/blob/e197f52c141f684e56745594a3695f029f7691ec/test/native/test_exchange.cpp#L346-L376).

## Verification

A fresh Windows Release build with CMake 4.2.1, Ninja 1.13.2 and MinGW GCC 15.2.0 passed **35/35 native CTest cases**. Additional temporary C++17 probes used the [scheduler fixture](../test/native/SchedulerFixture.h) and the [ESP-IDF console with a fake UART](../test/native/test_idf_port.cpp) against the unchanged libraries. The probes ran separately for SEN0591 and SEN0592 at 115200 baud. Only the comparison run used a modified scheduler outside the checkout. All traffic was simulated. No physical sensor, firmware build or remote CI run was part of this review.

<details>
<summary>Earlier design and implementation reviews recorded in the F1 ledger</summary>

The [ledger](prompts/PROGRESS.md#f1--sen0592-bench-remediation) summarizes the earlier reviews. The full F1 auditor reports are absent from this checkout. The table checks each named topic against the current owner and tests, without assigning historical IDs. [F1 item 9](https://github.com/janhavelka/SEN059x/blob/9effb6c4315634e3c8ba804d8c26888727befb9a/docs/prompts/followup/F1-sen0592-bench-remediation.md#work) records the design decisions. Commit `b417133` shortened the quarantine horizon from ten seconds to one.

| Earlier topic | Current assessment |
| --- | --- |
| Timer-only release | Superseded. [Recovery](../examples/common/Scheduler.cpp#L1144-L1214) checks drain, guard and silence, then protects the unresolved endpoint. |
| Exhausted marker lengths | [An entry with all shapes at risk blocks transmission](../test/native/test_scheduler_recovery.cpp#L244-L268) as intended. See finding 2 for verification after expiry. |
| Quarantine eviction | [Capacity test](../test/native/test_scheduler_recovery.cpp#L270-L299) confirms a full table waits for expiry. |
| Late exception after marker failure | [Recovery test](../test/native/test_scheduler_recovery.cpp#L224-L242) confirms the exception cannot clear quarantine. |
| Quiet before each transmission | [Pre-send checks](https://github.com/janhavelka/SEN059x/blob/e197f52c141f684e56745594a3695f029f7691ec/examples/common/Exchange.cpp#L246-L262) drain unsolicited bytes and gate TX. |
| Wakes after retirement | [Wake-only replay](../test/native/test_scheduler_recovery.cpp#L203-L222) settles the wire and dispatches a peer. |
| Marker deadline | [Bounded by the waiting ticket](../test/native/test_scheduler_recovery.cpp#L301-L314). Finding 2 concerns whether to send one. |
| Baud holdoff deadline | [Expiry preserves the ACK and skips readback](https://github.com/janhavelka/SEN059x/blob/e197f52c141f684e56745594a3695f029f7691ec/test/native/test_scheduler_commissioning.cpp#L490-L509). |
| Failed vendor send | [The guard protects the original unicast endpoint](../test/native/test_scheduler_vendor.cpp#L213-L236). |
| Vendor quiet interval | [A busy receiver prevents settlement](https://github.com/janhavelka/SEN059x/blob/e197f52c141f684e56745594a3695f029f7691ec/test/native/test_exchange.cpp#L378-L410). The deadline check remains incomplete in finding 1. |
| Vendor deadline | [Short-window timeout works](../test/native/test_scheduler_vendor.cpp#L187-L210). See finding 1 for equality and late delivery. |
| Vendor overflow | [UART overflow fails settlement](https://github.com/janhavelka/SEN059x/blob/e197f52c141f684e56745594a3695f029f7691ec/examples/common/Exchange.cpp#L188-L203). Truncating the retained prefix prevents responder qualification. Clock arithmetic is covered in finding 1. |
| Joined vendor frames | Explicit wire boundaries work. The separate foreground case above remains open. |
| Isolation after settlement | [Confirmed isolation clears the entry](../test/native/test_scheduler_recovery.cpp#L316-L323). |
| Vendor marker budget | [Vendor sends skip attribution costs](../examples/common/HumanJobs.cpp#L126-L143) and [skip markers](../examples/common/Scheduler.cpp#L1061-L1070). |
| Guard start time | [The guard](../examples/common/Scheduler.cpp#L834-L854) retains the remaining device allowance after an early end. [Late drain starts a fresh window](../test/native/test_scheduler_recovery.cpp#L325-L351). |
| Marker allowance | [One measurement cycle](../examples/common/Scheduler.cpp#L85-L90) supplies the device allowance. |
| Selecting a third endpoint | Intentional [rebind](../examples/common/Scheduler.cpp#L193-L223). Choosing either unresolved candidate with the same model and policy preserves the evidence. |
| Separate adapter idle query | Unnecessary under the [bounded read contract](../examples/common/Exchange.h#L48-L52). |
| Separate pre-send budget | [Waiting for silence consumes the request deadline](operator-cli.md#recover-after-an-uncertain-write). A continuously busy line can consume that budget with zero TX. |

</details>

## F4 disposition

The observations above describe `e197f52`. The [software evidence](prompts/PROGRESS.md#software-evidence) records the local corrections and verification for SEN0591 and SEN0592.

| Case | Correction and regression |
| --- | --- |
| A · Expired quarantine, medium | [Write verification](../examples/common/Scheduler.cpp) checks the intended endpoint at readback time. [Commissioning tests](../test/native/test_scheduler_commissioning.cpp) verify direct readback in 35 ms after expiry, including exhausted marker lengths, and distinguish expired and live entries after a baud holdoff. |
| B · Vendor cleanup deadline, low | [The listener](../examples/common/Exchange.cpp) requires the full quiet interval to finish strictly before the deadline. [Exchange tests](../test/native/test_exchange.cpp) cover equality and clock saturation. [Scheduler tests](../test/native/test_scheduler_vendor.cpp) preserve successful TX and require recovery after timeout. |
| C · Joined fragments, low | The blanket wire-closure finding stays rejected. [Responder tests](../test/native/test_exchange.cpp) distinguish an observed frame boundary from delayed delivery. The [ESP-IDF console replay](../test/native/test_idf_port.cpp) checks intact and separated echoes, cleanup, health and passive settings through both dispatchers. |
