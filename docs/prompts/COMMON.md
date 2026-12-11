# Execution contract

Read the [repository instructions](../../AGENTS.md) and the selected follow-up prompt in full. Use its Start section to check the checkout and its prerequisite in the [status ledger](PROGRESS.md). Open the cited sections of the [sensor reference](../reference/README.md), [CLI contract](../cli-contract.md), [build profiles](../versions.md) and [verification commands](../verification.md) for the decisions the follow-up owns. The register and timing evidence is already in this repository.

Apply the [delegation and self-audit procedure](AUDIT.md) to every follow-up. Spawn the scoped source/implementation and independent review agents it calls for, fix confirmed findings, and rerun the integrated acceptance checks. Use the [operation cases](../reference/protocol/operations.csv) for register behavior.

## Entry

1. Check the branch, upstream, current diffs and the last recorded entry in the [status ledger](PROGRESS.md). Record the starting commit and any pre-existing in-scope edits. Verify the prerequisite **artifacts and tests**, including changes since their recorded commits. A status word or an existing file alone cannot establish a prerequisite.
2. Name the follow-up, the outputs it consumes, the paths it owns, and the positive and failure cases that will show it works.
3. When a change touches a consumer contract, inspect the sibling declarations **and a caller** at the pinned revision in the [build profiles](../versions.md) or the [FieldCore handoff](../fieldcore_handoff.md). Use an exact Git object if the local branch differs. Record any newer revision deliberately adopted. Preserve behavior or document why the transport, device evidence or consumer requires an adaptation. Use the published SKU manuals for device semantics.
4. Work in this repo and use sibling repositories as read-only sources. With multiple agents, give them disjoint paths or a read-only review. The lead reconciles signatures, examples and test expectations and owns Git operations.

## Ownership

Scope the execution to the named output and the files or public interfaces identified in **Start**. If an earlier contract is broken, record the handoff that produced it, then fix and verify the in-scope dependency or mark the dependent acceptance item open. A follow-up does not reopen earlier handoffs. When it changes behavior that an earlier handoff recorded, record the prior result, the corrective revision and the reruns that supersede it. A single follow-up ends at its handoff. Physical rows can stay open by SKU and fixture while software advances.

| Layer | Responsibility |
| --- | --- |
| Portable library | Model profiles, exact request bytes and response validation, typed values, passive per-device observations. Build on a desktop with standard C++17 and caller-owned storage. |
| Bus owner | UART, direction pins, monotonic clock, request lifetime, one outstanding exchange, deadline, frame boundary, scheduling and retry policy for the entire shared bus. Applications feed complete results to the core. |
| Example application | Compose an owner with one or more explicit device bindings. The human CLI, machine client and periodic example use those public calls. Reporting a cached value requires zero bus traffic. |
| Bigger firmware | Owns profile selection, retries, measurement schedule, product-level health/freshness, persistence, UI, telemetry and recovery policy. The consumer proof lives in SEN059x. |

Keep public headers self-contained. Document units, evidence limits, preconditions, side effects, buffer capacities, time origin and lifetime on the declarations. Keep the core free of Arduino, ESP-IDF, FreeRTOS, pySerial, board pins, logging, polling loops and framework clocks. Carry raw words and Modbus exception details through the API. A valid frame proves a communication event. The publication of a particular kind of measurement also requires the correct request context and usable data.

The portable library and both full console examples expose four measurement reads, eight configuration reads and eight configuration writes on **each** SKU. Switch polarity, switch threshold and UART distance units have documented access even where the physical effect depends on another output mode. Test register access and physical mode behavior independently. Keep the small existing probes as read-only examples. A product binding may implement its own admitted subset. An example or core operation must not inherit that subset by accident.

## Verification and handoff

- Implement one usable slice through its normal entry point. Give each new codec, public result, owner transition or CLI action a positive case and a failure case that leaves state consistent. Preserve existing independent examples and manufacturer golden frames.
- Use the checks in [verification](../verification.md) that exercise the changed surfaces. Keep a record of the actual target, SDK, commit and outcome. Distinguish simulated traffic, compile/link checks and physical observations.
- Update [PROGRESS.md](PROGRESS.md) with the follow-up, status, output paths, tested commands, evidence commit and remaining open items, and update its row in the follow-up table. Link a longer report or keep raw evidence outside the library. Record any partial or blocked check next to the feature that needs it.
- Follow the user's Git scope. Without authorization for Git delivery, end with local changes and checks and report them. When the user authorizes delivery, commit the verified change with Conventional Commits, sync `main`, confirm the upstream commit and record CI on the exact final commit as the repository's CI policy requires. Preserve local user edits. Tagging, registry publication and changes to FieldCore-node are separate delivery decisions.
