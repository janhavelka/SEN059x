"""Replay the operator matrix through the Arduino application with scripted peripherals."""

import argparse

from test_machine_protocol import (
    Script, fixture_rows, jobs, read_reply, records, replay_row, request, rtu,
)

BAUD_RATES = (4800, 9600, 14400, 19200, 38400, 57600, 76800, 115200)
FRAMEWORK_VERSIONS = ("3.3.12", "3.3.11")
BOARD = "Espressif ESP32-S3-DevKitC-1-N8 (8 MB QD, No PSRAM)"


def identity(executable, version, transcript):
    script = Script(executable, True)
    human = script.step(">ver")
    machine = script.command("ver")
    script.run(transcript)
    assert not script.tx
    assert b"Framework Arduino-ESP32\n" in script.output[human]
    assert f"Framework version {version}\n".encode() in script.output[human]
    assert f"Board {BOARD}\n".encode() in script.output[human] and b"Schema 1\n" in script.output[human]
    for step in (1, machine):
        data = script.answer(step)["data"]
        assert (data["framework"], data["frameworkVersion"]) == ("Arduino-ESP32", version)
        assert (data["target"], data["board"], data["model"]) == ("esp32s3", BOARD, None)
        assert data["supportedBaud"] == list(BAUD_RATES)
        assert (data["address"], data["baud"], data["serialFormat"]) == (1, 115200, "8N1")


def endpoints(executable, model, machine, transcript):
    script = Script(executable, machine, model)
    denied = script.command("useaddr 248")
    script.command("profile dfrobot-isolated")
    script.command("config read address")
    script.reply(read_reply(1, 1))
    expected = [(115200, request(1, 3, 0x0200, 1))]
    verified = []
    address = 1
    for target in (248, 254, 1):
        script.command("maintenance on isolated")
        write = script.command(f"setaddr {target} confirm")
        frame = request(address, 6, 0x0200, target)
        script.reply(frame)
        done = script.reply(read_reply(target, target))
        expected.extend([(115200, frame), (115200, request(target, 3, 0x0200, 1))])
        verified.append((write, done, target))
        address = target
    standard = script.command("profile standard")
    script.command("config read baud")
    script.reply(read_reply(1, 9))
    expected.append((115200, request(1, 3, 0x0201, 1)))
    baud = 115200
    for word, rate in enumerate(BAUD_RATES, start=2):
        script.command("maintenance on isolated")
        write = script.command(f"setbaud {rate} confirm")
        frame = request(1, 6, 0x0201, word)
        script.reply(frame)
        if rate != baud:
            script.step("tick 100000")  # Owner holdoff before the FC03 at the new rate.
        done = script.reply(read_reply(1, word))
        expected.extend([(baud, frame), (rate, request(1, 3, 0x0201, 1))])
        verified.append((write, done, word))
        baud = rate
    script.run(transcript)
    assert script.tx == expected
    if machine:
        rejected, = records(script.output[denied])
        assert rejected["code"] != "OK" and rejected["op"] is None
        assert script.answer(standard)["data"]["addressPolicy"] == "standard"
        for write, done, word in verified:
            data = script.answer(write, done)["data"]
            assert data["verified"] and data["observed"] == word and data["transfers"] == 2
    else:
        assert b"standard" in script.output[standard]
        for _, done, word in verified:
            output = script.output[done]
            assert b"verified=true" in output and f"0x{word:04X}".encode() in output


