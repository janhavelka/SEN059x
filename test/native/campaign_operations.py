"""Three-profile console cases with independent table words and per-command owner traffic."""
from test_arduino_parity import BAUD_RATES
from test_machine_protocol import Script, fixture_rows, read_reply, records, replay_row, request, rtu

# The three contiguous configuration pairs. On the SEN0592 bench only the first word of a
# configuration block was the requested register, so its console refuses them before TX.
# The SEN0591 keeps them (unverified).
SEN0592_REFUSED_CONFIG_BLOCKS = (0x0200, 0x0205, 0x0208)


def report(emit, case, script, start, end, register, expected, actual):
    emit(case, script, start, end, register, expected, actual)
    assert actual == expected, (case, expected, actual)


def matrix_case(profile, sku, row, golden, vendor, emit, alias=None):
    script, live, done, guards, verification = replay_row(
        profile.executable, row, golden, sku, vendor, False, clock_start_ms=1000,
        reply_delay_ms=profile.delay_ms, operator_command=alias)
    reg, word = (int(row[key], 0) for key in ("register", "word"))
    name = (alias or row["human_command"]).removesuffix(" confirm")
    if vendor:
        name = name.replace("config set", "broadcast set")
    data = script.answer(live, done)["data"]
    if guards:
        preview, refused = guards
        report(emit, name + " preview", script, preview, preview, reg, {"requested": word},
               {"requested": script.answer(preview)["data"]["requested"]})
        denial, = records(script.output[refused])
        report(emit, name + " without maintenance", script, refused, refused, reg,
               {"code": "DISALLOWED"}, {"code": denial["code"]})
        expected = dict(requested=word, observed=None if vendor else word, acknowledged=not vendor,
                        verified=not vendor, effectUncertain=vendor, transfers=1 if vendor else 2)
        actual = {field: data[field] for field in expected}
    else:
        expected = {"raw": word}
        actual = {"raw": data.get("sample", data)["raw"]}
    report(emit, name, script, live, done, reg, expected, actual)
    if verification:
        start, end = verification
        report(emit, name + " separate read", script, start, end, reg, {"raw": word},
               {"raw": script.answer(start, end)["data"]["raw"]})


def vendor_values(sku):
    high = 3000 if sku == "SEN0591" else 5000
    levels = 4 if sku == "SEN0591" else 5
    values = {
        "address": (5, *range(248, 255)), "threshold": (30, 750, high),
        "polarity": (0, 1), "angle": range(1, 5), "noise": range(1, 6), "range": range(1, levels + 1),
    }
    for key, words in values.items():
        for word in words:
            yield key, str(word), word
    for word, rate in enumerate(BAUD_RATES, 2):
        yield "baud", str(rate), word
    yield "uart-unit", "mm", 0
    yield "uart-unit", "us", 1


