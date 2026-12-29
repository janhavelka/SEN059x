# Architektura SEN059x a správa sběrnice RS485

## Přenosná knihovna

Veřejné rozhraní C++17 je v [include/SEN059x](../include/SEN059x/), implementace v [src](../src/). Knihovna sestavuje a ověřuje rámce Modbus RTU v paměti volajícího. Aplikace zajišťuje UART, řízení DE a /RE, čas, plánování a případné opakování požadavků.

Model `DeviceModel::SEN0591` nebo `DeviceModel::SEN0592` vyber podle označení čidla. Adresy měřicích registrů jsou společné. Model určuje mimo jiné povolené rozsahy vzdálenosti a konfigurace. [Mapa registrů](reference/protocol/registers.csv) · [Příklad v C++17](../README.md#c17-example)

Pro každé čidlo udržuj samostatný stav.

- `MeasurementCache` uchovává zvlášť poslední přijaté měření a poslední použitelnou hodnotu. Každé má vlastní čas dokončení.
- `Configuration` sleduje hodnoty nastavení a důvěryhodnost adresy a přenosové rychlosti. Po možném odeslání zápisu je předchozí hodnota historická.
- `DeviceHealth` sleduje komunikaci. Platná výjimka Modbus dokládá, že zařízení odpovědělo. `Stats` rozlišuje chyby pokusů, opakování a výsledky celých operací.

## Vlastník sběrnice v příkladech

[Scheduler](../examples/common/Scheduler.h) spravuje až čtyři vazby na zařízení. Na sběrnici může probíhat jen jedna výměna. Odpověď FC03 neobsahuje číslo počátečního registru, proto musí vlastník až do vyřízení odpovědi uchovat kontext požadavku. Čtení vzdálenosti spustí měření. Při volbě časového limitu počítej i s dobou měření a přenosu.

[Exchange](../examples/common/Exchange.cpp) před vysíláním vyčká na klid linky, sleduje dokončení vysílání a ověřuje přijatou odpověď. Po ztrátě odpovědi vlastník nejprve vyřeší opožděné bajty. Pokud po ochranné lhůtě a ztišení linky zařadí danou adresu a rychlost do karantény, po dobu 1 s od tohoto okamžiku vyžaduje před dalším adresovaným požadavkem pomocné čtení s odlišnou délkou odpovědi. Hodnoty z pomocného čtení zahodí. Postup předpokládá zachování pořadí odpovědí a omezenou dobu zpoždění. [Časování a obnova](reference/protocol/Modbus_RTU_notes.md#receiving-a-reply-on-a-shared-bus)

Shoda všech osmi bajtů FC06 s požadavkem sama neodliší odpověď čidla od místního echa. Konzole povolí jeden potvrzený zápis na izolované lince. Adresovaný zápis ověří samostatným čtením FC03 na cílové adrese a rychlosti. Po změně rychlosti čeká po potvrzení 100 ms. Po odeslání na `0xFF` musí obsluha hodnotu ověřit adresovaným čtením. [Postup obsluhy](operator-cli.md)

## Integrace s FieldCore-node

Výchozí rychlost 115200 Bd a formát 8N1 vyhovují [kontrole v dané revizi rodtester](https://github.com/janhavelka/FieldCore-node/blob/c40ea8341edf8d665460b902cafefbe857a7f73f/include/TunnelMonitor/rs485/Rs485OwnerTransaction.h). Rychlosti 4800, 14400 a 76800 Bd by vyžadovaly úpravu na straně aplikace.

[Testovací přípravky](fieldcore_handoff.md) ověřují dvě konkrétní revize rozhraní vlastníka sběrnice. Varianta `main` ukončuje příjem podle délky nebo přípony. Varianta `rodtester` navíc předává údaje o hranicích rámce a původu odpovědi. V obou případech jde o simulovaný přenos. Připojení knihovny do výsledného firmwaru FieldCore-node zůstává otevřené.

[Zkoušky na sběrnici](prompts/bench-shared-bus.md) proběhly až se třemi jednotkami SEN0592. [SEN0591](prompts/bench-sen0591.md) zatím nemá fyzické ověření.
