# SEN059x console operator reference

Select the SKU from its part marking with `model SEN0591` (3 m) or `model SEN0592` (5 m). The default endpoint is address 1 at 115200 baud, 8N1. Use `help config set threshold` or substitute any setting key for its units, model limits and bus effects.

```text
Console
  help [command]                                List commands or explain one command. (alias ?)
  version                                       Show library and application identity. (alias ver)
  color [on|off]                                Show or change human output color.
  verbose [on|off]                              Show or change human diagnostics.
Target
  model [SEN0591|SEN0592]                       Show or select the sensor model.
  profile [standard|dfrobot-isolated]           Show or select the address policy.
  useaddr <address>                             Select the local slave address.
  host [baud <rate>]                            Show or configure the host UART.
Cached
  status                                        Show binding, bus owner and current operation.
  drv                                           Show the latest bus request and its results.
  health                                        Show communication health for the binding.
  stats                                         Show shared bus operation and transport counters.
  settings                                      Show desired and observed configuration.
  latest [processed|realtime|temperature|echo]  Show cached measurements. (alias sample)
Measurements
  read <processed|realtime|temperature|echo>    Read one measurement.
  watch <kind> <count> <interval_ms>            Schedule a finite series of reads.
Configuration
  config read <key|register>                    Read one setting.
  readbaud                                      Read the baud code and rate.
  readreg <register>                            Read one typed register.
Commissioning
  maintenance [on isolated|off]                 Show, grant or release one write.
  config set <key> <value> [confirm]            Preview or verify an addressed write.
  setaddr <address> [confirm]                   Alias for config set address.
  setbaud <rate> [confirm]                      Alias for config set baud.
  broadcast set <key> <value> [confirm]         Preview or send an isolated vendor write.
Block diagnostic
  readregs <start> <count>                      Read a contiguous raw block.
Jobs
  job status                                    Show the active or most recent operation.
  result [op]                                   Show the retained terminal result.
  cancel [op]                                   Stop the active operation. (alias stop)
Diagnostics
  diagnose                                      Check the addressed device. (alias diag)
  recover                                       Service host-side line recovery.
  selftest                                      Check six published Modbus vectors offline.
```

The configuration keys are `address`, `baud`, `polarity`, `threshold`, `angle`, `uart-unit`, `noise` and `range`. A write preview performs zero transfers. Confirm a write only on a physically isolated device after `maintenance on isolated`. The grant covers one write. An addressed write verifies with FC03 at the intended endpoint. For a baud change the owner first holds the wire for 100 ms after the ACK, because a SEN0592 ignored requests at the new rate for up to about 30 ms. A vendor send requires `profile dfrobot-isolated`. Use a separate addressed read for evidence of its effect.

A machine client attaches with `@1 session <nonce>`, choosing a new nonce on each attachment, then increments its request ID. Match the boot ID, session, request and operation on each accepted operation's terminal record. A successful live result has `code="OK"` and `data.disposition="Ok"`. `job status` and `result <op>` inspect pending or retained work without a transfer. [Schema and fields](cli-contract.md#machine-channel-for-the-host-runner)

## Recover after an uncertain write

Record the operation ID and last-known and intended endpoints while the
session is still available. Inspect these passive commands before sending
anything else on the sensor bus.

```text
result
settings
status
```

A completed FC06 transmission with a lost ACK can leave the earlier word
historical and the new word unconfirmed. For a change to address or baud,
both endpoints are candidates until a setting read establishes the link.

A request that ends without an attributable reply retires the wire. A
timeout result shows the cleanup `BUS_BUSY` "Wire settlement required". The
owner then keeps the wire reserved for a late-reply guard. The guard ends
20 ms after the terminal, plus the reply time and one RTU frame gap. A
request that timed out has already waited out the documented device maximum
after its TX drain: 750 ms for processed distance, 140 ms for each other
measurement word and 50 ms per configuration word or write, or one ranging
cycle for a marker. A request that ended earlier (cancel, disable, reset or
a short deadline) keeps the guard until the rest of that maximum has passed,
plus the reply time and one frame gap.
A complete attributable late reply inside the guard settles
the wire at once. Other bytes are discarded. After the guard the wire
settles on one frame gap of silence. The owner does this in its normal
service loop, so a silent timeout needs no controller restart or sensor
power cycle.

Before every transmission the owner discards unsolicited bytes and waits
for one frame gap of silence at the request's own baud. This includes an
attribution marker, the request that follows it and the readback after a
write's ACK or baud holdoff. The wait uses the request's own deadline. If
the line never quiets, that exchange ends at the deadline with zero
transfers. `stats` adds the discarded bytes to `discardedBytes`.

Settlement leaves the endpoint of the retired request, its address and
baud, quarantined. Requests to other endpoints proceed. Before the next
request to that endpoint, the owner sends one attribution marker. It is an
FC03 of real-time distance and temperature (`0x0101`, count 2). If a reply
of that length may still arrive late, the marker reads `0x0102` alone, and
if that length may also arrive, `0x0100` with count 3. The marker starts
one ranging cycle. The owner allows it 140 ms of device time, or 750 ms for
`0x0100`, within the waiting request's deadline. The console adds the
marker's budget to the deadline of a request to a quarantined endpoint. Only the marker's exact reply clears
the quarantine. A late exception does not. The owner discards the marker's
words and changes no sample, health record, setting or endpoint trust. If
the marker fails, the waiting request ends with `LINK_LOST` "Endpoint
attribution unresolved" and sends nothing of its own. The quarantine
remains for the next request.

