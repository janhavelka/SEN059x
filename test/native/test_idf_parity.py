"""Replay the native ESP-IDF console on a desktop with scripted monitor and UART FIFOs."""

import argparse
import re

from test_arduino_parity import endpoints, lost_ack
from test_machine_protocol import Script, fixture_rows, read_reply, records, replay_row, request, rtu


def conditional_write(executable, model, machine, key, register, value, word, prior, reject, show):
    script = Script(executable, machine, model)
    seed = request(1, 3, register, 1)
    write = request(1, 6, register, word)
    script.command("config read " + key)
    script.reply(read_reply(1, prior))
    script.command("maintenance on isolated")
    preview = script.command(f"config set {key} {value}")
    live = script.command(f"config set {key} {value} confirm")
    expected = [seed, write]
    if reject == "FC06":
        detail = 3
        done = script.reply(rtu(bytes([1, 0x86, detail])))
    else:
        detail = 2
        script.reply(write)
        expected.append(seed)
        done = script.reply(rtu(bytes([1, 0x83, detail])))
    settings = script.command("settings")
    script.run(show)
    assert script.tx == [(115200, frame) for frame in expected]
    assert not script.tx_at[preview] and not script.tx_at[settings]
    if machine:
        ack, = records(script.output[live])
        terminal, = records(script.output[done])
        assert ack["phase"] == "accepted" and terminal["phase"] == "done"
        assert (terminal["req"], terminal["op"]) == (ack["req"], ack["op"])
        assert (terminal["code"], terminal["detail"]) == ("EXCEPTION", detail)
        data = terminal["data"]
        assert data["acknowledged"] is (reject == "FC03") and not data["verified"]
        assert data["observed"] is None and data["transfers"] == len(expected) - 1
        entry, = (s for s in script.answer(settings)["data"]["settings"] if s["key"] == key)
        assert entry["raw"] == prior and not entry["trusted"]
    else:
        assert f"EXCEPTION detail {detail}".encode() in script.output[done]
        assert b"verified=false" in script.output[done]
        entry, = (s for s in script.output[settings].splitlines() if f"{key} 0x".encode() in s)
        assert f"observed 0x{prior:04X}".encode() in entry and b"historical, unconfirmed" in entry


def port_failure(executable, model, machine, show):
    script = Script(executable, machine, model)
    script.step("baud-error -311")
    failed = script.command("host baud 9600")
    live = script.command("read realtime")
    done = script.reply(read_reply(1, 751))
    script.run(show)
    assert script.tx == [(115200, request(1, 3, 0x0101, 1))]
    if machine:
        record, = records(script.output[failed])
        assert (record["code"], record["detail"]) == ("IO", -311)
        assert script.answer(live, done)["data"]["sample"]["raw"] == 751
    else:
        assert b"IO detail -311" in script.output[failed] and b"751 mm" in script.output[done]


