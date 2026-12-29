# Measurement and configuration

The [register map](protocol/registers.csv) covers all 12 addresses in the
SEN0591 and SEN0592 manuals. Each address is the hexadecimal address carried
in the Modbus request and holds one unsigned 16-bit word. The model columns
give approximate response times for measurements and allowed settings or
level mappings for configuration. The access column follows DFRobot's two
register tables. Identify the SKU from the device or installation record,
since both SKUs use the same addresses. [SEN0591 register tables](https://wiki.dfrobot.com/sen0591/docs/19645) · [SEN0592 register tables](https://wiki.dfrobot.com/sen0592/docs/19640)

## Choosing a measurement

Reading processed distance, real-time distance or echo time starts a ranging
cycle. A sequence of individual reads therefore samples the target at
different times. Both Chinese manuals say that `0x0100` applies an
algorithm before returning distance. They describe `0x0101` and
`0x010A` as a single measurement per request. The algorithm and number
of samples used for the processed distance are unspecified. The Arduino
sketches use `0x0101` for the faster distance reading. [SEN0591 Chinese table 1](https://wiki.dfrobot.com.cn/SKU_SEN0591_Ultrasonic_Ranging_Sensor_3m) · [SEN0592 Chinese table 1](https://wiki.dfrobot.com.cn/SKU_SEN0592_Ultrasonic_Ranging_Sensor_5m) · [DFRobot sketches and frame handling](protocol/Modbus_RTU_notes.md#receiving-a-reply-on-a-shared-bus)

For temperature, the published example gives a positive reading and shows
the scaling. The manuals give a response time for this register but leave
the sampling instant and any synchronization with distance unspecified.
A subzero reading needs a capture at a known temperature to
establish how the device encodes the sign. Both DFRobot tables give an
unsigned 16-bit word. The related DYP A22 interface table lists `0x0102`
both as unsigned and as signed, and a third-party copy of the A21 interface
document (not archived here) lists it as signed.
[DYP A21 interface copy](https://robu-prod-media.s3.ap-south-1.amazonaws.com/uploads/2024/12/DYP-A21-Output-Interfaces-Keila.pdf) Keep the raw word when investigating it.
[Family temperature types](source_links/ORIGINAL_SOURCES.md#dianyingpu-family-documents) · [DFRobot response examples](protocol/modbus_vectors.csv) · [SEN0591 Chinese manual](https://wiki.dfrobot.com.cn/SKU_SEN0591_Ultrasonic_Ranging_Sensor_3m) · [SEN0592 Chinese manual](https://wiki.dfrobot.com.cn/SKU_SEN0592_Ultrasonic_Ranging_Sensor_5m)

Neither model's manual lists a missing-echo or status word for distance or
echo time. On 11 December 2026 one SEN0592 at range level 1, with a target
at about 600 mm, returned `0xFFFD` in 4 of 8 real-time distance reads
(`0x0101`) and 2 of 8 echo reads (`0x010A`). Its three processed distances
were 611, 627 and 637 mm. On 14 December, the
same unit at level 1 read an object at 417–421 mm. All 8 processed, 24
real-time and 24 echo words were usable, with no status word. That
in-range control is still unpaired. That afternoon it read 32 mm with an
echo of 184 µs at level 1, and 32–33 mm with 184–189 µs at level 5, with no
status word. The bench owner later reported an object facing the sensor
during those reads. So no capture yet has a confirmed empty field inside the
level. For the related
SEN0754, which uses the same register map, DFRobot documents `0xFFFD` as
"no object detected" and `0xFFFE` as co-frequency interference for
`0x0100`, `0x0101` and `0x010A`. A third-party copy of a Chinese DYP-A22
specification carries the same note. The DYP A21/A22 English datasheets
mention only `0xFFFE`. The library reports `NoTarget` only for SEN0592
`0x0101` and `0x010A` word `0xFFFD`. On every other model and register row
it treats echo words `0xFFFD` and `0xFFFE` as out-of-profile status words,
not durations. Distances keep their rating check, which already rejects
both words. Other echo words remain durations. SEN0591 status words are
unobserved. [SEN0754 registers](https://wiki.dfrobot.com/sen0754/docs/24696) · [Register map](protocol/registers.csv)

Once after a power cycle, the same SEN0592 reported a constant 41 mm with
zero variance over 60 reads and an echo time of 235 µs while its face was
clear. The reading cleared when the sensor was moved. The cause is unknown.
The word lies inside the rated range, so the library publishes it as a
usable distance. [SEN0592 bench evidence](#sen0592-bench-evidence)

## Response times and range levels

Table 1 qualifies each of the four measurement response times as approximate
and dependent on the range. For SEN0592, the two editions give different
minimum times for processed distance, temperature and echo time. The upper
estimates agree. The product-level output response time starts at 15 ms.
For temperature and echo time, the English register tables for both models
and the Chinese SEN0591 table start at 5 ms. Use the figures for the
requested register and allow for serial transmission when scheduling a read.
[Register map](protocol/registers.csv) · [Product specifications](hardware.md) · [Packet durations](protocol/Modbus_RTU_notes.md#wire-time-and-measurement-time) · [SEN0592 English table 1](https://wiki.dfrobot.com/sen0592/docs/19640) · [SEN0592 Chinese table 1](https://wiki.dfrobot.com.cn/SKU_SEN0592_Ultrasonic_Ranging_Sensor_5m)

SEN0591 also gives approximate distance response times for each value of
`0x021F`. Use the model's entry in the register map for the distance
associated with each level. DFRobot rates the SEN0591 to 3 m and describes
level 4 as approximately 3.5 m. Usable performance beyond the rating is
unverified. SEN0592 lists a distance for each level and gives timing only
by measurement register. [SEN0591 product rating](https://www.dfrobot.com/product-2728.html) · [SEN0591 English table 2](https://wiki.dfrobot.com/sen0591/docs/19645) · [SEN0591 Chinese table 2](https://wiki.dfrobot.com.cn/SKU_SEN0591_Ultrasonic_Ranging_Sensor_3m) · [SEN0592 table 2](https://wiki.dfrobot.com/sen0592/docs/19640)

| SEN0591 range level | Real-time distance, ms | Processed distance, ms |
| ---: | ---: | ---: |
| 1 | 15–80 | 190–500 |
| 2 | 20–90 | 230–550 |
| 3 | 25–100 | 250–600 |
| 4 | 35–110 | 280–650 |

For SEN0591, even the longest times in this level table (110 ms real-time,
650 ms processed) fall below the general upper estimates in table 1
(140 ms and 750 ms respectively). DFRobot gives no test conditions to
explain the difference. Use the broader table 1 figures when a late reply
would affect the next bus transaction. [SEN0591 English tables 1 and 2](https://wiki.dfrobot.com/sen0591/docs/19645) · [SEN0591 Chinese tables 1 and 2](https://wiki.dfrobot.com.cn/SKU_SEN0591_Ultrasonic_Ranging_Sensor_3m)

For SEN0592, the related DYP A21 interface supplement repeats the SEN0591
timing pairs at levels 1–4. At level 5 it gives 40–140 ms real-time and
320–750 ms processed. On one SEN0592 at 115200 baud, real-time reads took
about 19, 70, 86, 96 and 115 ms at range levels 1–5. Processed reads took
about 150, 425, 495, 540 and 630 ms. At level 1 the processed read was
faster than the documented 190 ms minimum. At level 5, temperature and echo
reads took the full cycle of about 110 ms. These single-unit times are
observations, not limits. The example owner keeps the table 1 maxima for
its deadlines. [A21 range-level table](https://www.dypcn.com/uploads/A21-Output-Interfaces-231128.pdf#page=12) · [SEN0592 bench evidence](#sen0592-bench-evidence)

## Beam angle and power-supply noise

For SEN0592, register `0x0208` lists a single angle and two dual-angle
values, horizontal and vertical. The English register table omits the
word “horizontal” at levels 2 and 4. The Chinese table names both axes
at every level. Both tables give about 45° horizontal at level 1. The
English and Chinese storefronts give a horizontal range beginning at 40°.
The Chinese wiki overview separately gives 30–60° without specifying
an axis. The manuals leave the relationship between the single- and
dual-angle descriptions unexplained. [SEN0592 English table 2](https://wiki.dfrobot.com/sen0592/docs/19640) · [SEN0592 Chinese overview and table 2](https://wiki.dfrobot.com.cn/SKU_SEN0592_Ultrasonic_Ranging_Sensor_5m) · [English storefront](https://www.dfrobot.com/product-2729.html) · [Chinese storefront](https://www.dfrobot.com.cn/goods-3752.html)

DFRobot gives the same supply examples for noise suppression register
`0x021A` on both models. The manuals describe progressively greater effects
on the beam angle but give no direction or magnitude for the change.
[SEN0591 table 2](https://wiki.dfrobot.com/sen0591/docs/19645) · [SEN0592 table 2](https://wiki.dfrobot.com/sen0592/docs/19640)

| Level | Supply or operating condition |
| ---: | --- |
| 1 | Battery supply |
| 2 | High-frequency supply noise, such as USB power |
| 3 | USB supply over a longer cable |
| 4 | Switching power supply |
| 5 | Switching supply with additional environmental interference. DFRobot discourages routine use. |

## Configuration on the RS485 models

- **Address and baud rate.** Use one addressed device when changing either
  setting. The address-change example acknowledges at the original address.
  Both Chinese editions give all eight baud codes for `0x0201`. Both
  English editions end the list at the erroneous entry `0x0005: 10`.
  The Chinese tables give 19200 bps for this code. The packet-duration
  table numbers its rows independently. Examples 5 and 6 confirm the
  mapping for 9600 baud. DFRobot states that the register takes effect
  immediately, but the examples leave the baud rate used for the write
  acknowledgement unspecified. On one SEN0592 the acknowledgement arrived
  at the old rate. At 115200 the driver delivered it 12.4–13.5 ms after drain. The unit then
  ignored requests at the new rate for a short time. On 14 December 2026
  that unit ran 64 trials. Each started from a rate verified by addressed
  read and made one controlled change. It sent one probe 2, 10, 20, 30 or
  50 ms after the ACK. Each trial listened 200 ms and read back at the new
  rate before the next. The offset is measured from the UART driver's
  delivery of the ACK on one 1 µs MCU clock. Delivery lags the ACK's last
  stop bit by about one character at the old rate: 0.1 ms at 115200, 2.3 ms
  at 4800. The probes started 40–45 µs after the nominal offset. Changes
  from 115200 first answered at 50 ms at 4800 (30 ms failed 3/3), 30 ms
  at 9600 (5/5) and 14400, 20 ms at 19200, 38400 and 57600, and 10 ms at
  76800. A change to 115200 answered at 10 ms (4/4) and 20 ms (2/2). At
  2 ms it answered 4/5 times from 4800, where the ACK alone lasts 16.7 ms,
  and 0/21 from faster rates. Every other offset ran once. On 11 December
  a 4800 probe about 35 ms after ACK delivery answered, after the tool's
  closure wait. These figures bound one unit's readiness on a 2–50 ms grid
  and are not a dead time. A third-party SEN0591 driver waits 50 ms before using a new
  rate. After a qualified ACK of a rate change, the example owner holds the
  wire with DE in receive for 100 ms (`BAUD_SWITCH_HOLDOFF_US`) before its
  verification read at the new rate. An address change at an unchanged
  baud verifies without the holdoff. Verify the new link by
  reading at the new settings. The SEN0591 acknowledgement rate and
  switching delay are unobserved. [SEN0591 Chinese examples 4–6](https://wiki.dfrobot.com.cn/SKU_SEN0591_Ultrasonic_Ranging_Sensor_3m) · [SEN0592 Chinese examples 4–6](https://wiki.dfrobot.com.cn/SKU_SEN0592_Ultrasonic_Ranging_Sensor_5m) · [Reference frames](protocol/modbus_vectors.csv) · [Community drivers](source_links/registry-survey.md) · [Owner holdoff](../../examples/common/Scheduler.h)
- **Persistence and factory words.** DFRobot specifies neither power-cycle
  persistence nor a factory switch threshold. The 11 December SEN0592
  report described all eight changed settings as persistent. The log shows
  address 5, 9600 baud, polarity 0, threshold 1234 mm, angle 2, UART unit 1,
  noise 3 and range 4. It lacks a marked power cycle and a second complete
  set of changed values for comparison. Restoration matched the initial
  readings of address 1, baud code 9, polarity 1, threshold 2050 mm, angle 4,
  UART unit 0, noise 1 and range 5. Later trials confirmed that two heads
  kept their new addresses across a power cycle. Read each unit's settings
  before relying on them. SEN0591 persistence and factory threshold remain
  unobserved. [Log review](../prompts/bench-sen0591.md#commissioning-and-previous-bench-evidence) · [SEN0592 bench evidence](#sen0592-bench-evidence)
- **Switch output.** Registers `0x0205` and `0x0206` specify polarity and
  a distance threshold in switch mode. The Chinese SEN0591 table resolves
  the duplicated lower bound in English. The 30 mm minimum switch threshold
  on SEN0591 is above the device's 20 mm minimum rated measuring distance.
  The defined polarity applies strictly below the threshold. The manuals
  leave the output at equality unspecified. The RS485 pinouts show only
  supply, ground, A and B. [SEN0591 English table 2](https://wiki.dfrobot.com/sen0591/docs/19645) · [SEN0591 Chinese table 2 and pinout](https://wiki.dfrobot.com.cn/SKU_SEN0591_Ultrasonic_Ranging_Sensor_3m) · [SEN0592 Chinese table 2 and pinout](https://wiki.dfrobot.com.cn/SKU_SEN0592_Ultrasonic_Ranging_Sensor_5m)
- **UART output units.** DFRobot limits `0x0209` to the automatic and
  controlled UART output modes. For UART output in microseconds, DFRobot
  specifies the same echo-time conversion as `0x010A`. Decode each RS485
  measurement using its own unit in table 1. The manuals provide no command
  to select UART or switch mode on the four-wire RS485 sensor. [SEN0591 tables 1 and 2](https://wiki.dfrobot.com/sen0591/docs/19645) · [SEN0592 tables 1 and 2](https://wiki.dfrobot.com/sen0592/docs/19640)

## SEN0592 bench evidence

On 11 December 2026 one marked SEN0592 was connected to an ESP32-S3 board
through a transceiver with DE and /RE tied together, initially at address 1
and 115200 baud 8N1. A person stood about 0.4–0.7 m from the sensor.
[Archived SEN0592 observations](https://github.com/janhavelka/SEN059x/blob/9effb6c4315634e3c8ba804d8c26888727befb9a/docs/prompts/followup/F1-sen0592-bench-remediation.md#inputs)

The [12 December 2026 archive review](../prompts/bench-shared-bus.md#what-the-isolated-archive-shows)
found that the later level-1 series on the isolated SEN0592 spanned
608–622 mm with a median of 615 mm. The target distance was uncalibrated.

On 14 December 2026 the same unit ran alone on its ESP32-S3 board, first
on 5 V and then on a 12 V supply switched by a GPIO. After the switch to
12 V that afternoon every distance read gave 32 or 33 mm, with echoes of
184 or 189 µs. That covers 700 raw distance reads and 100 echo reads over
five power cycles, and the console reads at levels 1 and 5. Earlier that
day it had read 417–421 mm. The bench owner later reported an object
facing the sensor during those reads. After removing it, the bench owner
joined a second SEN0592 to the bus and the switched rail. Five more power
cycles then read both heads. Each head got 60 real-time, 60 processed,
20 echo, 5 temperature and 20 more real-time reads per cycle. The second
head's reads started 55 s after switch-on. Neither head stayed on one word over a cycle's first 60
real-time reads or read a short distance, and all 1650 replies were valid,
with no status word. The scene, face and supply at the heads were not
recorded.

After each switch-on a `rawfw3` image delivered a `0x00` byte at about
18 ms and the unsolicited ASCII string `V1.0.13_A21_R4` at about 554 ms.
With two heads only one string arrived. One more byte followed each
switch-off. `rawfw3` timed it once, at 1.57 s, and otherwise found it
unread at the next request. The repository's board adapter, in a bench
application, saw that byte with a UART receive error 225–250 ms after
switch-off. It found the `0x00` buffered 2 ms after switch-on, so the wire
times of both single bytes remain open. The unit answered an address read
transmitted about 123–126 ms after switch-on. It was moved to address 2
and kept it through a power cycle. The controlled no-target comparison,
reference accuracy and wire timing remain open.
[14 December record](../prompts/bench-shared-bus.md#14-december-2026--isolated-sen0592) ·
[Evening, two heads](../prompts/bench-shared-bus.md#evening-two-heads-on-one-bus-m1-and-whole-rail-interruptions)

On 15 December three SEN0592 heads answered at addresses 1, 2 and 3
after a rail power cycle. The second head retained its new address 3.
The [three-head record](../prompts/bench-shared-bus.md#15-december-2026--three-heads-m2-m3-and-faster-recovery)
covers separate bindings, recovery and acoustic observations. The SEN0591
needs its own run. [SEN0591 bench plan](../prompts/followup/F2-sen0591-bench-parity.md) · [Remaining SEN0592 rows](../prompts/bench-shared-bus.md#physical-rows)
