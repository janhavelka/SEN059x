# SEN059x follow-up prompts

[Status ledger](PROGRESS.md#follow-ups) · [Execution contract](COMMON.md) · [Delegation and self-audit](AUDIT.md)

## Active follow-ups

[F2 — SEN0591 bench parity](followup/F2-sen0591-bench-parity.md) is blocked at the [fixture gate](bench-sen0591.md#fixture-gate). The offline preflight is complete. A marked SEN0591 and its own authorization record are still needed.

## Run one follow-up

Read [AGENTS.md](../../AGENTS.md), the selected prompt in full, the execution contract and the audit. Check the prerequisite in the ledger. Record the named output, revisions, checks, evidence and remaining work there. Keep its status row current. Run `python scripts/check_docs.py` after changing prompts, links, ledger rows or operation cases.

New prompts use the next unused number (currently `F5`), the same six sections and one ledger row. Remove completed prompts from the active set. Keep bench evidence and record the revision where the prompt can be read.

## History

The [ledger](PROGRESS.md) links to results and limitations. To recover a completed prompt, use `git log --all -- docs/prompts` and `git show <revision>:docs/prompts/<path>`. Archived versions include the [original stages and F1](https://github.com/janhavelka/SEN059x/tree/9effb6c4315634e3c8ba804d8c26888727befb9a/docs/prompts), [F3](https://github.com/janhavelka/SEN059x/blob/3955201ff6a51e2bba9b78520546e1e291072500/docs/prompts/followup/F3-shared-bus-bench.md) and [F4](https://github.com/janhavelka/SEN059x/blob/fce7fb6ae7317ea2d8bd6636dabcb6f202e564ea/docs/prompts/followup/F4-write-verification-and-vendor-settlement.md).