A quarantine entry expires 1 s after the last failure at that endpoint.
When replies of all three marker lengths may still arrive late, no marker
is possible. Requests to that endpoint then end with `LINK_LOST`
"Endpoint attribution unresolved" and zero transfers until the entry
expires. The owner holds up to 16 quarantined endpoints and never drops a
live one. If all 16 are live, a newly retired wire stays reserved until one
expires.

A write's readback at a quarantined intended endpoint first sends the
marker. If the marker fails, the write keeps its FC06 transmission and ACK
and ends unverified. A deadline that ends during the 100 ms baud holdoff
likewise ends the write with its ACK and no readback.

| Passive command | Human output | Machine `data` field |
| --- | --- | --- |
| `status` | `Late-reply guard until <us> us, then the wire settles on a quiet line` | `guardUntilUs` (owner clock, or null) |
| `status` | `Attribution marker pending for address <address> at <baud> baud` | `quarantined` (array of `address` and `baud`) |
| `stats` | `discardedBytes`, `settlements`, `markers`, `markerFailures` | The same counter names |

`recover` runs the same settlement step on demand. It reports `BUS_BUSY`
"Late-reply guard or quiet line pending" until the wire settles and "Host
transport settled." afterwards. An application whose adapter can confirm
physical isolation can call `recoverIsolated()`. It settles a retired wire
at once and clears its quarantine, and on a settled wire it clears the
quarantine of each endpoint the adapter confirms. Both board adapters
decline that confirmation.

Only a transmitter fault, a TX drain that never completes, keeps the wire
unavailable. In that case stop the controller. On the isolated bench,
power-cycle the sensor and restart the controller on the settled link.
These board adapters cannot independently verify an external sensor reset.
Identify the model again and allow the one-second startup hold.

Settlement and the marker never confirm a setting or an endpoint. After a
lost address or baud ACK, both candidate endpoints remain and measurements
stay blocked until an addressed setting read resolves them.
Select the intended endpoint with `useaddr` or `host baud` if it differs
from the current selection. For an address from 248 through 254, select
`profile dfrobot-isolated` before `useaddr` if the board restarted in
`standard`. Issue an addressed `config read <key>` for the
affected register. For an attempted address change to 5 at unchanged baud,
select `useaddr 5` and run `config read address`. Compare the returned
word with the requested value. If the intended endpoint does not answer,
wait for the owner to settle that exchange before checking the last-known
endpoint on the isolated link. Stop if neither candidate can be established.
Restore recorded settings only from an established endpoint and check
restoration with addressed readback. A new read supplies its own evidence.
The original write result keeps its ACK and verification outcomes while
that result is retained.

A vendor send in `dfrobot-isolated` likewise needs a separate addressed read,
even when local TX completed normally. After the send the owner listens for
50 ms plus one reply time and then needs one frame gap of silence before
the deadline. The console budgets two frame gaps and 5 ms for this. A
SEN0592 acknowledged vendor writes about 13 ms after TX from its unicast
address before the change. A qualified FC06 echo appears as `Vendor reply:
FC06 echo from address <n> (diagnostic only)`, or in machine output as
`vendorReply=true` and `responderAddress`. Otherwise the result shows
`Vendor reply: none qualified`. Neither outcome verifies the setting. If
traffic continues until the deadline, the send fails and its unit's
previous unicast endpoint is quarantined like a silent request.
[Late-reply guard and marker](reference/protocol/Modbus_RTU_notes.md#receiving-a-reply-on-a-shared-bus) ·
[Arduino line recovery](../examples/01_basic_bringup_cli/README.md#uart-evidence-and-recovery) ·
[Native console wiring and startup](../examples/espidf_basic/README.md)

## Desktop transcript

The following lines are from one `human_terminal` session with a scripted
SEN0591. After `model SEN0591`, enter `read realtime` and wait for its
terminal result before `latest realtime`. Then read and preview the threshold.
The excerpt shows selected output lines verbatim.

```text
[I] realtime 0x0101, 751 mm, raw 0x02EF, sample generation 1, observed 725 ms, age 0 ms, valid, fresh
[I] Preview only, SEN0591, profile standard, addressed FC06 destination 1, threshold, register 0x0206, raw word 0x02EE (750 mm, switch-mode)
[I] Original endpoint address 1, 115200 bps, intended endpoint address 1, 115200 bps
[I] Preview uses zero transfers. With maintenance on isolated, append confirm for one addressed FC06 and an independent same-register FC03 at the intended endpoint. No ranging.
[I] Addressed FC06, word 0x02EE, verified=true
[I] FC06 ACK OK detail 0
[I] FC03 readback OK detail 0
```

A separate scripted loss of the address-write ACK produces the following
result fields.

```text
[I] Addressed FC06, word 0x0005, verified=false
[I] Endpoint at completion unconfirmed
[I] FC06 ACK TIMEOUT detail 0 Exchange deadline expired
[I] FC03 readback none
[I] Cleanup BUS_BUSY detail 0 Wire settlement required
```

These captures use the host dispatcher at source revision
`07f36d34afb7d4225809192b4db61efe511317e6`. The time and device responses
come from host fixtures. See the checkout's native build instructions for
`human_terminal` and `test_human_commissioning --transcript`.
[Native build](verification.md#native-c-and-consumer-fixtures) ·
[Host console runner and passive reconciliation](../examples/python/README.md)

The captured exchanges show a SEN0591 temperature watch, a retained sample after an injected drain error, and SEN0592 threshold commissioning through both write paths. Each scenario starts with a fresh scripted device and clock. [Dispatcher transcript excerpts](examples/cli-transcript.txt)

To replay the full human and machine transcripts after the native build, run the following from the repository root. On Windows, append `.exe` to both executable paths.

```sh
python test/native/test_machine_protocol.py .pio/sen059x-native/machine_parity .pio/sen059x-native/human_terminal --transcript
```
