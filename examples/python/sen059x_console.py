#!/usr/bin/env python3
"""Schema-1 client for the SEN059x example firmware console (Python 3.9+).

A --port connection opens with DTR and RTS held low, so the board keeps its running
firmware, boot ID and model selection. Use the board's reset button for a deliberate restart.
"""

import argparse
from dataclasses import dataclass
import json
import math
import re
import secrets
import sys
import time


PREFIX = b"SEN059X "
MAX_RECORD = 2048  # Includes prefix and LF.
MAX_REQ = 2**32 - 1
# Both SKUs, register 0x0201, DFRobot CN table 2. Words 2 through 9 are in rate order.
BAUD_RATES = (4800, 9600, 14400, 19200, 38400, 57600, 76800, 115200)
REGISTERS = {"address": 0x0200, "baud": 0x0201, "polarity": 0x0205, "threshold": 0x0206,
             "angle": 0x0208, "uart-unit": 0x0209, "noise": 0x021A, "range": 0x021F}
NONCE = re.compile(r"[A-Za-z0-9_-]{1,32}")
ALIASES = {"?": "help", "ver": "version", "sample": "latest", "stop": "cancel",
           "diag": "diagnose", "readbaud": "config read", "setaddr": "config set",
           "setbaud": "config set", "job": "job status", "broadcast": "broadcast set"}
MEASUREMENTS = {0x0100: "processed", 0x0101: "realtime", 0x0102: "temperature", 0x010A: "echo"}
BINDING = ("model", "address", "bindingGeneration", "register")


def canonical(words):
    if words[0] == "config":
        return "config set" if words[1:2] == ["set"] else "config read"
    return ALIASES.get(words[0], words[0])


def is_job(cmd, words):
    if cmd in ("config set", "broadcast set"):
        return words[-1] == "confirm"
    return cmd in ("read", "watch", "config read", "readreg", "readregs", "diagnose")


def unique_fields(pairs):
    result = dict(pairs)
    if len(result) != len(pairs):
        raise ValueError("duplicate JSON field")
    return result


def finite_float(token):
    value = float(token)
    if not math.isfinite(value):
        raise ValueError("nonfinite JSON number")
    return value


def valid_record(r):
    if not isinstance(r, dict) or not {"v", "boot", "session", "req", "cmd", "phase",
                                        "op", "code", "detail", "data"} <= r.keys():
        return False
    if not (type(r["v"]) is int and r["v"] == 1
            and isinstance(r["boot"], str) and re.fullmatch("[0-9a-f]{16}", r["boot"])
            and (r["session"] is None or isinstance(r["session"], str) and NONCE.fullmatch(r["session"]))
            and type(r["req"]) is int and 1 <= r["req"] <= MAX_REQ
            and isinstance(r["cmd"], str) and isinstance(r["data"], dict)):
        return False
    if r["op"] is not None and not (type(r["op"]) is int and 0 < r["op"] < 2**64):
        return False
    if r["phase"] == "accepted":
        return r["op"] is not None and r["code"] is None and r["detail"] is None
    return (r["phase"] == "done" and isinstance(r["code"], str)
            and re.fullmatch("[A-Z_]+", r["code"]) and type(r["detail"]) is int)


class Lines:
    """Keep at most one bounded wire line. An overflowing line ends at the next LF."""

    def __init__(self):
        self.line = bytearray()
        self.overflow = False

    def pending_record(self):
        return (bool(self.line) and not self.overflow
                and (self.line.startswith(PREFIX) or PREFIX.startswith(self.line)))

    def records(self, chunk):
        for byte in chunk:
            if byte == 10:
                line = bytes(self.line)
                self.line.clear()
                overflow, self.overflow = self.overflow, False
                if overflow or not line.startswith(PREFIX):
                    continue
                try:
                    record = json.loads(line[len(PREFIX):].decode("utf-8"), object_pairs_hook=unique_fields,
                                        parse_constant=finite_float, parse_float=finite_float)
                except (ValueError, RecursionError):
                    continue
                if valid_record(record):
                    yield record
            elif len(self.line) == MAX_RECORD - 1:
                self.overflow = True
            else:
                self.line.append(byte)