def refusals(profile, sku, suite, emit):
    script = Script(profile.executable, True, sku)
    checks = []

    def refuse(cmd, reg, code):
        checks.append((cmd, script.command(cmd), reg, code))

    # Grant on an identified endpoint so a permission failure cannot mask an invalid value.
    script.command("config read address")
    script.reply(read_reply(1, 1))
    script.command("maintenance on isolated")
    if suite == "blocks":
        spans = ["0x0101 3", "0xffff 2", "0x0100 0", "0x0100 126"]
        if sku == "SEN0592":
            spans += [f"0x{reg:04x} 2" for reg in SEN0592_REFUSED_CONFIG_BLOCKS]
        for args in spans:
            refuse("readregs " + args, int(args.split()[0], 0), "INVALID_CONFIG")
        for addr in (0, 255):
            refuse(f"useaddr {addr}", None, "INVALID_CONFIG")
        refuse("broadcast readregs 0x0100 1", 0x0100, "INVALID_CONFIG")
    else:
        for addr in (0, 255):
            refuse(f"config set address {addr} confirm", 0x200, "ILLEGAL_VALUE")
        for addr in range(248, 255):
            refuse(f"config set address {addr} confirm", 0x200, "DISALLOWED")
            refuse(f"useaddr {addr}", None, "INVALID_CONFIG")
        refuse("broadcast set address 7 confirm", 0x200, "DISALLOWED")
        script.command("profile dfrobot-isolated")
        script.command("maintenance on isolated")
        threshold, level = (3000, 4) if sku == "SEN0591" else (5000, 5)
        for reg, key, values in ((0x200, "address", (0, 255)), (0x201, "baud", (9601,)),
                                 (0x205, "polarity", (2,)), (0x206, "threshold", (29, threshold + 1)),
                                 (0x208, "angle", (0, 5)), (0x209, "uart-unit", ("cm",)),
                                 (0x21a, "noise", (0, 6)), (0x21f, "range", (0, level + 1))):
            for value in values:
                refuse(f"broadcast set {key} {value} confirm", reg, "ILLEGAL_VALUE")
        for addr in (0, 255):
            refuse(f"useaddr {addr}", None, "INVALID_CONFIG")
        refuse("broadcast read threshold", 0x206, "INVALID_CONFIG")
    script.run()
    assert script.tx == [(115200, request(1, 3, 0x200, 1))]
    for cmd, step, reg, code in checks:
        terminal, = records(script.output[step])
        assert terminal["phase"] == "done" and not script.tx_at[step]
        report(emit, cmd + " refused", script, step, step, reg,
               {"code": code, "op": None}, {k: terminal[k] for k in ("code", "op")})


def raw_span(profile, sku, reg, count, outcome, emit):
    script = Script(profile.executable, True, sku)
    script.command("read temperature")
    script.reply(read_reply(1, 300))
    script.command("config read threshold")
    script.reply(read_reply(1, 100))
    before = script.command("latest")
    settings = script.command("settings")
    cmd = f"readregs 0x{reg:04x} {count}"
    live = script.command(cmd)
    words = [0x4100 + reg + i for i in range(count)]
    if outcome == "TIMEOUT":
        # Table-1 bounds: processed, realtime and temperature plus the owner's wire margin.
        pending = script.step("tick 1034000")
        end = script.step("tick 1000")
    else:
        frame = read_reply(1, *words) if outcome == "OK" else rtu(bytes((1, 0x83, 2)))
        end = script.reply(frame)
    script.step("tick 2000000")
    after = script.command("latest")
    final_settings = script.command("settings")
    script.run()
    assert script.tx == [(115200, request(1, 3, start, length))
                         for start, length in ((0x102, 1), (0x206, 1), (reg, count))]
    assert script.tx_at[live] == [script.tx[-1]]
    admission, = records(script.output[live])
    terminal, = records(script.output[end])
    assert admission["phase"] == "accepted" and terminal["phase"] == "done"
    assert all(admission[k] == terminal[k] for k in ("boot", "session", "req", "cmd", "op"))
    if outcome == "TIMEOUT":
        assert not script.output[pending].strip() and terminal["data"]["timeoutMs"] == 1035
        assert terminal["data"]["elapsedMs"] == 1035
    previous = script.answer(before)["data"]["samples"]
    current = script.answer(after)["data"]["samples"]
    assert previous["temperature"]["raw"] == 300
    for kind, sample in previous.items():
        if sample is None:
            assert current[kind] is None
        else:
            elapsed = (1035 if outcome == "TIMEOUT" else profile.delay_ms) + 2000
            assert current[kind] == dict(sample, ageMs=sample["ageMs"] + elapsed, fresh=False)
    first = script.answer(settings)["data"]
    assert any(s["key"] == "threshold" and s["trusted"] and s["raw"] == 100 for s in first["settings"])
    assert script.answer(final_settings)["data"] == first
    report(emit, cmd + " " + outcome, script, live, end, reg,
           dict(code=outcome, detail=2 if outcome == "EXCEPTION" else 0,
                words=words if outcome == "OK" else None, count=count),
           dict(code=terminal["code"], detail=terminal["detail"],
                words=terminal["data"]["words"], count=terminal["data"]["count"]))


