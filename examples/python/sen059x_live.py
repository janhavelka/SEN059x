#!/usr/bin/env python3
"""Run one explicitly selected case on an identified sensor via its board console.

The console port opens with DTR and RTS held low, so the board keeps its running firmware,
boot ID and model selection. Use the board's reset button for a deliberate restart.
"""

import argparse
import json
import sys

from sen059x_console import BAUD_RATES, REGISTERS, Console, SerialStream, open_console_port, require


# Schema-1 config read values emitted by settingWordDescription in SettingDescriptors.cpp.
LEVEL_LABELS = {
    "SEN0591": ("about 30 deg", "about 40 deg", "about 50 deg", "about 60 deg"),
    "SEN0592": ("about 40 deg single, 45 deg dual horizontal, 60 deg dual vertical",
                "about 45 deg single, 50 deg dual horizontal, 65 deg dual vertical",
                "about 55 deg single, 55 deg dual horizontal, 70 deg dual vertical",
                "about 65 deg single, 65 deg dual horizontal, 80 deg dual vertical"),
    "noise": ("battery supply", "high-frequency supply noise (USB)", "long USB power cable",
              "switching supply", "switching supply with environmental interference (routine use discouraged)"),
    "range": ("about 50 cm", "about 150 cm", "about 250 cm", "about 350 cm", "about 500 cm"),
}


def operator_value(key, word, model, isolated):
    """Translate a restorable raw word to the console's command units."""
    bounds = {"address": (1, 254 if isolated else 247), "baud": (2, 9), "polarity": (0, 1),
              "threshold": (30, 3000 if model == "SEN0591" else 5000), "angle": (1, 4),
              "uart-unit": (0, 1), "noise": (1, 5), "range": (1, 4 if model == "SEN0591" else 5)}
    low, high = bounds[key]
    if type(word) is not int or not low <= word <= high:
        raise ValueError(f"{key} word {word!r} is outside the writable range {low}..{high}")
    if key == "baud":
        return str(BAUD_RATES[word - 2])
    if key == "uart-unit":
        return ("mm", "us")[word]
    return str(word)


def requested_word(key, value):
    if key == "baud":
        return 2 + BAUD_RATES.index(int(value))
    if key == "uart-unit":
        return ("mm", "us").index(value)
    return int(value)