def identity_ok(data):
    fields = ("firmwareRevision", "libraryVersion", "libraryRevision", "framework",
              "frameworkVersion", "target", "board")
    return (all(isinstance(data.get(key), str) and data[key].strip() for key in fields)
            and all(key in data and type(data[key]) in (bool, type(None))
                    for key in ("dirty", "libraryDirty")))


def same_binding(left, right):
    return all(k in left and k in right and type(left[k]) is type(right[k])
               and left[k] == right[k] for k in BINDING)


def require(data, **fields):
    """Check selected machine fields recursively, including their JSON types."""
    for key, expected in fields.items():
        actual = data.get(key)
        if key not in data or type(actual) is not type(expected):
            raise ValueError(f"{key}: expected {expected!r}, received {actual!r}")
        if isinstance(expected, dict):
            require(actual, **expected)
        elif actual != expected:
            raise ValueError(f"{key}: expected {expected!r}, received {actual!r}")


def require_write_result(data, word, vendor):
    """Check the wire and readback evidence of an otherwise successful confirmed write."""
    transfers = 1 if vendor else 2
    require(data, transfers=transfers, attempts=transfers, acknowledged=not vendor,
            verified=not vendor, effectUncertain=vendor, observed=None if vendor else word,
            writeTx="complete", txCode="OK", txDetail=0, primary={"code": "OK", "detail": 0},
            cleanupCode="OK", cleanupDetail=0, settlementRequired=False,
            ackOrigin="unknown" if vendor else "device")
    if vendor:
        if any(data.get(key) is not None for key in ("ackCode", "ackDetail", "readback")):
            raise ValueError("send-only result reports an acknowledgement or readback")
    else:
        require(data, ackCode="OK", ackDetail=0, readback={"code": "OK", "detail": 0}, endpointTrusted=True)


def matches_saved_write(words, data):
    """Compare the operator's saved arguments with the write plan retained by the firmware."""
    if words[0] in ("setaddr", "setbaud") and len(words) == 3:
        key = "address" if words[0] == "setaddr" else "baud"
        value = words[1]
    elif len(words) == 5 and words[1] == "set":
        key, value = words[2:4]
    else:
        return False
    scope = "send-only" if words[0] == "broadcast" else "addressed"
    if words[-1] != "confirm" or key != data.get("key") or scope != data.get("scope"):
        return False
    requested = data.get("requested")
    if type(requested) is not int:
        return False
    if key == "uart-unit":
        return {"mm": 0, "us": 1}.get(value) == requested
    if not re.fullmatch(r"[0-9]{1,64}", value):
        return False
    if key == "baud":
        endpoint = data.get("newEndpoint")
        return (2 <= requested < 2 + len(BAUD_RATES) and isinstance(endpoint, dict)
                and type(endpoint.get("baud")) is int
                and BAUD_RATES[requested - 2] == endpoint["baud"] == int(value))
    return int(value) == requested


def check_write_terminal(record, words, admission):
    """Correlate the plan and terminal for both direct and passively recovered writes."""
    data = record["data"]
    if not matches_saved_write(words, data) or data["key"] not in REGISTERS:
        raise ValueError("terminal write plan disagrees with command")
    key, word = data["key"], data["requested"]
    vendor = record["cmd"] == "broadcast set"
    address, baud = data.get("address"), data.get("baud")
    generation = data.get("bindingGeneration")
    if (type(address) is not int or not 1 <= address <= 254 or type(baud) is not int or baud not in BAUD_RATES
            or type(generation) is not int or generation <= 0 or data.get("model") not in ("SEN0591", "SEN0592")):
        raise ValueError("invalid write binding")
    old = dict(address=address, baud=baud)
    new = old.copy()
    if key in old:
        new[key] = int(words[-2])
    plan = dict(key=key, requested=word, register=REGISTERS[key], scope=data["scope"],
                model=data["model"], bindingGeneration=generation, **old,
                destination=255 if vendor else address, oldEndpoint=old, newEndpoint=new)
    require(data, **plan)
    if admission is not None:
        if not isinstance(admission, dict):
            raise ValueError("invalid saved write admission")
        require(admission, **plan)
    if record["code"] == "OK" and data.get("disposition") == "Ok":
        require(record, detail=0)
        require_write_result(data, word, vendor)


