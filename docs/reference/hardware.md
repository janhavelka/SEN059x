# SEN0591 and SEN0592 hardware and installation

Identify the SKU before connecting power. A 24 V supply is within the SEN0592 rating and exceeds the SEN0591 maximum. The two sensors answer the same measurement registers. [SEN0591 specification](https://wiki.dfrobot.com/sen0591/) · [SEN0592 specification](https://wiki.dfrobot.com/sen0592/) · [Register map](protocol/registers.csv)

| Manufacturer rating | SEN0591 (3 m) | SEN0592 (5 m) |
| --- | --- | --- |
| Supply voltage | 3.3–12 V | 3.3–24 V |
| Rated distance, nearest to farthest target | 20–3000 mm | 30–5000 mm |
| Detection angle, English and Chinese storefront specifications | 30–60° | Horizontal 40–65°, vertical 60–80° |

DFRobot lists operating current ≤10 mA and a power-on delay ≤1000 ms for both sensors. Its SKU sheets give no peak current during an acoustic burst. Both enclosures are rated IP67. DFRobot specifies −25 to +65 °C and 65–80% RH for operation, and −30 to +80 °C and 65–90% RH for storage. [SEN0591 product](https://www.dfrobot.com/product-2728.html) · [SEN0592 product](https://www.dfrobot.com/product-2729.html)

One SEN0592 on a switched 12 V supply (bench, 14 December 2026) put bytes on the RS485 pair at every switch-on in six captures. A single `0x00` byte came first, possibly a line transient. About 554 ms after switch-on followed an unsolicited 14-byte ASCII string, `V1.0.13_A21_R4`, received at the configured 115200 baud. One more byte followed each switch-off. With two SEN0592 on one switched rail, only one string arrived per switch-on. The example board adapter reported a UART receive error with both single bytes in the bench application, and two receive paths timed them differently. A raw-frame tool delivered the `0x00` at about 18 ms and timed the switch-off byte once, at 1.57 s. The adapter found the `0x00` buffered 2 ms after switch-on and the switch-off byte at 225–250 ms. Their wire times need an analyser. The unit answered an address read transmitted about 123–126 ms after switch-on, before the string. On a shared bus these bytes can overlap another head's exchange. The example owner discarded them before its next request, except once when the switch-off byte arrived inside an exchange and ended it with `IO`. One head answered a request sent 2 ms after its supply was switched off. So an application that switches sensor power must handle the power-on interval itself, because the owner sees an outage only through a failed request. The SEN0591 has not been observed. [Bench record](../prompts/bench-shared-bus.md#afternoon-switched-12-v-supply-s4-s2-retry-and-address-2) · [Two heads](../prompts/bench-shared-bus.md#evening-two-heads-on-one-bus-m1-and-whole-rail-interruptions)

## Measurement limits

Both DFRobot specifications give the accuracy as `1 + (S × 0.3%) cm` and omit the definition of `S` and the test conditions. Dianyingpu's related A22 and A21 family sheets use the same expression, define `S` as measured distance, and describe a 50 × 60 cm flat carton facing the sensor at 25 °C and 65% RH. That test is documented for the DYP families. Its applicability to a delivered SEN0591 or SEN0592 remains unconfirmed. [DFRobot SEN0591](https://www.dfrobot.com.cn/goods-3751.html) · [DFRobot SEN0592](https://www.dfrobot.com.cn/goods-3752.html) · [DYP A22, §1.5 note 3](https://www.dypcn.com/uploads/A22-Datasheet1.pdf#page=5) · [DYP A21, §1.5 note 3](https://www.dypcn.com/uploads/A21-Datasheet-231128.pdf#page=6)

DFRobot gives an overall output response time of 15–750 ms for both SKUs. For a read deadline, use the selected register and range setting, then allow for time on the bus. [SEN0591 specification](https://wiki.dfrobot.com/sen0591/) · [SEN0592 specification](https://wiki.dfrobot.com/sen0592/) · [Measurement times and range settings](measurement-and-configuration.md)

For a SEN0591 installation, size the detection zone using the rated distance above. The highest range setting has a larger nominal value. For SEN0592, check which beam axis the source describes before using its angle to plan coverage. [Range settings](measurement-and-configuration.md#response-times-and-range-levels) · [SEN0592 beam specifications](measurement-and-configuration.md#beam-angle-and-power-supply-noise)

DFRobot describes filtering ultrasound from other emitters. The product documents give no guaranteed cross-sensor immunity, minimum spacing or firing interval for adjacent heads. For obstacle detection, check the installed geometry with small targets, angled surfaces, dust and nearby emitters. The supplied sources establish no personnel-protection rating. The project treats these sensors as supplementary inputs where safety depends on detecting a person. [SEN0591 product](https://www.dfrobot.com/product-2728.html) · [SEN0592 product](https://www.dfrobot.com/product-2729.html) · [Original project application notes, p. 4](SEN059x_reference.pdf#page=4)

## Wiring

| Wire on either sensor | Connection |
| --- | --- |
| Red | Positive supply within the SKU rating |
| Black | Ground / supply return |
| White | RS485 A |
| Yellow | RS485 B |

Connect the data pair to an RS485 transceiver between the sensor and the MCU UART. Match A/B against the adapter pinout. Both Chinese storefronts and the English SEN0592 storefront spell the interface “RS4585” in their introductions. Their specification tables and wiring diagrams identify RS485. [SEN0591 wiring](originals/dfrobot/SEN0591_arduino_wiring.webp) · [SEN0592 wiring](originals/dfrobot/SEN0592_arduino_wiring.webp) · [SEN0591 China store](originals/dfrobot/SEN0591_product_CN.html) · [SEN0592 China store](originals/dfrobot/SEN0592_product_CN.html) · [SEN0592 English store](https://www.dfrobot.com/product-2729.html)

DFRobot's product photos show four individually terminated leads on the SEN0591 and an inline cable coupling before the four leads on the SEN0592. Use the wire colours above at the host end. DFRobot's documents give no connector series or cable length. [SEN0591 cable](originals/dfrobot/SEN0591_cable.jpg) · [SEN0592 cable](originals/dfrobot/SEN0592_cable.jpg)

On a non-isolated multidrop bus, provide a common reference, terminate the two physical ends of the trunk, and apply bias at one location if the network needs it. The sensor manuals leave internal termination and bias unspecified. Both Arduino examples use a DFR0259 shield and set the serial monitor to 115200 baud. [Modbus Serial Line V1.02, §§3.3.2 and 3.4](originals/modbus/Modbus_over_serial_line_V1_02.pdf#page=22) · [Shield switches and sample behavior](protocol/Modbus_RTU_notes.md#receiving-a-reply-on-a-shared-bus)

The [F3 preflight record](../prompts/bench-shared-bus.md) of 12 December
2026 covers an offline ESP32-S3 build and simulated traffic. No heads or
shared wiring could be verified. The installation, recovery and acoustic
tests remain open. Local build and simulation evidence is in
`C:/esp/build/sen059x-loop/f3-20261212-085205/`.

## First SEN0592 bench session

1. Check the physical SKU marking and connect one sensor to one RS485 controller. A regulated 5 V bench supply is within both SKU ratings. Measure it across red and black at the sensor, connect white to A and yellow to B, and provide a common reference for a non-isolated link. Keep sensor supply voltage off the controller's UART pins. Wait at least one second after powering the sensor. [SEN0592 ratings and harness](https://wiki.dfrobot.com/sen0592/) · [ESP32-S3 wiring](../../examples/espidf_basic/README.md)
2. Start a new sensor at address 1, 115200 baud, 8N1. Use the actual address and baud if it has been commissioned. Send one `0x03` read of register `0x0101`, which starts a measurement and returns a word in millimetres. At address 1 the request is `01 03 01 01 00 01 D4 36`. The published 751 mm reply is a reference example. Compare live readings with a measured target within the 30–5000 mm rating. [SEN0592 Modbus reference](https://wiki.dfrobot.com/sen0592/docs/19640)
3. Use either the board console or the direct probe below for a given run. Record the SKU marking, fixture, measured supply, adapter, termination and echo behavior, serial settings, target geometry and reference distance, build identity and capture resolution. Wait for each result before starting the next read. [Bench results](../prompts/PROGRESS.md) · [Remaining SEN0592 rows](../prompts/followup/F3-shared-bus-bench.md)

For an auto-direction USB–RS485 adapter, disconnect any board controller and
substitute the adapter's port for `COM16`. The trace shows the request bytes
accepted by the host serial API and the response bytes observed before the
read completed or timed out. A successful read also prints `host_elapsed` in
seconds. Use an analyzer for on-wire bytes, actual drain, DE/RX handover and
frame timing.

```sh
python examples/python/sen059x_probe.py --port COM16 --model SEN0592 --address 1 --baud 115200 --mode realtime --trace
```

At the board console, send `model SEN0592` and then `read realtime`. For the
remaining measurements use `read processed`, `read temperature` and `read echo`.
Read `address`, `baud`, `polarity`, `threshold`, `angle`, `uart-unit`, `noise`
and `range` individually with `config read <key>` before any commissioning.
The documented factory range is level 5. Record the actual word. A separate
`readregs 0x0100 3` request checks a measurement block. Record the returned
words or actual error. On SEN0592 the console refuses multi-word
configuration spans such as `readregs 0x0205 2` with zero transfers, because
a bench unit returned only the first requested word. [Factory settings and units](measurement-and-configuration.md#configuration-on-the-rs485-models) · [Operator commands](../operator-cli.md)

Use the checked-in SEN0592 console replay to rehearse the first read without a
serial port. It returns 751 mm from the scripted dispatcher response. One
SEN0592 has completed readback and isolated commissioning on the bench. The
SEN0591 run and multidrop observations remain physical work. [Offline replay](../../README.md#first-sensor-read) · [SEN0591 bench plan](../prompts/followup/F2-sen0591-bench-parity.md) · [Multidrop campaign](../prompts/followup/F3-shared-bus-bench.md)

## Mechanical dimensions and panel openings

All dimensions below are in millimetres. The outline drawings describe the sensor. Use the separate panel drawing for the opening and its tolerances.

### SEN0591

| Feature | Drawing dimensions |
| --- | --- |
| Sensing face and element spacing | 31 ±0.2 × 16 ±0.2, on 15 ±0.2 centres |
| Housing | 33 ±0.3 × 18 ±0.3, overall depth 22.5 ±0.2 |
| Mounting flange | 47 ±0.3 across ears, thickness 2 ±0.2 |
| Flange holes | Two Ø3 ±0.2 on 40 ±0.2 centres |
| Front offsets | Face projects 4 ±0.2 from housing, 10 ±0.2 from front of flange |
| Panel opening | Obround 31.2 ±0.2 × 16.2 ±0.2, end arcs on 15 ±0.2 centres |
| Panel thickness | 1–4 |

The flange-hole spacing and the panel-opening dimensions come from separate drawings. Dianyingpu's A22 family datasheet reproduces both views and their tolerances with a dated drawing title block. [Sensor outline](originals/dfrobot/SEN0591_dimension.jpg) · [Chinese outline](originals/dfrobot/SEN0591_outline_CN.png) · [Panel drawing](originals/dfrobot/SEN0591_mounting.png) · [DYP A22 datasheet, §1.6](https://www.dypcn.com/uploads/A22-Datasheet1.pdf#page=6) · [DYP A22 mechanical drawing](originals/dyp/A22-Mechanical-Dimensions.pdf)

### SEN0592

The sensing face measures 51.5 × 26.5 with the two elements on 25 centres. From the front face, allow 27 to the back of the housing and 31.25 to the cable exit, plus clearance for the cable. The rear view marks 50.6 × 26.16 across the profile and the side view marks 47.4 across the housing. The outline gives nominal dimensions. [Dimension drawing](originals/dfrobot/SEN0592_dimension.jpg) · [Chinese front and rear views](originals/dfrobot/SEN0592_outline_CN_1.png) · [Chinese side view](originals/dfrobot/SEN0592_outline_CN_2.png)

| Panel profile in the SEN0592 drawing | Overall opening | Detail |
| --- | --- | --- |
| Plain obround (left) | 49.5 (+0.1/−0.2) × 24.5 (+0/−0.2) | End arcs on 25 ±0.3 centres |
| Notched (right) | 49.16 (+0.1/−0.2) × 24.75 (+0/−0.2) | Main opening height 23.4 ±0.3, end radius 11.7. Tabs in the outline measure 5 ±0.3 across the long edges and 3.8 ±0.3 across the ends. Reference spacing 25 ±0.3. |

Both sections show a 3–5 panel thickness and R0.6 on both edges of the opening. DFRobot publishes both profiles on the same sheet without assigning either to a hardware revision or beam setting. Match the physical housing to the drawing before cutting a panel. [SEN0592 panel drawing](originals/dfrobot/SEN0592_mounting.png) · [Manufacturer installation section](https://wiki.dfrobot.com/sen0592/docs/19640)

For a CAD model, the rear view also marks radii R13.25 and R11.2, an inner height of 22.38 and retaining details 4 and 2.8 wide. The side view locates features 2, 2.9 and 17.3 from the front face. Use the dimension arrows in the original views to locate each feature. [Rear view](originals/dfrobot/SEN0592_outline_CN_1.png) · [Side view](originals/dfrobot/SEN0592_outline_CN_2.png)

The rear view carries the mark `DYP-A21-A`. It also appears on Dianyingpu's A21 family outline, shared by several angle and output variants. This identifies the drawing family. DFRobot gives no DYP ordering code or firmware revision for either SKU. [DFRobot rear view](originals/dfrobot/SEN0592_outline_CN_1.png) · [DYP A21 mechanical drawing](originals/dyp/A21-Mechanical-Dimensions.pdf) · [Source inventory](source_links/ORIGINAL_SOURCES.md)