def block_and_cache(executable, model, machine, outcome, transcript):
    block = read_reply(1, 754, 751, 305)
    exception = rtu(bytes([1, 0x83, 2]))
    assert len(block) == 11 and len(exception) == 5
    frames = {"OK": block, "EXCEPTION": exception, "short": read_reply(1, 754, 751),
              "overlong": block + b"\x00"}
    script = Script(executable, machine, model)
    seed = script.command("read temperature")
    seeded = script.reply(read_reply(1, 300))
    before = script.command("latest temperature")
    invalid = script.command("readregs 0x0101 3")
    raw = script.command("readregs 0x0100 3")
    done = script.reply(frames[outcome], block=True)
    after = script.command("latest temperature")
    script.run(transcript)
    assert script.tx == [(115200, request(1, 3, 0x0102, 1)), (115200, request(1, 3, 0x0100, 3))]
    assert not any(script.tx_at[step] for step in (before, invalid, after))
    code = outcome if outcome in ("OK", "EXCEPTION") else "FRAME_ERROR"
    if machine:
        original = script.answer(seed, seeded)["data"]["sample"]
        rejected, = records(script.output[invalid])
        assert rejected["code"] != "OK" and rejected["op"] is None
        admission, = records(script.output[raw])
        terminal, = records(script.output[done])
        assert admission["phase"] == "accepted" and admission["op"] == terminal["op"]
        assert (terminal["code"], terminal["detail"]) == (code, 2 if code == "EXCEPTION" else 0)
        assert terminal["data"]["words"] == ([754, 751, 305] if code == "OK" else None)
        assert terminal["data"]["rxTotal"] == len(frames[outcome])
        first = script.answer(before)["data"]["sample"]
        cached = script.answer(after)["data"]["sample"]
        assert first == original and cached == dict(first, ageMs=10)
        assert cached["raw"] == 300 and cached["observationMs"] == 1010
    else:
        assert f"{code} detail {2 if code == 'EXCEPTION' else 0}".encode() in script.output[done]
        if code == "OK":
            assert b"0x0102 = 0x0131" in script.output[done]
        assert all(b"0x012C" in script.output[step] for step in (before, after))


def lost_ack(executable, model, machine, transcript):
    script = Script(executable, machine, model)
    script.command("config read threshold")
    script.reply(read_reply(1, 100))
    script.command("maintenance on isolated")
    write = script.command("config set threshold 750 confirm")
    done = script.step("tick 2000000")
    settings = script.command("settings")
    script.run(transcript)
    assert script.tx == [(115200, request(1, 3, 0x0206, 1)), (115200, request(1, 6, 0x0206, 750))]
    assert not script.tx_at[settings]
    if machine:
        accepted, = records(script.output[write])
        terminal, = records(script.output[done])
        assert accepted["phase"] == "accepted" and accepted["op"] == terminal["op"]
        data = terminal["data"]
        assert terminal["code"] == "TIMEOUT" and data["effectUncertain"] and data["settlementRequired"]
        assert not data["acknowledged"] and not data["verified"] and data["observed"] is None
        threshold, = (entry for entry in script.answer(settings)["data"]["settings"]
                      if entry["key"] == "threshold")
        assert threshold["raw"] == 100 and threshold["desired"] == 750 and not threshold["trusted"]
    else:
        assert b"TIMEOUT" in script.output[done] and b"verified=false" in script.output[done]
        assert b"0x0064" in script.output[settings]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("fixture")
    parser.add_argument("--transcript", action="store_true")
    args = parser.parse_args()
    if not __debug__:
        parser.error("Run the parity checks with Python assertions enabled.")
    rows = fixture_rows("docs/reference/protocol/operations.csv")
    golden = {row["case"]: row for row in fixture_rows("docs/reference/protocol/modbus_vectors.csv")}
    assert len(rows) == 20 and sum(row["function"] == "FC06" for row in rows) == 8
    assert len(golden) == 6 and {row["manufacturer_case"] for row in rows if row["manufacturer_case"]} == set(golden)
    for version in FRAMEWORK_VERSIONS:
        executable = [args.fixture, version]
        identity(executable, version, args.transcript)
        for model in ("SEN0591", "SEN0592"):
            for row in rows:
                show = args.transcript and row["human_command"].startswith("config set threshold")
                replay_row(executable, row, golden, model, False, show, clock_start_ms=1000)
                if row["function"] == "FC06":
                    replay_row(executable, row, golden, model, True, show, clock_start_ms=1000)
            for machine in (False, True):
                endpoints(executable, model, machine, args.transcript)
                jobs(executable, model, machine, args.transcript)
                for outcome in ("OK", "EXCEPTION", "short", "overlong"):
                    block_and_cache(executable, model, machine, outcome, args.transcript)
                lost_ack(executable, model, machine, args.transcript)
            print(f"ArduinoApplication {version} identity, {model}: 12 read, 8 addressed and 8 "
                  "send-only human/machine pairs passed, including endpoint, RX bound and cache checks.")


if __name__ == "__main__":
    main()