def successful(record, words, admission):
    if record["code"] != "OK":
        return False
    data = record["data"]
    if record["op"] is None:
        return not is_job(record["cmd"], words)
    if data.get("disposition") != "Ok":
        return False
    kind = None
    if record["cmd"] in ("read", "watch"):
        kind = words[1] if len(words) > 1 else ""
    elif record["cmd"] == "readreg" and len(words) == 2:
        try:
            register = int(words[1], 16 if words[1].startswith("0x") else 10)
        except ValueError:
            return False
        kind = MEASUREMENTS.get(register)
    if kind is None:
        return True
    sample = data.get("sample")
    return (isinstance(sample, dict) and data.get("model") in ("SEN0591", "SEN0592")
            and type(data.get("register")) is int and MEASUREMENTS.get(data["register"]) == kind
            and data.get("kind") == sample.get("kind") == kind
            and type(data.get("address")) is int and 1 <= data["address"] <= 254
            and type(data.get("bindingGeneration")) is int and data["bindingGeneration"] > 0
            and same_binding(sample, data)
            and (admission is None or (admission.get("kind") == kind and same_binding(admission, data)))
            and sample.get("valid") is True and sample.get("fresh") is True
            and sample.get("quality") == "Usable"
            and sample.get("unit") == {"temperature": "degC", "echo": "us"}.get(kind, "mm")
            and type(sample.get("raw")) is int and 0 <= sample["raw"] <= 65535
            and type(sample.get("observationMs")) is int and sample["observationMs"] >= 0
            and type(sample.get("ageMs")) is int and sample["ageMs"] >= 0
            and type(sample.get("sampleGeneration")) is int and sample["sampleGeneration"] > 0
            and type(sample.get("value")) in (int, float))


@dataclass
class Request:
    command: str
    session: str
    boot: str
    req: int
    deadline: float
    op: int = None
    admission: dict = None
    terminal: dict = None
    error: str = None

    @property
    def cmd(self):
        return canonical(self.command.split())

    def summary(self):
        row = dict(command=self.command, boot=self.boot, session=self.session, req=self.req,
                   cmd=self.cmd, op=self.op)
        if self.error or self.terminal is None:
            return dict(row, outcome="unknown", error=self.error or "missing terminal",
                        admission=self.admission)
        r = self.terminal
        data = r["data"]
        words = self.command.split()
        row.update(code=r["code"], detail=r["detail"], disposition=data.get("disposition"),
                   elapsedMs=data.get("elapsedMs"), data=data)
        if self.op is not None and self.cmd in ("config set", "broadcast set"):
            try:
                check_write_terminal(r, words, self.admission)
            except ValueError as exc:
                return dict(row, outcome="unknown", error=str(exc), admission=self.admission)
        return dict(row, outcome="success" if successful(r, words, self.admission) else "failed")


