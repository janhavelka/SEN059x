# SEN059x follow-up prompts

This folder holds the active follow-up prompts and the rules for executing them. Each follow-up is one execution with its own output and its own entry in the [status ledger](PROGRESS.md). [Execution contract](COMMON.md) · [Delegation and self-audit](AUDIT.md)

## Active follow-ups

| Prompt | Scope | Output | Status |
| --- | --- | --- | --- |
| [F2 — SEN0591 bench parity](followup/F2-sen0591-bench-parity.md) | Repeat the SEN0592 bench observations on one marked, isolated SEN0591 under a written authorization record, then restore it. | `bench-sen0591` | Blocked |

The status comes from [PROGRESS](PROGRESS.md), which stays authoritative. F2 needs the F1 corrective revision `9effb6c` and a passing CI run on it, recorded in the F1 entry. The current specifications they use are the [CLI contract](../cli-contract.md), the [verification commands](../verification.md), the [build profiles](../versions.md) and the [operation cases](../reference/protocol/operations.csv). Run `python scripts/check_docs.py` after changing a follow-up, its ledger row, a link or an operation case.

The scheduled runner continues the active follow-up or picks the first Planned row in ledger order. The F2 offline preflight is finished. The [SEN0591 fixture gate](bench-sen0591.md#fixture-gate) lists the missing evidence. After a Partial or Blocked handoff, set the row to Planned when its prerequisites change to queue it again.

## Run one follow-up

```text
Work in the SEN059x repository. Execute docs/prompts/followup/<selected-file>.md only.
Read AGENTS.md and the prompt in full. Follow its Start section, COMMON.md and AUDIT.md. Check the
checkout, upstream and the prerequisite recorded in PROGRESS.md. Delegate source checks and disjoint
work to subagents. Have an independent reviewer challenge the integrated result, fix confirmed
findings and rerun the affected checks. Record the named output, base and tested revisions, commands,
evidence and open items in PROGRESS.md and update the follow-up's status row. Commit and push each
verified chunk, confirm upstream synchronization and apply the CI policy in AGENTS.md. Stop at the handoff.
```

A new follow-up uses the next free `F<n>` file name, the same six sections and a row in the PROGRESS follow-up table.

## History

[F4 — Write verification and vendor settlement](https://github.com/janhavelka/SEN059x/blob/fce7fb6ae7317ea2d8bd6636dabcb6f202e564ea/docs/prompts/followup/F4-write-verification-and-vendor-settlement.md) closed at `fce7fb6`. The [independent F4 audit](PROGRESS.md#independent-f4-audit) verified both models and corrected busy-receiver polling in `072b76f`.

The completed 32-stage promptset with its 11 audit checkpoints, its sequence and full evidence ledger, and F1 are archived in git at [`9effb6c`](https://github.com/janhavelka/SEN059x/tree/9effb6c4315634e3c8ba804d8c26888727befb9a/docs/prompts). Read a file locally with `git show 9effb6c:docs/prompts/<file>`. F3 closed on 15 December 2026 and is archived at [`3955201`](https://github.com/janhavelka/SEN059x/tree/3955201ff6a51e2bba9b78520546e1e291072500/docs/prompts/followup); its record [`bench-shared-bus`](bench-shared-bus.md) stays here. The [status ledger](PROGRESS.md) summarizes their results.
