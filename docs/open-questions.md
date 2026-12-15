# SEN059x open questions

Use this register when selecting a bench fixture or defining how a product
will use SEN0591 and SEN0592. The [progress ledger](prompts/PROGRESS.md)
records the evidence so far. The planned bench procedures are in the
[SEN0591 follow-up](prompts/followup/F2-sen0591-bench-parity.md) and the
[shared-bus follow-up](prompts/followup/F3-shared-bus-bench.md), which also
carries the remaining SEN0592 rows.

## Choices for the bench or product owner

### Which bench run should come next?

On 12 December 2026, [F3 preflight](prompts/bench-shared-bus.md) found no
verified shared-bus inventory. The external application exercised four
simulated bindings in `C:/esp/build/sen059x-loop/f3-20261212-085205/`.
Physical recovery needs at least two identified heads. Acoustic comparisons
need four and a baseline for each. The earlier isolated SEN0592 record
cannot establish either result.

**Example.** One isolated SEN0592 has been through measurement and
commissioning runs. A product also needs the SEN0591, and a four-head
installation needs evidence that a single isolated unit cannot give. The
same addressed read can succeed on both models, so the SEN0592 results do
not describe the SEN0591.

| Option | Pros | Cons |
| --- | --- | --- |
| Repeat the isolated run on one SEN0591 | Settles that model's ACK rate, status words, block reads, exception behavior and persistence, and checks the ordered replies the attribution marker relies on. | Needs a marked SEN0591, a supply within 3.3–12 V and written authorization for each write and power cycle. |
| Qualify a shared bus with several heads | Exercises per-head attribution, recovery while healthy heads continue, and acoustic interaction in the intended geometry. | Needs several uniquely addressed heads, termination, bias and a single-head baseline. A SEN0591 head's recovery stays unqualified until its isolated run. |

Start with the sensor model intended for the first product. Identify each
unit by marking or installation record before the run.
[SEN0591 bench plan](prompts/followup/F2-sen0591-bench-parity.md) ·
[Shared-bus bench plan](prompts/followup/F3-shared-bus-bench.md)

### Which isolated commissioning changes can the bench qualify?

Commissioning means setting up the sensor before putting it on the shared
RS485 cable. Here its address and serial speed (baud rate) are the two
settings the controller must match to reach it.

**Example.** A unit starts at 115200 baud. A change to 9600 might take
effect even if the host misses the acknowledgment. A successful read at
9600 establishes the current endpoint. A separate restart observation is
needed to tell whether the setting survives loss of power.

| Option | Pros | Cons |
| --- | --- | --- |
| Read only on the available fixture | Collects measurement and baseline evidence while preserving the configuration. | Leaves settings writes, address and baud changes, and persistence open. |
| Change a setting that leaves address and speed unchanged | Changing the range on one isolated sensor, reading it back and putting the old value back tests setup over the existing link. | Leaves address and baud changes open. Needs permission to change and restore the selected setting. |
| Change the address or speed on an isolated sensor | Tests whether the controller can reach the new address or speed, whether it survives power loss, and whether the original settings can be restored. | Needs known original settings and a recovery plan. Requires permission for power cycling or commands that send without waiting for a reply if the campaign includes those cases. |

Begin with read-only evidence. Record which changes and restart tests are
allowed on the isolated unit before starting the commissioning run.
[SEN0591 bench plan](prompts/followup/F2-sen0591-bench-parity.md)