class Console:
    """One attachment. start()/wait() allow a passive query or cancel during a job."""

    def __init__(self, stream, timeout=2.0, clock=time.monotonic):
        if not math.isfinite(timeout) or timeout <= 0:
            raise ValueError("timeout must be finite and positive")
        self.stream, self.timeout, self.clock = stream, timeout, clock
        self.lines = Lines()
        self.requests = {}
        self.session = self.boot = self.identity = None
        self.connection_error = None
        self.next_req = 1

    @property
    def connected(self):
        return self.connection_error is None

    def attach(self, nonce=None):
        if self.session is not None:
            raise ValueError("open a fresh Console for a new attachment")
        self.session = secrets.token_hex(16) if nonce is None else nonce
        if not NONCE.fullmatch(self.session):
            raise ValueError("invalid session nonce")
        return self.wait(self._send("session " + self.session))

    def start(self, command):
        if not self.connected or self.identity is None:
            raise ValueError("attach a fresh session before sending commands")
        if command.split()[:1] == ["session"]:
            raise ValueError("use attach() for a new session")
        return self._send(command)

    def _send(self, command):
        if self.next_req > MAX_REQ:
            raise ValueError("request IDs exhausted, attach a fresh session")
        words = command.split()
        line = f"@{self.next_req} {command}"
        if (not words or not re.fullmatch(r"[\x20-\x7e\t]+", command) or len(line) > 192
                or len(words) > 9 or any(len(word) > 64 for word in words)):
            raise ValueError("invalid console command or line length")
        req = Request(command, self.session, self.boot, self.next_req, self.clock() + self.timeout)
        self.requests[req.req] = req
        self.next_req += 1
        wire = (line + "\n").encode("ascii")
        try:
            if self.stream.write(wire, self.timeout) != len(wire):
                raise OSError("incomplete command write")
        except OSError as exc:
            self.disconnect(str(exc))
        return req

    def disconnect(self, reason):
        self.connection_error = reason
        for req in self.requests.values():
            if req.terminal is None and not req.error:
                req.error = reason

    def receive(self, chunk):
        for r in self.lines.records(chunk):
            req = self.requests.get(r["req"])
            if not self.connected or req is None or req.cmd != r["cmd"]:
                continue
            if r["session"] not in (None, self.session):
                continue
            if self.boot is not None and r["boot"] != self.boot:
                self.disconnect("boot changed, attach a fresh session")
                continue
            if r["session"] is None or req.error:
                continue
            if req.terminal is not None:
                if r["op"] == req.op:
                    req.error = "duplicate response after terminal"
                    if req.cmd == "session":
                        self.disconnect(req.error)
                continue
            if self.clock() >= req.deadline:
                req.error = "deadline expired without a correlated terminal"
                continue
            if r["phase"] == "accepted":
                if is_job(req.cmd, req.command.split()) and req.op is None:
                    req.op = r["op"]
                    req.admission = r["data"]
                continue
            if r["op"] != req.op:
                continue
            if r["code"] == "OK" and req.op is None and is_job(req.cmd, req.command.split()):
                continue  # A successful live job requires its admission and matching generation.
            if req.cmd == "session":
                if r["code"] != "OK" or not identity_ok(r["data"]):
                    req.error = "handshake rejected or missing build identity"
                    continue
                self.identity = r["data"]
                self.boot = req.boot = r["boot"]
            req.terminal = r

    def wait(self, req, *, admission=False):
        """Stop at a terminal, an optional admission, disconnect or the original deadline."""
        while req.terminal is None and not req.error and not (admission and req.op):
            left = req.deadline - self.clock()
            if left <= 0:
                req.error = "deadline expired without a correlated terminal"
                break
            try:
                self.receive(self.stream.read(left))
            except OSError as exc:
                self.disconnect(str(exc))
        return req

    def command(self, text):
        return self.wait(self.start(text))

    def close_records(self):
        """Check trailing serial input before relying on the last terminal record."""
        close_at = self.clock() + min(0.05, self.timeout)
        while self.connected:
            # Allow a record that started during closure one request timeout to finish.
            deadline = close_at + self.timeout if self.lines.pending_record() else close_at
            left = deadline - self.clock()
            if left <= 0:
                break
            try:
                chunk = self.stream.read(left)
            except OSError as exc:
                self.disconnect(str(exc))
                break
            if not chunk:
                break
            self.receive(chunk)
        if self.connected and self.lines.pending_record():
            self.disconnect("incomplete trailing console record")

    def reconcile(self, old):
        """Passively look up a previous unknown request. Return its matching terminal or None."""
        command = old["command"]
        words = command.split() if isinstance(command, str) else []
        if not words or canonical(words) != old["cmd"]:
            raise ValueError("saved command does not match its canonical name")
        if type(old["req"]) is not int or not 1 <= old["req"] <= MAX_REQ:
            raise ValueError("invalid saved request ID")
        status = self.command("job status")
        if (not self.connected or old["boot"] != self.boot or old["session"] == self.session
                or status.summary()["outcome"] != "success"):
            return None
        keys = ("boot", "session", "req", "cmd")
        op = old["op"]
        state = status.terminal["data"]
        if op is None and all(state.get(key) == old[key] for key in keys):
            op = state.get("op")
        if type(op) is not int or op <= 0:
            return None
        lookup = self.command(f"result {op}")
        if lookup.error or not lookup.terminal or lookup.terminal["code"] != "OK":
            return None
        r = lookup.terminal["data"].get("result")
        if (valid_record(r) and r["session"] is not None and r["phase"] == "done" and r["op"] == op
                and all(r[key] == old[key] for key in keys)):
            admission = old.get("admission")
            if old["cmd"] in ("config set", "broadcast set"):
                try:
                    check_write_terminal(r, words, admission)
                except ValueError:
                    return None
            if admission is not None and old["cmd"] in ("read", "readreg", "watch"):
                if not isinstance(admission, dict) or not same_binding(r["data"], admission):
                    return None
            return r
        return None


