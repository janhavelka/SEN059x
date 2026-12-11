# Modbus RTU on SEN0591 and SEN0592

## Serial settings and addressing

Both sensors ship at **115200 baud, 8 data bits, no parity, 1 stop bit, address 1**. Configure the UART for this 8N1 format. The generic Modbus serial guide specifies even parity by default and two stop bits when parity is omitted. DFRobot explicitly specifies one stop bit for these devices. [SEN0591 parameters](https://wiki.dfrobot.com/sen0591/docs/19645) · [SEN0592 parameters](https://wiki.dfrobot.com/sen0592/docs/19640) · [Serial Line V1.02, §2.5.1](../originals/modbus/Modbus_over_serial_line_V1_02.pdf#page=12)

Use a unique address in **1–247** on a shared bus. DFRobot lists 1–254 as configurable and names `0xFF` as broadcast. Standard Modbus reserves 248–255 and assigns address 0 to broadcast writes, which have no reply. The supplied probes use unicast. The manuals describe no reply behavior at either broadcast address. [SEN0591 register 0x0200](https://wiki.dfrobot.com.cn/SKU_SEN0591_Ultrasonic_Ranging_Sensor_3m) · [SEN0592 register 0x0200](https://wiki.dfrobot.com.cn/SKU_SEN0592_Ultrasonic_Ranging_Sensor_5m) · [Serial Line V1.02, §§2.1–2.2](../originals/modbus/Modbus_over_serial_line_V1_02.pdf#page=7)

On one SEN0592 (bench, 11 December 2026), FC03 to `0xFF` was answered with the device's own unicast address in byte 0. FC06 to `0xFF` was acknowledged about 13 ms after TX from the unicast address in use before the write. After an address change from 5 to 1, the reply began `05 06 02 00 00 01`. The example owner treats a vendor FC06 as an isolated, unverified send. After TX drain it listens for 50 ms plus one 8-byte reply time, then waits for one RTU closure of silence. A closed, gap-free, device-origin, CRC-valid 8-byte echo of the sent register and value from a unicast address is reported only as a diagnostic with that address. The setting still needs an addressed read. Address 0 was not tested, and SEN0591 behavior at `0xFF` is unobserved. [SEN0592 observations](../../prompts/followup/F1-sen0592-bench-remediation.md#inputs) · [Vendor send tests](../../../test/native/test_scheduler_vendor.cpp)

## Frame layout

Each row gives a whole RTU frame in transmission order. `A` is the device address in one byte. `reg`, `count`, `value` and each returned word occupy two bytes, high byte first. Use the hexadecimal register address directly from the [register map](registers.csv).

| Transaction | Fields on the wire | Frame size |
| --- | --- | --- |
| FC03 read request | `A 03 reg count CRClo CRChi` | 8 bytes |
| FC03 successful reply | `A 03 byteCount words… CRClo CRChi` | 5 + 2 × count bytes. A one-word read returns 7. |
| FC06 write request and successful reply | `A 06 reg value CRClo CRChi` | 8 bytes each. The reply echoes the written register and value. |
| Exception reply | `A 83 exceptionCode CRClo CRChi` for FC03, or `A 86 exceptionCode CRClo CRChi` for FC06 | 5 bytes |

FC03 defines counts of 1–125 consecutive holding registers in the standard. The device manuals demonstrate one-word reads. They give no device-specific block-read guarantee across registers or gaps. The standard lists exception codes 1 (function), 2 (address), 3 (value), and 4 (device failure) for FC03/06. DFRobot provides no example of an exception returned by these SKUs. [Application Protocol V1.1b3, §§6.3, 6.6, 7](../originals/modbus/Modbus_Application_Protocol_V1_1b3.pdf#page=15)

On one SEN0592 (bench, 11 December 2026), a multi-word FC03 that starts in `0x0200`–`0x021F` returned the requested register only in its first word. Later words were measurement values or zero: `0x0205`×2 returned `[1, 663]`, `0x0200`×2 returned `[1, 0]` and `0x021A`×6 returned `[1, 562, 559, 260, 0, 0]`. Measurement blocks were coherent: `0x0100`×3 returned processed distance, real-time distance and temperature, and `0x0100`×11 continued with zeros and then echo time at `0x010A`. For SEN0592 the library therefore rejects multi-word reads that start in `0x0200`–`0x021F` before transmission. It keeps every configuration singleton and the `0x0100`–`0x0102` spans. SEN0591 keeps every documented contiguous span. Its block behaviour is unverified. [Register map](registers.csv) · [Read codec](../../../include/SEN059x/ReadCodec.h)

The same SEN0592 never sent an exception frame. An undocumented register, a count of 0, FC01, FC04, FC2B and a request with a bad CRC each produced silence. The library still validates exception frames. In the example owner such a request ends as a timeout and passes through the late-reply guard described below. SEN0591 exception behavior is unobserved.

CRC-16/MODBUS covers the address through the last data byte. Start at `0xFFFF`, XOR each byte into the low byte of the accumulator, then right-shift eight times, XORing `0xA001` whenever the outgoing bit is one. Send the low CRC byte first. DFRobot’s Arduino helper swaps the final accumulator for its comparison with the received pair. [Serial Line V1.02, Appendix B](../originals/modbus/Modbus_over_serial_line_V1_02.pdf#page=39) · [SEN0591 sketch](https://wiki.dfrobot.com/sen0591/docs/19646) · [SEN0592 sketch](https://wiki.dfrobot.com/sen0592/docs/19641)

### Published examples and corrections

The [six manufacturer frame pairs](modbus_vectors.csv) appear in the same order in both Chinese manuals. Each row records the published request and reply plus its decoded value. They are documentation examples. Their CRCs can be reproduced offline. [SEN0591 CN, examples 1–6](https://wiki.dfrobot.com.cn/SKU_SEN0591_Ultrasonic_Ranging_Sensor_3m) · [SEN0592 CN, examples 1–6](https://wiki.dfrobot.com.cn/SKU_SEN0592_Ultrasonic_Ranging_Sensor_5m)

- Both languages label the write-layout headings `03`. The device function table, write examples 4 and 6, and Modbus §6.6 establish `06`.
- In both English editions, example 4 drops the high byte of the new address value from both request and reply. The Chinese editions print all eight bytes with the same CRC. The reply shown uses the old device address. Example 6 similarly echoes a baud-rate write but gives no evidence of the baud rate used to send that acknowledgement. One SEN0592 sent it at the old rate and then briefly ignored the new rate. [Baud change observations](../measurement-and-configuration.md#configuration-on-the-rs485-models) · [SEN0591 EN](https://wiki.dfrobot.com/sen0591/docs/19645) · [SEN0592 EN](https://wiki.dfrobot.com/sen0592/docs/19640) · [Application Protocol V1.1b3, §6.6](../originals/modbus/Modbus_Application_Protocol_V1_1b3.pdf#page=19)

## Wire time and measurement time

DFRobot gives the same eight single-packet durations in all four SKU and language editions. It leaves the packet length unspecified. The three right-hand columns give the actual serialization time for the frames above, calculated as `1000 × bytes × 10 / baud` for 8N1. The row numbers 1–8 in the manuals are table positions. [Baud configuration codes](registers.csv) · [SEN0591 timing table](https://wiki.dfrobot.com/sen0591/docs/19645) · [SEN0592 timing table](https://wiki.dfrobot.com/sen0592/docs/19640)

| Baud | DFRobot single packet, ms | 8-byte request / FC06 reply, ms | 7-byte FC03 reply, ms | 5-byte exception, ms |
| ---: | ---: | ---: | ---: | ---: |
| 4800 | 16 | 16.667 | 14.583 | 10.417 |
| 9600 | 8 | 8.333 | 7.292 | 5.208 |
| 14400 | 5.6 | 5.556 | 4.861 | 3.472 |
| 19200 | 4 | 4.167 | 3.646 | 2.604 |
| 38400 | 2.4 | 2.083 | 1.823 | 1.302 |
| 57600 | 1.6 | 1.389 | 1.215 | 0.868 |
| 76800 | 0.8 | 1.042 | 0.911 | 0.651 |
| 115200 | 0.6 | 0.694 | 0.608 | 0.434 |

At 76800 baud even a seven-byte response takes longer than the published 0.8 ms. Size a read deadline for the actual request and reply, sensor response, turnaround and end-of-frame detection. Four sequential real-time reads at the general 140 ms upper estimate already use 560 ms of sensor time. Four processed reads at 750 ms use 3 s before serial and scheduling overhead. DFRobot gives no SKU-specific execution time for a configuration write. [Measurement times and range settings](../measurement-and-configuration.md#response-times-and-range-levels)

On one SEN0592 at 115200 baud, settings reads replied about 6–7 ms after the request and FC06 acknowledgements about 13 ms after it. At 4800 baud a real-time read completed about 142 ms after TX started. These are single-unit observations. The example owner keeps its 50 ms allowance per configuration word or write and the table 1 measurement maxima. The DYP datasheets state that the module enters a low-power state after 5 s without an instruction and that waking adds 12 ms in UART-controlled mode. This is untested on RS485. [SEN0592 bench evidence](../measurement-and-configuration.md#sen0592-bench-evidence) · [A21 datasheet](https://www.dypcn.com/uploads/A21-Datasheet-231128.pdf)

At or below 19200 baud, the RTU guide requires at least 3.5 character times of silence between frames. A gap exceeding 1.5 character times inside a frame makes it incomplete. Above 19200 baud, the guide recommends fixed timers of 750 µs (inter-character timeout) and 1.750 ms (inter-frame gap). These timers govern frame boundaries once bytes are exchanged. [Serial Line V1.02, §2.5.1.1](../originals/modbus/Modbus_over_serial_line_V1_02.pdf#page=13)

## Receiving a reply on a shared bus

Keep one request outstanding. Retain its device address, function, register and quantity or written value. Validate the complete frame, CRC and expected address/function. For FC03, check that the returned byte count is twice the requested word count. For FC06, compare the echoed fields and account for local adapter echo. Check exceptions as five-byte frames before decoding a normal reply. [Application Protocol V1.1b3, §§6.3, 6.6, 7](../originals/modbus/Modbus_Application_Protocol_V1_1b3.pdf)

FC03 replies omit the starting register. Two one-word replies from the same sensor can therefore look identical on the wire even when their units differ. After a timeout, let the bus owner settle the outstanding exchange and handle a late frame before issuing a new request. Retrying a distance read can start another measurement. After a lost write acknowledgement, verify the setting at the expected endpoint before issuing another write. [FieldCore-node ownership notes](../../ARCHITECTURE.md)

On one SEN0592 (bench, 11 December 2026), replies arrived in request order. A second request sent 5–600 ms into a processed or real-time read was ignored or answered after the first reply. In ten overlap probes no older reply followed a newer one. A request sent 2–3 ms into a settings read or write suppressed both replies. A request sent 20 ms after one to an absent address was answered normally. SEN0591 ordering is unobserved. [SEN0592 observations](../../prompts/followup/F1-sen0592-bench-remediation.md#inputs)

The example bus owner keeps one request outstanding. A transmitted request that ends without an attributable reply or exception retires the wire. The owner then proceeds in three steps. [Bus owner](../../../examples/common/Scheduler.h) · [Recovery tests](../../../test/native/test_scheduler_recovery.cpp)

1. **Late-reply guard.** The owner keeps the wire reserved from the retirement time, the later of the terminal and the end of TX drain. The guard adds the documented device maximum for each retired word (750 ms for processed distance, 140 ms for the other measurements, a 50 ms owner allowance per configuration word or write), the reply serialization time and one RTU closure. This is owner policy, not an attribution bound. Inside the guard, a complete, gap-free, device-origin reply or exception that validates against the fully transmitted addressed FC03 or FC06 settles the wire at once and is discarded. A late reply to a marker also clears its quarantine. Other bytes are discarded and counted.
2. **Settlement.** After the guard the wire settles once TX has drained, DE is in receive, the RX FIFO is empty and one closure of silence has passed. Before every transmission the owner applies the same check. It discards unsolicited RX, counts it and waits for one closure of silence. The wait counts as queue time, so a request whose deadline passes first ends as queue expiry with zero TX. A TX drain that never completes keeps the wire unavailable.
3. **Attribution marker.** A settled wire that received no attributable reply leaves the retired endpoint, its address and baud, quarantined. Requests to other endpoints proceed. Before the next request to the quarantined endpoint the owner sends one FC03 marker whose reply length differs from any reply that may still arrive late. It reads real-time distance and temperature (`0x0101`, count 2, 9-byte reply), else `0x0102` (7 bytes), else `0x0100`, count 3 (11 bytes). If all three lengths may still arrive, it uses `0x0101` with count 2 again. At address 1 the first marker is `01 03 01 01 00 02 94 37`, the frame in DFRobot's SEN0754 sample. Only the marker's exact reply clears the quarantine. Because replies arrive in order, that reply shows that earlier replies from the endpoint have passed. The marker starts one ranging cycle. Its words are discarded and never update samples, health, settings or endpoint trust. A marker that ends without its reply keeps the quarantine and retires the wire under the same guard. The waiting request then ends with `LINK_LOST` "Endpoint attribution unresolved" and no transfer of its own.

Settlement, the guard and the marker never confirm a setting or an endpoint. After a lost address or baud acknowledgement, both candidate endpoints remain until an addressed setting read resolves them. A vendor send retires and settles the same way but quarantines no endpoint. When an adapter confirms physical isolation, `recoverIsolated()` settles the wire at once and clears the quarantine. Both example board adapters decline that confirmation. The marker relies on ordered replies, which only the SEN0592 has shown. [SEN0754 sample](https://wiki.dfrobot.com/sen0754/docs/24696) · [Commissioning tests](../../../test/native/test_scheduler_commissioning.cpp)

### Timing in DFRobot’s Arduino sketches

Both sketches wait 100 ms before each request, send one FC03 read of `0x0101`, then wait 10 ms before reading the UART. They read the address, function and byte count separately, then the final four bytes together. Each of those four receive calls starts its own 500 ms timer. The outer loop retries until a seven-byte reply passes the checks. After printing a successful result the sketch waits another 500 ms. These delays describe the demo’s polling rate. The register tables supply the device response times. [SEN0591 sketch](https://wiki.dfrobot.com/sen0591/docs/19646) · [SEN0592 sketch](https://wiki.dfrobot.com/sen0592/docs/19641)

DFRobot uses a 5 V DFR0259 shield in AUTO direction mode. Set its RUN/COMPILE switch to OFF for upload and ON for operation. On the Uno, the example sends both binary requests and printable distances through the same UART. The last request byte `0x36` displays as the character `6`, visible before “Distance” in the shared example screenshot. The timestamp spacing there is roughly 0.70–0.75 s between printed results. For a multidrop installation, send console output on a separate interface and give each bus transaction a deadline. [Shield specification](../originals/dfrobot/DFR0259_overview.html) · [Manufacturer’s serial monitor](../originals/dfrobot/SEN059x_arduino_result.webp)