def named_and_numeric(profile, sku, rows, emit):
    script = Script(profile.executable, True, sku)
    reads = []
    for row in rows:
        if row["function"] != "FC03":
            continue
        reg, word = (int(row[key], 0) for key in ("register", "word"))
        names = [f"readreg 0x{reg:04x}"]
        if reg >= 0x200:
            names.append(f"config read {reg}")
        if reg == 0x201:
            names.append("readbaud")
        if reg == 0x200:
            names.append("diag")
        for cmd in names:
            start = script.command(cmd)
            end = script.reply(read_reply(1, word))
            reads.append((cmd, start, end, reg, word))
    watch = script.command("watch temperature 2 50")
    script.reply(read_reply(1, 300))
    script.step("tick 50000")
    watched = script.reply(read_reply(1, 305))
    script.step("tick 100000")
    passive = [(cmd, script.command(cmd)) for cmd in
               ("?", "ver", "status", "drv", "health", "stats", "settings", "sample temperature",
                "job status", "maintenance", "host", "selftest", "recover")]
    script.run()
    assert script.tx == [(115200, request(1, 3, reg, 1)) for _, _, _, reg, _ in reads] + [
        (115200, request(1, 3, 0x102, 1))] * 2
    for cmd, start, end, reg, word in reads:
        assert script.tx_at[start] == [(115200, request(1, 3, reg, 1))]
        data = script.answer(start, end)["data"]
        raw = data.get("sample", data).get("raw")
        if cmd == "diag":
            raw = data["observed"]
        report(emit, cmd, script, start, end, reg, {"raw": word}, {"raw": raw})
    data = script.answer(watch, watched)["data"]
    expected = dict(requested=2, completed=2, failed=0, skippedIntervals=0)
    report(emit, "finite watch", script, watch, watched, 0x102, expected,
           {key: data[key] for key in expected})
    for cmd, step in passive:
        response = script.answer(step)
        assert not script.tx_at[step]
        report(emit, cmd, script, step, step, None, {"code": "OK"}, {"code": response["code"]})


def run_cases(profile, sku, suite, emit):
    rows = fixture_rows("docs/reference/protocol/operations.csv")
    gold = {r["case"]: r for r in fixture_rows("docs/reference/protocol/modbus_vectors.csv")}
    assert len(rows) == 20 and len(gold) == 6
    if suite == "addressed":
        for row in rows:
            matrix_case(profile, sku, row, gold, False, emit)
            if row["function"] == "FC06" and row["register"] in ("0x0200", "0x0201"):
                key, value = row["human_command"].split()[2:4]
                alias = "setaddr" if key == "address" else "setbaud"
                matrix_case(profile, sku, row, gold, False, emit, f"{alias} {value} confirm")
        named_and_numeric(profile, sku, rows, emit)
    elif suite == "vendor":
        writes = {r["human_command"].split()[2]: r for r in rows if r["function"] == "FC06"}
        for key, value, word in vendor_values(sku):
            row = dict(writes[key], human_command=f"config set {key} {value} confirm", word=str(word))
            matrix_case(profile, sku, row, gold, True, emit)
        refusals(profile, sku, suite, emit)
    elif suite == "blocks":
        readable = {int(row["register"], 0) for row in rows if row["function"] == "FC03"}
        refused = SEN0592_REFUSED_CONFIG_BLOCKS if sku == "SEN0592" else ()
        for reg in sorted(readable):
            count = 1
            while reg + count - 1 in readable and not (count > 1 and reg in refused):
                raw_span(profile, sku, reg, count, "OK", emit)
                count += 1
        raw_span(profile, sku, 0x0100, 3, "TIMEOUT", emit)
        raw_span(profile, sku, 0x0205, 1 if refused else 2, "EXCEPTION", emit)
        refusals(profile, sku, suite, emit)
    else:
        raise ValueError(f"Unknown operation suite {suite}")