def open_console_port(serial_module, port, baud):
    """Open a board console with DTR and RTS low and return the open pyserial port.

    Pyserial asserts both lines when a port opens. On an ESP32-S3 native USB-Serial-JTAG
    console that resets the board, so set them low on the closed port and open it once.
    The returned port closes on leaving a ``with`` block.
    """
    console_port = serial_module.Serial()
    console_port.port = port
    console_port.baudrate = baud
    console_port.timeout = 0
    console_port.dtr = False
    console_port.rts = False
    console_port.open()
    return console_port


class SerialStream:
    def __init__(self, port):
        self.port = port

    def write(self, data, timeout):
        self.port.write_timeout = timeout
        return self.port.write(data)

    def read(self, timeout):
        self.port.timeout = timeout
        return self.port.read(max(1, min(512, self.port.in_waiting)))


class Replay:
    """Recorded request/output pairs. Release each response only after its exact request."""

    def __init__(self, file):
        self.file = file
        self.output = b""

    def nonce(self):
        first = self.file.readline(65537)
        self.file.seek(0)
        if len(first) > 65536:
            raise ValueError("oversized fixture handshake")
        words = json.loads(first)["command"].split()
        if len(words) != 3 or words[:2] != ["@1", "session"]:
            raise ValueError("fixture must begin with @1 session <nonce>")
        return words[2]

    def write(self, data, timeout):
        row = self.file.readline(65537)
        if not row or len(row) > 65536:
            raise OSError("missing or oversized fixture exchange")
        exchange = json.loads(row)
        if exchange["command"] + "\n" != data.decode("ascii") or self.output:
            raise OSError("fixture request sequence mismatch")
        self.output = exchange["output"].encode("utf-8")
        return len(data)

    def read(self, timeout):
        if not self.output:
            raise OSError("fixture ended without a terminal")
        chunk, self.output = self.output[:512], self.output[512:]
        return chunk

    def drain(self, client):
        while self.output:
            client.receive(self.read(0))


