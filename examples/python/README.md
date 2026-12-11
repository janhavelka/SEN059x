# Python příklady pro SEN059x

## Konzole příkladového firmwaru

Ze základního adresáře repozitáře lze bez dalších balíčků přehrát zaznamenanou relaci. Druhý příkaz uloží stejný výsledek jako JSON.

```sh
python examples/python/sen059x_console.py --replay test/fixtures/console-smoke.txt
python examples/python/sen059x_console.py --replay test/fixtures/console-smoke.txt --json > smoke.json
```

Záznam vznikl ve skutečném dispečeru `machine_parity` se simulovaným UART a hodinami. Každý řádek souboru obsahuje příkaz a přesné přijaté bajty konzole zapsané jako JSON řetězec. Po přihlášení a výběru SEN0592 vrátí `read realtime` 751 mm za 10 ms. Výpis uvádí identitu firmwaru a knihovny, desku, relaci, druh testu a zdroj dat.

Pro živé spojení nahraď `COM7` portem konzole desky a zvol model podle označení senzoru. Arduino nebo ESP-IDF firmware na desce přitom zůstává jediným řadičem sběrnice RS485.

```sh
python -m pip install pyserial
python examples/python/sen059x_console.py --port COM7 --command "model SEN0591" --command "read realtime" --timeout 2 --json > run.json
```

`sen059x_console.py` i `sen059x_live.py` nastaví signály DTR a RTS do neaktivního stavu ještě před otevřením portu konzole. Výchozí otevření v pyserial oba signály aktivuje. Na ESP32-S3 s nativní USB konzolí (USB-Serial-JTAG) to desku restartuje, změní identifikátor spuštění `boot` a zruší výběr modelu. S neaktivními signály deska pokračuje v běžícím firmwaru. Pro záměrný restart použij tlačítko reset na desce. Sonda `sen059x_probe.py` pro USB–RS485 adaptér ponechává výchozí chování pyserial, protože některé adaptéry řídí signálem RTS směr přenosu.

Každý příkaz má vlastní časový limit v sekundách od zahájení zápisu do konečné odpovědi. Přijetí operace samo o sobě nepotvrzuje měření. Při ztrátě spojení nebo chybějící odpovědi může být účinek neznámý. Pokud má předchozí JSON výpis jeden takový požadavek, po obnovení spojení spusť pasivní kontrolu s novou relací:

```sh
python examples/python/sen059x_console.py --port COM7 --reconcile run.json --json
```

Klient se dotáže na `job status` a při známé původní generaci také na `result <op>`. Vyhodnotí pouze uložený výsledek se shodnou původní identitou. U zápisu ověří také způsob adresování, klíč a požadovanou hodnotu. V obnoveném výsledku uvádí pole `command` název příkazu z firmwaru a pole `data` jeho parametry a výsledek. Při restartu nebo přepsání výsledku zůstane účinek neznámý.