def raw_read(executable, model, machine, start, words, frame, code, show, refused="0x0101 3"):
    # Use the passive machine projections to inspect every cache even for a human command.
    script = Script(executable, True, model)
    script.command("read temperature")
    script.reply(read_reply(1, 300))
    script.command("config read threshold")
    script.reply(read_reply(1, 100))
    before = script.command("latest")
    settings = script.command("settings")
    invalid = (script.command(f"readregs {refused}") if machine
               else script.step(f">readregs {refused}"))
    command = f"readregs 0x{start:04x} {len(words)}"
    live = script.command(command) if machine else script.step(">" + command)
    budget = 1035 if start == 0x0100 else 105
    if frame:
        done = script.reply(frame, block=True)
    else:
        pending = script.step(f"tick {(budget - 1) * 1000}")
        done = script.step("tick 1000")
    script.step("tick 2000000")  # Expose an automatic fallback or retry.
    diag = script.command("drv")
    after = script.command("latest")
    final_settings = script.command("settings")
    script.run(show)
    assert script.tx == [(115200, request(1, 3, reg, count))
                         for reg, count in ((0x0102, 1), (0x0206, 1), (start, len(words)))]
    assert script.tx_at[live] == [script.tx[-1]]
    assert not script.tx_at[invalid]
    if machine:
        rejected, = records(script.output[invalid])
        assert rejected["code"] != "OK" and rejected["op"] is None
    else:
        assert b"[E]" in script.output[invalid]
    detail = 2 if code == "EXCEPTION" else 0
    if not frame:
        assert not script.output[pending].strip()
    if machine:
        admitted, = records(script.output[live])
        terminal, = records(script.output[done])
        assert (admitted["phase"], terminal["phase"]) == ("accepted", "done")
        assert (terminal["req"], terminal["op"]) == (admitted["req"], admitted["op"])
        assert (terminal["code"], terminal["detail"]) == (code, detail)
        data = terminal["data"]
        assert (data["startRegister"], data["count"], data["timeoutMs"]) == (start, len(words), budget)
        assert data["transfers"] == 1 and data["rxTotal"] == len(frame)
        assert data["words"] == (words if code == "OK" else None)
    else:
        output = script.output[done].decode()
        assert f"{code} detail {detail}" in output and f"timeoutMs {budget}, count {len(words)}" in output
        pairs = re.findall(r"(0x[0-9A-F]{4}) = (0x[0-9A-F]{4})", output)
        assert pairs == ([(f"0x{start+i:04X}", f"0x{w:04X}") for i, w in enumerate(words)]
                         if code == "OK" else [])
    wire = script.answer(diag)["data"]["request"]
    assert wire["rxTotal"] == len(frame)
    assert (budget - 1) * 1000 < wire["deadlineUs"] - wire["startedUs"] <= budget * 1000
    old = script.answer(before)["data"]["samples"]
    new = script.answer(after)["data"]["samples"]
    assert old["temperature"]["raw"] == 300
    for kind, sample in old.items():
        if sample is None:
            assert new[kind] is None
        else:
            elapsed = (18 if frame else budget) + 2000
            assert sample["fresh"] and new[kind] == dict(sample, ageMs=sample["ageMs"] + elapsed, fresh=False)
    initial_settings = script.answer(settings)["data"]
    assert any(s["key"] == "threshold" and s["raw"] == 100 and s["trusted"]
               for s in initial_settings["settings"])
    assert script.answer(final_settings)["data"] == initial_settings


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("fixture")
    parser.add_argument("--model", choices=("SEN0591", "SEN0592"))
    parser.add_argument("--transcript", action="store_true")
    args = parser.parse_args()
    if not __debug__:
        parser.error("Run with Python assertions enabled.")
    rows = fixture_rows("docs/reference/protocol/operations.csv")
    golden = {r["case"]: r for r in fixture_rows("docs/reference/protocol/modbus_vectors.csv")}
    assert len(rows) == 20 and sum(row["function"] == "FC06" for row in rows) == 8
    assert len(golden) == 6 and {r["manufacturer_case"] for r in rows if r["manufacturer_case"]} == set(golden)
    for model in ([args.model] if args.model else ("SEN0591", "SEN0592")):
        for row in rows:
            for vendor in ([False, True] if row["function"] == "FC06" else [False]):
                replay_row(args.fixture, row, golden, model, vendor, args.transcript,
                           clock_start_ms=1000, reply_delay_ms=18)
        for machine in (False, True):
            endpoints(args.fixture, model, machine, args.transcript)
            lost_ack(args.fixture, model, machine, args.transcript)
            port_failure(args.fixture, model, machine, args.transcript)
            for case in (("polarity", 0x0205, "0", 0, 1), ("threshold", 0x0206, "750", 750, 100),
                         ("uart-unit", 0x0209, "us", 1, 0)):
                for reject in ("FC06", "FC03"):
                    conditional_write(args.fixture, model, machine, *case, reject, args.transcript)
            words = [754, 751, 305]
            block = read_reply(1, *words)
            exception = rtu(bytes([1, 0x83, 2]))
            # The SEN0592 refuses configuration blocks before TX: on the bench only the first
            # word was the requested register. The SEN0591 keeps them (unverified).
            refused = "0x0101 3" if model == "SEN0591" else "0x0205 2"
            for frame, code in ((block, "OK"), (read_reply(1, 754, 751), "FRAME_ERROR"),
                                (block + b"\x00", "FRAME_ERROR"), (exception, "EXCEPTION"),
                                (b"", "TIMEOUT")):
                raw_read(args.fixture, model, machine, 0x0100, words, frame, code, args.transcript,
                         refused)
            if model == "SEN0591":
                for frame, code in ((read_reply(1, 1, 750), "OK"), (exception, "EXCEPTION")):
                    raw_read(args.fixture, model, machine, 0x0205, [1, 750], frame, code,
                             args.transcript)
        print(f"{model} IDF monitor passed 20 addressed and 8 isolated operations per renderer, "
              "endpoint changes, rejected writes, port failure and raw diagnostics.")


if __name__ == "__main__":
    main()