def print_report(report, as_json):
    if as_json:
        print(json.dumps(report, ensure_ascii=True, allow_nan=False))
        return
    identity = report["identity"] or {}
    print(f'{report["suite"]} ({report["fixture"]}), session {report["session"]}, '
          f'boot {report["boot"]}, firmware {identity.get("firmwareRevision")}, '
          f'library {identity.get("libraryVersion")} ({identity.get("libraryRevision")}), '
          f'board {identity.get("board")}, target {identity.get("target")}')
    for row in report["results"]:
        print(f'@{row["req"]} {row["command"]}  {row["outcome"]}  '
              f'{row.get("code", "")} detail={row.get("detail")} op={row["op"]} '
              f'disposition={row.get("disposition")} elapsedMs={row.get("elapsedMs")}')
        print(json.dumps(row.get("data", row.get("error")), ensure_ascii=True))
    if report.get("error"):
        print(report["error"])


def run(stream, args, replay=False):
    client = Console(stream, args.timeout)
    commands = args.command or (["model SEN0592", "read realtime"] if replay else ["version"])
    report = dict(suite="console-smoke" if not args.command else "console-commands",
                  fixture="dispatcher-replay" if replay else "serial-console")
    req = client.attach(stream.nonce() if replay else None)
    if replay:
        stream.drain(client)
    recovered = None
    if args.reconcile:
        with open(args.reconcile, "rb") as file:
            unknown = [row for row in json.load(file)["results"] if row["outcome"] == "unknown"]
        if len(unknown) != 1:
            raise ValueError("reconciliation requires a report with one unknown request")
        old = unknown[0]
        # Only the two passive commands in reconcile() may reach the console here.
        original = Request(old["command"], old["session"], old["boot"], old["req"], 0,
                           op=old["op"], admission=old.get("admission"))
        if req.summary()["outcome"] == "success":
            original.terminal = client.reconcile(old)
        if original.terminal:
            original.op = original.terminal["op"]
        recovered = original
        commands = []
        report["suite"] = "passive-reconciliation"
    for command in commands:
        if not client.connected or req.summary()["outcome"] != "success":
            break
        req = client.command(command)
        if replay:
            stream.drain(client)
    if not replay:
        client.close_records()
    elif client.connected and client.lines.pending_record():
        client.disconnect("incomplete trailing console record")
    rows = [req.summary() for req in client.requests.values()]
    if replay and all(row["outcome"] == "success" for row in rows) and stream.file.read(1):
        raise ValueError("unconsumed fixture exchange")
    if recovered:
        if any(row["outcome"] == "unknown" for row in rows):
            recovered.error = "missing correlated reconciliation response"
        recovery = recovered.summary()
        if recovered.terminal and not recovered.error:
            recovery["command"] = recovered.terminal["cmd"]
        rows.append(recovery)
    if not client.connected:
        report["error"] = client.connection_error
    report.update(session=client.session, boot=client.boot, identity=client.identity, results=rows)
    print_report(report, args.json)
    return 0 if client.connected and all(row["outcome"] == "success" for row in rows) else 1


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    source = parser.add_mutually_exclusive_group(required=True)
    source.add_argument("--port", help="example board console port, opened without a DTR/RTS reset")
    source.add_argument("--replay", help="recorded console smoke fixture")
    action = parser.add_mutually_exclusive_group()
    action.add_argument("--command", action="append", help="send a command (repeat in order)")
    action.add_argument("--reconcile", metavar="REPORT", help="passively query a prior unknown request")
    parser.add_argument("--baud", type=int, default=115200, help="console baud rate")
    parser.add_argument("--timeout", type=float, default=2.0, help="seconds per whole request")
    parser.add_argument("--json", action="store_true", help="print a machine-readable run summary")
    args = parser.parse_args(argv)
    if args.reconcile and not args.port:
        parser.error("--reconcile requires a fresh --port connection")
    try:
        if args.replay:
            with open(args.replay, "rb") as file:
                return run(Replay(file), args, replay=True)
        try:
            import serial
        except ImportError:
            parser.error("install pyserial to use --port")
        with open_console_port(serial, args.port, args.baud) as port:
            return run(SerialStream(port), args)
    except (OSError, ValueError, KeyError) as exc:
        parser.exit(1, f"console: {exc}\n")


if __name__ == "__main__":
    sys.exit(main())