def run(client, args, journal):
    """Journal each observation and the original word before issuing any confirmation."""
    endpoint = {"address": args.address, "baud": args.sensor_baud}
    policy = "dfrobot-isolated" if args.isolated else "standard"
    report = dict(suite=args.suite, fixture=args.fixture, port=args.port, model=args.model,
                  policy=policy, startingEndpoint=endpoint, lastVerified=None, pendingChange=None)

    def checked(request):
        # A duplicate in the next serial chunk may invalidate the evidence for a write.
        client.close_records()
        row = request.summary()
        journal(row)
        if not client.connected:
            raise ValueError(client.connection_error)
        for previous in client.requests.values():
            if previous.error:
                raise ValueError(f"{previous.command}: {previous.error}")
        if row["outcome"] != "success":
            raise ValueError(f'{request.command}: {row["outcome"]} ({row.get("code")})')
        require(row, detail=0)
        return row["data"]

    def command(text, *, job=None):
        request = client.command(text)
        data = checked(request)
        if job is not None:
            require(request.admission, **job)
            generation = request.admission.get("bindingGeneration")
            if type(generation) is not int or generation < 1:
                raise ValueError("invalid admitted binding generation")
            require(data, bindingGeneration=generation, **job)
        return data

    def observe(at):
        job = dict(key=args.key, register=REGISTERS[args.key], model=args.model, **at)
        data = command("config read " + args.key, job=job)
        require(data, valid=True, trusted=True, endpoint=at, transfers=1, attempts=1)
        raw = data.get("raw")
        # Validate the word's writable range before using it as a level or a restoration value.
        value = operator_value(args.key, raw, args.model, args.isolated)
        if args.key in ("address", "threshold", "baud"):
            decoded = int(value)
        elif args.key == "uart-unit":
            decoded = value
        elif args.key == "polarity":
            decoded = ("low below threshold", "high below threshold")[raw]
        else:
            labels = LEVEL_LABELS[args.model if args.key == "angle" else args.key]
            decoded = labels[raw - 1]
        require(data, value=decoded)
        report["lastVerified"] = dict(endpoint=at, key=args.key, word=raw)
        return raw

    def change(at, word, vendor):
        value = operator_value(args.key, word, args.model, args.isolated)
        intended = at.copy()
        if args.key in intended:
            intended[args.key] = int(value)
        verb = "broadcast set" if vendor else "config set"
        preview = f"{verb} {args.key} {value}"
        plan = dict(key=args.key, register=REGISTERS[args.key], model=args.model,
                    scope="send-only" if vendor else "addressed", requested=word,
                    destination=255 if vendor else at["address"],
                    oldEndpoint=at, newEndpoint=intended)
        require(command(preview), preview=True, transfers=0, addressPolicy=policy, **plan)
        require(command("maintenance on isolated"), granted=True, model=args.model, **at)
        report["pendingChange"] = plan
        journal(dict(pendingChange=plan, original=report["original"]))
        command(preview + " confirm", job=dict(**plan, **at))
        if vendor:
            if intended["address"] != at["address"]:
                require(command(f'useaddr {intended["address"]}'), **intended)
            if intended["baud"] != at["baud"]:
                require(command(f'host baud {intended["baud"]}'), **intended)
            observed = observe(intended)
            if observed != word:
                raise ValueError(f"separate addressed verification returned {observed}, expected {word}")
        else:
            report["lastVerified"] = dict(endpoint=intended, key=args.key, word=word)
        report["pendingChange"] = None
        return intended

    try:
        journal(report.copy())
        checked(client.attach())
        command(f"model {args.model}")
        # A previous operator may have left an extended address selected.
        if not args.isolated and client.identity.get("address", 1) > 247:
            command(f"useaddr {args.address}")
        command("profile " + policy)
        command(f"useaddr {args.address}")
        require(command(f"host baud {args.sensor_baud}"), model=args.model, addressPolicy=policy,
                **endpoint, hostBaud=args.sensor_baud)
        if args.suite == "block":
            job = dict(model=args.model, **endpoint, startRegister=args.start, count=args.count)
            result = command(f"readregs 0x{args.start:04X} {args.count}", job=job)
            require(result, transfers=1, attempts=1)
            words = result.get("words")
            if (not isinstance(words, list) or len(words) != args.count
                    or not all(type(w) is int and 0 <= w <= 65535 for w in words)):
                raise ValueError("invalid block response")
        else:
            original = observe(endpoint)
            report["original"] = report["lastVerified"]
            original_value = operator_value(args.key, original, args.model, args.isolated)
            if args.key in endpoint and int(original_value) != endpoint[args.key]:
                raise ValueError("original register disagrees with the selected endpoint")
            target = requested_word(args.key, args.value)
            current = change(endpoint, target, args.suite == "vendor")
            if target != original:
                change(current, original, False)
            report["restored"] = target != original
        report["outcome"] = "passed"
    except (ValueError, OSError, KeyboardInterrupt) as exc:
        report.update(outcome="stopped", error=str(exc) or "interrupted")
    report.update(boot=client.boot, session=client.session, identity=client.identity)
    journal(report)
    return report


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--port", required=True,
                        help="example board console at 115200 baud, opened without a DTR/RTS reset")
    parser.add_argument("--fixture", required=True, help="physical unit and fixture identifier")
    parser.add_argument("--model", required=True, choices=("SEN0591", "SEN0592"))
    parser.add_argument("--address", required=True, type=int)
    parser.add_argument("--sensor-baud", required=True, type=int, choices=BAUD_RATES)
    parser.add_argument("--isolated", action="store_true", help="declare one physically isolated unit")
    parser.add_argument("--timeout", type=float, default=3, help="seconds per console request")
    suites = parser.add_subparsers(dest="suite", required=True)
    for name in ("commission", "vendor"):
        write = suites.add_parser(name, help="change one key and restore by verified addressed write")
        write.add_argument("key", choices=REGISTERS)
        write.add_argument("value", help="operator value, e.g. 9600 for baud or us for UART unit")
    block = suites.add_parser("block", help="one explicit raw FC03 span, possibly initiating ranging")
    block.add_argument("start", type=lambda s: int(s, 0), help="decimal or 0x register")
    block.add_argument("count", type=int)
    args = parser.parse_args(argv)
    if not 1 <= args.address <= (254 if args.isolated else 247):
        parser.error("initial address outside the selected profile")
    if args.suite != "block":
        if not args.isolated:
            parser.error("commission and vendor require --isolated")
        try:
            operator_value(args.key, requested_word(args.key, args.value), args.model, args.isolated)
        except ValueError as exc:
            parser.error(str(exc))
    try:
        import serial
    except ImportError:
        parser.error("install pyserial to use the board console")
    try:
        with open_console_port(serial, args.port, 115200) as port:
            client = Console(SerialStream(port), timeout=args.timeout)
            report = run(client, args, lambda row: print(json.dumps(row, allow_nan=False), flush=True))
    except (ValueError, OSError) as exc:
        parser.exit(1, f"console: {exc}\n")
    return 0 if report["outcome"] == "passed" else 1


if __name__ == "__main__":
    sys.exit(main())