Pro zrušení probíhající práce z Pythonu použij `job = client.wait(client.start("read realtime"), admission=True)`. Pokud má `job.op` a stále čeká na výsledek, `client.command(f"cancel {job.op}")` vrátí potvrzení řídicího příkazu a `client.wait(job)` vrátí výsledek původní operace. [Protokol konzole](../../docs/cli-contract.md#machine-channel-for-the-host-runner)

## Offline kampaň obou konzolí

Z kořene repozitáře spusť následující příkaz s Pythonem 3.9+, CMake, Ninjou a překladačem C++17.

```sh
python test/native/run_fault_campaign.py
```

Příkaz sestaví dva hostitelské programy a přehraje příkazy pro SEN0591 i SEN0592. Arduino používá stejnou aplikaci s identitou verze 3.3.12 a 3.3.11. Nativní aplikace ESP-IDF používá vlastní adaptér se simulovaným UART. Jednu část lze vybrat pomocí `--suite addressed`, `vendor`, `blocks` nebo `faults`.

Výsledky jsou v `.pio/runner-host/campaign.jsonl`. Řádek `case` odkazuje na číslovaný `transcript` s příkazy, skutečným výstupem konzole a odeslanými rámci při každém kroku. Čísla kroků začínají jedničkou. Každý přepis uvádí hostitelský program, revizi zdrojů a stav pracovního stromu. Sestavení firmwaru a výsledky na fyzických senzorech se evidují zvlášť. [Profily sestavení](../../docs/versions.md) · [Ověřovací příkazy](../../docs/verification.md) · [Stav ověření](../../docs/prompts/PROGRESS.md)

## Jedna operace na připojeném senzoru

Pro autorizovanou zkoušku použij konzolový port desky, označení konkrétního senzoru, jeho aktuální adresu a rychlost. Následující příklady ukazují **tři samostatné volby**. Nahraď údaje skutečným zapojením a ulož výstup JSONL. Zápis vyžaduje jediný fyzicky izolovaný senzor a `--isolated`.

```sh
python examples/python/sen059x_live.py --port COM7 --fixture bench-1 --model SEN0592 --address 1 --sensor-baud 115200 --isolated commission threshold 750
python examples/python/sen059x_live.py --port COM7 --fixture bench-1 --model SEN0592 --address 1 --sensor-baud 115200 --isolated vendor baud 9600
python examples/python/sen059x_live.py --port COM7 --fixture bench-1 --model SEN0592 --address 1 --sensor-baud 115200 block 0x0100 3
```

`commission` nejprve adresně načte a zaznamená původní hodnotu. Zobrazí plán, vydá jedno potvrzení a ověří výsledek čtením stejného registru. Při změně adresy nebo rychlosti proběhne ověření na novém koncovém bodě. `vendor` vyšle jeden FC06 na adresu 255. Výsledek přenosu má neověřený účinek. Následuje samostatný adresovaný dotaz. Pokud se hodnota změnila, obě sady ji vrátí adresovaným zápisem s novým potvrzením a ověří původní hodnotu. Při nejistém výsledku se běh zastaví. Před dalším zápisem zkontroluj v záznamu `lastVerified`, `original` a `pendingChange` a zjisti aktuální stav zařízení. Uchování hodnoty po vypnutí vyžaduje samostatné pozorování.

`block` čte pouze výslovně zvolený souvislý úsek. Čtení úseku se vzdáleností může spustit měření. Jeden úspěšný výsledek popisuje připojenou jednotku a vybraný rozsah registrů.

## Přímý test přes USB–RS485

Pro samostatnou sondu odpoj řadič desky od sběrnice a připoj senzor k USB–RS485 adaptéru. Z kořene repozitáře použij jeho vlastní port:

```sh
python examples/python/sen059x_probe.py --port COM16 --model SEN0592 --address 1 --mode realtime --trace
```

Následující příklady předpokládají aktuální adresář `examples/python`.

Na PC s Python 3.9+ `pip install pyserial`. Senzor napájej ze samostatného zdroje v rozsahu dané varianty, signály A/B připoj na USB–RS485 adaptér. Některé adaptéry mohou mít opačné označení A/B – ověřit dokumentaci.

```
python sen059x_probe.py --self-test
python sen059x_probe.py --port COM16 --model SEN0592 --address 1 --mode all
python sen059x_probe.py --port /dev/ttyUSB0 --model SEN0591 --address 1 --mode realtime
```

Sonda posílá jednoslovné dotazy FC03 na adresy 1–247. Spusť ji jako jediného vlastníka nečinné sběrnice až po dokončení předchozího měření. Po připojení napájení vyčkej alespoň sekundu.

Pro měření zadej v `--model` variantu podle označení zařízení. Oba modely používají pro čtení stejné adresy registrů. Režim `all` odebírá jednotlivé hodnoty postupně. Sonda zachová původní slovo. Označí vzdálenost mimo rozsah zvoleného modelu a teplotu mimo doložené neznaménkové kódování nebo krok 0,5 °C. [Měření teploty a chybějící echo](../../docs/reference/measurement-and-configuration.md#choosing-a-measurement)

Volba `--trace` vypíše bajty přijaté sériovým rozhraním počítače k odeslání a bajty přijaté z adaptéru. Pro změření okamžiku odvysílání, přepnutí směru a časování přímo na sběrnici použij analyzátor. [První měření se SEN0592](../../docs/reference/hardware.md#first-sen0592-bench-session)

`--timeout` omezuje jeden dotaz včetně zápisu, měření, příjmu a mezery na konci rámce. Adaptér USB může doručit jednu odpověď v několika dávkách. Sonda proto počká na všech 7 bajtů odpovědi nebo 5 bajtů výjimky. Pak kontroluje přebytečné bajty po dobu 3,5 znaku 8N1 do 19200 Bd včetně, při vyšší rychlosti 1,75 ms. Skutečnou prodlevu mezi jednotlivými znaky na vodičích nelze z časů USB dávek spolehlivě určit. Chyba přenosu ukončí běh před dalším dotazem. [Časování Modbus RTU](../../docs/reference/protocol/Modbus_RTU_notes.md#wire-time-and-measurement-time)

## Poznámka o směrování

USB–RS485 adaptér obvykle řídí vysílací směr automaticky. Pokud používáš vlastní UART+transceiver na MCU, musíš řídit signály DE a /RE s přihlédnutím k úplnému odeslání rámce; viz PlatformIO příklad.