On 11 December 2026 one isolated SEN0592 went through all three options,
including all eight baud rates, vendor sends and a power cycle. The table
under [Questions that need evidence first](#questions-that-need-evidence-first)
records what it showed. The SEN0591 has not been through them. Raw logs are
archived outside the library in `C:/esp/build/sen059x-loop/hil-20261211/`.
[Bench results](prompts/PROGRESS.md) · [Archived SEN0592 observations](https://github.com/janhavelka/SEN059x/blob/9effb6c4315634e3c8ba804d8c26888727befb9a/docs/prompts/followup/F1-sen0592-bench-remediation.md#inputs)

### How fast does the application need fresh distance from each head?

**Example.** A controller polls four heads and shows a stale indicator
when readings get old. A slow processed-distance read holds the shared
exchange open, so the other heads wait even though their own requests
may be quick.

| Option | Pros | Cons |
| --- | --- | --- |
| Schedule real-time distance for regular updates | Shorter documented response estimates give the shared bus more time for other heads. | Each consumer needs evidence that the real-time output meets its stability and target-detection needs. |
| Schedule processed distance for regular updates | Preserves the device's processed output for every head with one simple schedule. | Longer requests can increase the worst-case reading age across the bus. The processing algorithm is unspecified. |
| Mix regular real-time reads with processed reads for the workflows that need them | Keeps both outputs available without scheduling a processed read for every head on every pass. | A processed request still occupies the bus until it settles. Check other heads' worst-case reading age during that slot. |

Set an acceptable reading age per head, then test the chosen scan at
target range with the actual number of heads. Use the broader documented
estimates for deadlines until the installation has suitable evidence.
[Measurement modes and timing](reference/measurement-and-configuration.md) · [Shared-bus owner](reference/protocol/Modbus_RTU_notes.md#receiving-a-reply-on-a-shared-bus)

### What spacing or placement is acceptable if adjacent heads interfere?

**Example.** Four heads point into the same work area. A head occasionally
reports a plausible distance to an adjacent reflector after its neighbour
has ranged. Correct Modbus framing alone cannot establish which physical
echo was received.

| Option | Pros | Cons |
| --- | --- | --- |
| Keep the mounting and space the ranging requests | Easy to vary on the bench and may reduce interaction. | Reduces scan rate. The manual gives no guaranteed spacing interval. |
| Alternate requests between heads that are acoustically separated | Gives nearby emitters more time apart without adding the same delay after every request. | Needs evidence that the chosen pairs can range consecutively. May offer no improvement if all heads face the same reflector. |
| Change emitter position or direction when mounting allows | Can reduce coupling and may allow shorter intervals. | Costs fixture changes and requires a new check of target geometry and coverage. |

Capture a single-head baseline and compare it with sequential tests on
the intended four-head geometry. Use the measured scan rate and target
coverage to choose. [Multidrop and acoustic bench plan](prompts/followup/F3-shared-bus-bench.md)

## Questions that need evidence first

| Open device behavior | Example and current handling | Ways to proceed and their limits |
| --- | --- | --- |
| Missing echo and subzero temperature | A head aimed outside its usable range returns a word, or a cold head returns an unfamiliar high temperature word. On one SEN0592 at range level 1, real-time distance `0x0101` and echo time `0x010A` returned `0xFFFD` when no echo arrived. The library reports that `0xFFFD` as `NoTarget` with no value. On 14 December the same unit at level 1 read an object at 417–421 mm on both distance registers, with usable echo times. That control passed. An afternoon attempt read 32 mm at level 1 with no status word, while, as the bench owner later reported, an object faced the sensor. On 15 December a SEN0592 lying face down on a table read 29–70 mm at level 5 with no status word, so a blocked face reads as a short distance. A no-target capture through the console is still pending. Related-model documents give `0xFFFE` for co-frequency interference. No unit has shown it. On every other model and register row, keep the raw word, reject out-of-rating distance and treat echo words `0xFFFD` and `0xFFFE` as out-of-profile status words. DFRobot gives temperature as unsigned 16-bit and the DYP A22 table also lists it as signed, so no temperature sign is assigned. | Repeat the range-level-1 capture on a SEN0591 with a target beyond 0.6 m. Ask the manufacturer for the encoding for the exact model and firmware. This may cover more configurations than a single unit, but only if the answer identifies the applicable variants. A focused capture with a known target, controlled no-return condition and calibrated cold reference proves what the tested unit emits. It needs a fixture, and other variants still need matching evidence. [Status words](reference/measurement-and-configuration.md#choosing-a-measurement) · [SEN0591 bench plan](prompts/followup/F2-sen0591-bench-parity.md) · [SEN0592 console capture](prompts/followup/F3-shared-bus-bench.md) |
| Reading several adjacent registers together and checking when they were measured | One Modbus request can ask for adjacent registers, for example processed distance, real-time distance and temperature. Keep that request for examining the returned values. A valid reply can still contain readings taken at different times. On one SEN0592, `0x0100` with counts 3 and 11 returned the expected words in order. A block that started in `0x0200`–`0x021F` returned the requested register only in its first word, so the library refuses such SEN0592 blocks before TX. SEN0591 blocks are unverified. | Use separate measurement requests if the application can accept readings from different times. This uses more exchanges. If values must refer to the same time, test the exact group of registers on each intended model and use a timing reference to check when they were measured. Neither model has that timing evidence yet. [Wire reference](reference/protocol/Modbus_RTU_notes.md#frame-layout) |
| Switch and UART behavior in RS485 units | A register readback confirms a switch threshold or UART-unit value. The four-wire RS485 pinout provides no observed switch output and the RS485 measurement units stay defined by the measurement register. | For an RS485-only product, check addressed readback and implement any required distance threshold or display conversion in the application using verified readings. This keeps those functions available over RS485 and adds application logic. If a physical switch or UART output is required, test an identified mode-capable part. It can verify the native behavior, including threshold equality, for that part and requires a different fixture if those signals are absent. [Configuration reference](reference/measurement-and-configuration.md#configuration-on-the-rs485-models) |
| Which speed the reply uses, and whether the settings survive power loss | The adapter might echo the command it just sent. That can look like the sensor's acknowledgement (ACK). A successful read at the new speed only shows the sensor uses that speed now. One SEN0592 acknowledged a baud write at the old speed. Of single probes 2, 10, 20, 30 and 50 ms after the acknowledgement, the first to answer at the new speed came at 50 ms at 4800 baud and at 10–30 ms at the faster speeds. The example owner waits 100 ms before its readback at the new speed. The same unit kept all eight changed settings through a power cycle, and its factory switch threshold read 2050 mm. | Repeat the baud probes, power cycle and factory reads on a SEN0591. Treat the persistence result and the 2050 mm threshold as unit-specific until other units or firmware agree. Read back at the new speed, then repeat after an authorized power cycle to check what the sensor kept. To find the ACK speed, capture traffic on the wire so the command echo and sensor reply can be distinguished. Verify restoration in either case. [SEN0591 bench plan](prompts/followup/F2-sen0591-bench-parity.md) · [Configuration observations](reference/measurement-and-configuration.md#configuration-on-the-rs485-models) |
| Exceptions, the `0xFF` destination and overlapping requests | A refused request may return an exception or nothing, and a late reply can be mistaken for a newer one. One SEN0592 sent no exception frame. Unknown registers, count 0, other function codes and a bad CRC produced silence. FC03 to `0xFF` came back from its unicast address. FC06 to `0xFF` was acknowledged about 13 ms later from the address in use before the write. Its replies arrived in request order. A request sent 2–3 ms into a settings exchange suppressed both replies. The example owner retires a silent request under a late-reply guard and resolves attribution with a marker read. | Repeat the raw captures on a SEN0591. The marker relies on ordered replies, which ten overlap probes on one SEN0592 support. Another model or firmware needs its own ordering evidence before a product relies on the same recovery. [Late-reply guard and marker](reference/protocol/Modbus_RTU_notes.md#receiving-a-reply-on-a-shared-bus) · [SEN0591 follow-up](prompts/followup/F2-sen0591-bench-parity.md) |
| A constant short reading after power-up | Once after a power cycle, one SEN0592 reported a constant 41 mm with zero variance over 60 reads while its face was clear. The reading cleared when the sensor was moved. On 14 December, on a switched 12 V supply, the same unit read 32–33 mm with an echo of 184–189 µs after each of five power cycles. Its bench owner later reported an object facing the sensor during those cycles. Once it was removed, five more cycles of that unit and a second SEN0592 gave no constant or short reading; the face was not inspected and the scene was not recorded. The value lies inside the rated range, so the library publishes it. Whether the 11 December reading had a physical cause is unknown. | Before blaming the sensor for a constant short reading, check the face and the space in front of it. If it recurs with a clear face, show that the reading follows a target placed in range, then cycle the power again. Record the raw words, echo time, supply measured at the sensor, face condition and time since power-up. An application can add a plausibility check, such as comparing processed and real-time distance or watching for zero variance. [Archived SEN0592 observations](https://github.com/janhavelka/SEN059x/blob/9effb6c4315634e3c8ba804d8c26888727befb9a/docs/prompts/followup/F1-sen0592-bench-remediation.md#inputs) · [Recurrence check](prompts/followup/F3-shared-bus-bench.md) |

Record any observed result with the SKU, firmware or visible device
identification, settings, fixture and raw evidence in the follow-up's
entry in the progress ledger.
[Manufacturer cross-check](reference/README.md#manufacturer-cross-check) · [Progress and evidence](prompts/PROGRESS.md)
