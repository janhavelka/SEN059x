# PlatformIO ESP32-S3 UART/RS485 proof of concept

Příklad je read-only program pro SEN0591/SEN0592. Se SEN0592 byl ověřen 11. 12. 2026 na HIL desce (prostředí `sen059x-probe-usb-rs485`), se SEN0591 zatím ne. Používá default 115200/8N1/slave=1 a registr `0x0101`. Předpokládá RS485 half-duplex transceiver s DE a /RE elektricky spojeným na jediný GPIO (vysoká úroveň = vysílání).

Podle skutečné desky nastav `board`, RX, TX a DE. Výchozí GPIO16/17/4 jsou uvedené ve [společném profilu](../arduino-primary.ini). Připoj VCC/GND podle modelu a RS485 A/B na oddělený transceiver. Bez transceiveru nelze připojit RS485 vedení přímo na ESP32.

Následující příkazy pro PlatformIO Core 6.2.0 spouštěj z adresáře `examples/platformio-esp32/`.

```sh
pio run
pio run -t upload
pio device monitor
```

Z kořene repozitáře lze tentýž příklad sestavit příkazem `pio run -e esp32-s3-devkitc-1`. Ve Windows ověř verzi příkazem `.\scripts\pio.cmd --version`. Pokud se liší, spusť sestavení ze samostatné instalace Core 6.2.0.

Pro desku s RSTX na GPIO16, RSDEN na GPIO17 a RSRX na GPIO18 použij z kořene repozitáře
`pio run -e sen059x-probe-usb-rs485 -t upload --upload-port COM18`. Výpis vzdálenosti
je na nativním USB portu desky (`pio device monitor --port COM18 --baud 115200`).

Po zapnutí program vyčká 1200 ms a poté čte aktuální vzdálenost v mm. Každému dotazu vyhradí 1200 ms včetně přenosu a čekání na ticho po posledním bajtu. Přijatou výjimku Modbus vypíše až po ověření délky rámce, adresy a CRC.

Po každém pokusu vyčká 500 ms. Výrobce u registru `0x0101` uvádí pro oba modely přibližně 15–140 ms. Před dalším dotazem program zahodí dříve přijaté bajty a ověří 1,75 ms klidu. Pokud v této době přijde další bajt, dotaz odloží na další interval. Mimořádně pozdní odpověď doručená až po novém dotazu se od nové odpovědi nedá odlišit. [Časování a formát odpovědi](https://github.com/janhavelka/SEN059x/blob/main/docs/reference/protocol/Modbus_RTU_notes.md) · [Doby měření](https://github.com/janhavelka/SEN059x/blob/main/docs/reference/protocol/registers.csv)

Příklad obsluhuje UART i směr přenosu sám. Spusť jej jako jediného vlastníka sběrnice. Ve sdílené instalaci zajišťuje obě úlohy vlastník sběrnice ve FieldCore-node.
