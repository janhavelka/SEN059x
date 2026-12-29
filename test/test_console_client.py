import copy
import contextlib
import io
import json
from pathlib import Path
import subprocess
import sys
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "examples/python"))
import sen059x_console as console


FIXTURE = ROOT / "test/fixtures/console-smoke.txt"
EXCHANGES = [json.loads(line) for line in FIXTURE.read_bytes().splitlines()]
RAW = [line for exchange in EXCHANGES for line in exchange["output"].encode().splitlines(True)
       if line.startswith(b"SEN059X ")]
ATTACH, MODEL, ADMISSION, DONE = [json.loads(line[8:]) for line in RAW]


def wire(record, **changes):
    return b"SEN059X " + json.dumps(dict(record, **changes), ensure_ascii=False).encode() + b"\n"


def write_result(key, word, *, vendor=False):
    count = 1 if vendor else 2
    old = dict(address=1, baud=115200)
    data = dict(key=key, requested=word, scope="send-only" if vendor else "addressed",
                register={"threshold": 0x0206, "baud": 0x0201}[key], address=1, baud=115200,
                destination=255 if vendor else 1, model="SEN0592", bindingGeneration=1,
                oldEndpoint=old, newEndpoint=dict(old, baud=9600) if key == "baud" else old.copy(),
                disposition="Ok", attempts=count, transfers=count, observed=None if vendor else word,
                verified=not vendor, acknowledged=not vendor, effectUncertain=vendor, writeTx="complete",
                txCode="OK", txDetail=0, cleanupCode="OK", cleanupDetail=0, settlementRequired=False,
                primary={"code": "OK", "detail": 0}, ackOrigin="unknown" if vendor else "device")
    if not vendor:
        data.update(ackCode="OK", ackDetail=0, endpointTrusted=True, readback={"code": "OK", "detail": 0})
    return data


class ClosedSerial:
    """Stand-in for an unopened pyserial Serial. Records public attribute writes and open()."""

    created = []

    def __init__(self, *args, **kwargs):
        self._events = [("Serial", args, kwargs)]
        self._closed = False
        ClosedSerial.created.append(self)

    def __setattr__(self, name, value):
        if not name.startswith("_"):
            self._events.append((name, value))
        super().__setattr__(name, value)

    def open(self):
        self._events.append(("open",))

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        self._closed = True


def opened_without_reset(test, port, name="fixture", baud=115200):
    """Check one open() with the endpoint set and both modem lines low beforehand."""
    events = port._events
    test.assertEqual(events[0], ("Serial", (), {}))
    test.assertEqual(events.count(("open",)), 1)
    opened = events.index(("open",))
    before = dict(events[1:opened])
    test.assertEqual(before, dict(port=name, baudrate=baud, timeout=0, dtr=False, rts=False))
    test.assertIs(before["dtr"], False)
    test.assertIs(before["rts"], False)
    test.assertFalse({"port", "baudrate", "dtr", "rts"} & {event[0] for event in events[opened + 1:]})


class Port:
    """Deliver queued chunks, then stall until the caller's read timeout."""

    def __init__(self):
        self.chunks = []
        self.writes = []
        self.now = 0.0
        self.delay = 0

    def write(self, data, timeout):
        self.writes.append(data)
        return len(data)

    def read(self, timeout):
        self.now += self.delay if self.chunks else timeout
        return self.chunks.pop(0) if self.chunks else b""


class ConsoleTests(unittest.TestCase):
    def attached(self, session="bench_A"):
        port = Port()
        client = console.Console(port, timeout=1, clock=lambda: port.now)
        port.chunks.append(wire(ATTACH, session=session))
        req = client.attach(session)
        self.assertEqual(req.summary()["outcome"], "success")
        self.assertEqual(client.identity["board"], "test-board")
        return port, client

    def test_published_replay_from_cli_without_site_packages(self):
        argv = [sys.executable, "-IS", str(ROOT / "examples/python/sen059x_console.py"),
                "--replay", str(FIXTURE)]
        report = json.loads(subprocess.check_output(argv + ["--json"], timeout=5))
        self.assertEqual([row["outcome"] for row in report["results"]], ["success"] * 3)
        self.assertEqual(report["fixture"], "dispatcher-replay")
        self.assertEqual(report["identity"], ATTACH["data"])
        self.assertEqual(report["results"][2]["data"], DONE["data"])
        human = subprocess.check_output(argv, timeout=5).decode()
        for value in ("console-smoke", "dispatcher-replay", "bench_A", "abc123", "test-board",
                      ATTACH["data"]["libraryVersion"], "detail=0", "elapsedMs=10",
                      '"value": 751', '"fresh": true'):
            self.assertIn(value, human)

    def test_explicit_serial_port_runs_same_dispatcher_exchange(self):
        class FakeSerial(ClosedSerial):
            def __init__(self):
                super().__init__()
                self._steps = iter(EXCHANGES)
                self._rx = b""
                self._writes = []

            def write(self, data):
                if ("open",) not in self._events:
                    raise OSError("write before open")
                step = next(self._steps)
                self._writes.append(data)
                if data != (step["command"] + "\n").encode():
                    raise OSError("unexpected console write")
                self._rx = step["output"].encode()
                return len(data)

            @property
            def in_waiting(self):
                return len(self._rx)

            def read(self, size):
                chunk, self._rx = self._rx[:size], self._rx[size:]
                return chunk

        ClosedSerial.created.clear()
        with patch.dict(sys.modules, serial=SimpleNamespace(Serial=FakeSerial)):
            with patch.object(console.secrets, "token_hex", return_value="bench_A"):
                with contextlib.redirect_stdout(io.StringIO()) as output:
                    code = console.main(["--port", "fixture", "--command", "model SEN0592",
                                         "--command", "read realtime", "--json"])
        report = json.loads(output.getvalue())
        self.assertEqual((code, report["fixture"]), (0, "serial-console"))
        self.assertEqual(report["results"][-1]["data"], DONE["data"])
        self.assertEqual(len(ClosedSerial.created), 1)
        port = ClosedSerial.created[0]
        opened_without_reset(self, port)
        self.assertEqual(len(port._writes), 3)
        self.assertTrue(port._closed)
        self.assertGreater(port.timeout, 0)
        self.assertLessEqual(port.timeout, 2.001)  # Whole-request budget, allowing clock rounding.
        self.assertEqual(port.write_timeout, 2)

    def test_every_byte_boundary_and_exact_limit(self):
        port, client = self.attached()
        message = wire(MODEL, cmd="version", data={"text": "°C"})
        full = message[:-1] + b" " * (2048 - len(message)) + b"\n"
        too_long = full[:-1].replace("°C".encode(), "°F".encode()) + b" \n"
        stream = (b"> SEN059X ignored\n" + too_long +
                  b"a" * 2048 + message + b"SEN059X {bad}\n" + full)
        port.chunks = [bytes([byte]) for byte in stream]
        result = client.command("ver").summary()
        self.assertEqual(result["data"], {"text": "°C"})
        self.assertEqual(port.chunks, [])
        self.assertEqual(len(client.lines.line), 0)

    def test_invalid_lines_do_not_supply_a_terminal(self):
        # A later clean, separately issued query must work after every damaged line.
        bad = [RAW[1].rstrip() + b" " * 2048 + b"\n", b"> " + RAW[1],
               b"SEN059X {\xff}\n", b"SEN059X [1]\n", wire(MODEL, v=2),
               wire(MODEL, req=True), wire(MODEL, v=True), wire(MODEL, phase="success"),
               RAW[1].replace(b'"v":1', b'"v":0,"v":1'), wire(MODEL, detail=None)]
        for line in bad:
            with self.subTest(line=line[:36]):
                port, client = self.attached()
                port.chunks = [line]
                self.assertEqual(client.command("model SEN0592").summary()["outcome"], "unknown")
                port.chunks = [wire(MODEL, req=3, cmd="status")]
                self.assertEqual(client.command("status").summary()["outcome"], "success")

    def test_deadline_includes_trickling_partial_line(self):
        port, client = self.attached()
        port.delay = 0.25
        port.chunks = [b"S", b"E", b"N", b"0", b"5", b"9"]
        row = client.command("read realtime").summary()
        self.assertEqual(port.now, 1)
        self.assertEqual(row["outcome"], "unknown")
        port.chunks = [b"X damaged\n" + wire(MODEL, cmd="job status", req=3)]
        self.assertEqual(client.command("job status").summary()["outcome"], "success")
        self.assertEqual(port.writes.count(b"@2 read realtime\n"), 1)

    def test_identifiers_and_phase(self):
        for changes in ({"boot": "0000000000000002"}, {"session": "old"}, {"req": 33},
                        {"cmd": "readreg"}, {"op": None}, {"op": 88}):
            with self.subTest(changes=changes):
                port, client = self.attached()
                port.chunks = [wire(ADMISSION, req=2), wire(dict(DONE, req=2), **changes)]
                self.assertEqual(client.command("read realtime").summary()["outcome"], "unknown")
        for op in (None, 1):
            port, client = self.attached()
            port.chunks = [wire(DONE, req=2, op=op)]
            self.assertEqual(client.command("read realtime").summary()["outcome"], "unknown")

    def test_duplicate_terminal_and_static_denial(self):
        port, client = self.attached()
        port.chunks = [RAW[1] + RAW[1]]
        self.assertEqual(client.command("model SEN0592").summary()["outcome"], "unknown")
        port.chunks = [wire(MODEL, req=3, cmd="config set", code="DISALLOWED", detail=-12)]
        denied = client.command("setaddr 5 confirm").summary()
        self.assertEqual((denied["outcome"], denied["op"], denied["detail"]), ("failed", None, -12))
        port.chunks = [wire(MODEL, req=4, cmd="config set")]
        self.assertEqual(client.command("setbaud 9600").summary()["outcome"], "success")

    def test_serial_run_consumes_trailing_duplicate_in_separate_read(self):
        port = Port()
        terminal = wire(MODEL, cmd="version")
        port.chunks = [RAW[0], terminal, terminal]
        args = SimpleNamespace(timeout=0.1, command=["version"], reconcile=None, json=True)
        with patch.object(console.secrets, "token_hex", return_value="bench_A"):
            with contextlib.redirect_stdout(io.StringIO()) as output:
                self.assertEqual(console.run(port, args), 1)
        self.assertEqual(json.loads(output.getvalue())["results"][-1]["outcome"], "unknown")
        self.assertEqual(port.chunks, [])

    def test_partial_record_during_live_closure(self):
        terminal = wire(MODEL, cmd="version")
        for tail, expected_error in ((terminal, None), (b"SEN059X {", "incomplete trailing console record"),
                                     (b"ordinary output" * 60, None)):
            with self.subTest(tail=tail[:16]):
                port = Port()
                port.delay = 0.002
                port.chunks = [RAW[0], terminal] + [tail[i:i + 2] for i in range(0, len(tail), 2)]
                args = SimpleNamespace(timeout=0.6, command=["version"], reconcile=None, json=True)
                client = console.Console(port, args.timeout, clock=lambda: port.now)
                with patch.object(console, "Console", return_value=client), \
                        patch.object(console.secrets, "token_hex", return_value="bench_A"), \
                        contextlib.redirect_stdout(io.StringIO()) as output:
                    code = console.run(port, args)
                report = json.loads(output.getvalue())
                self.assertEqual(report.get("error"), expected_error)
                self.assertEqual(code, int(tail == terminal or expected_error is not None))
                if tail == terminal:
                    self.assertEqual(report["results"][-1]["outcome"], "unknown")
                if tail.startswith(b"ordinary"):
                    self.assertLess(port.now, 0.06)
                self.assertLess(port.now, 0.66)

    def test_overflowed_json_number_cannot_enter_result(self):
        port, client = self.attached()
        port.chunks = [wire(MODEL, cmd="version", data={"n": 12345}).replace(b"12345}", b"1e500}")]
        self.assertEqual(client.command("ver").summary()["outcome"], "unknown")
        port.chunks = [wire(MODEL, req=3, cmd="status")]
        self.assertEqual(client.command("status").summary()["outcome"], "success")

    def test_measurement_credit_and_historical_sample(self):
        for code, disposition, fresh, present in (("OK", "Ok", True, True),
                                                   ("IO", "Ok", True, True),
                                                   ("OK", "Failed", True, True),
                                                   ("OK", "Ok", False, True),
                                                   ("OK", "Ok", True, False)):
            with self.subTest(code=code, disposition=disposition, fresh=fresh, present=present):
                data = copy.deepcopy(DONE["data"])
                data["disposition"] = disposition
                data["sample"]["fresh"] = fresh
                if not present:
                    data["previousSample"] = data.pop("sample")
                port, client = self.attached()
                port.chunks = [wire(ADMISSION, req=2), wire(DONE, req=2, code=code, data=data)]
                result = client.command("read realtime").summary()
                self.assertEqual(result["outcome"] == "success",
                                 code == "OK" and disposition == "Ok" and fresh and present)

    def test_real_dispatcher_failure_signed_detail(self):
        lines = (ROOT / "docs/examples/cli-transcript.txt").read_bytes().splitlines(True)
        start = next(i for i, line in enumerate(lines) if line.strip() == b"> @7 read temperature")
        port, client = self.attached()
        for req in range(2, 7):
            port.chunks = [wire(MODEL, req=req, cmd="status")]
            client.command("status")
        port.chunks = [b"".join(lines[start + 1:start + 3])]
        row = client.command("read temperature").summary()
        self.assertEqual((row["code"], row["detail"], row["outcome"]), ("IO", -59, "failed"))
        self.assertIsNone(row["data"]["sample"])
        self.assertIs(row["data"]["previousSample"]["fresh"], False)

    def test_measurement_must_match_admission_and_sample_binding(self):
        for field, wrong in (("model", "SEN0591"), ("address", 5), ("bindingGeneration", 123),
                             ("register", 0x010A), ("kind", "echo")):
            for change_outer in (False, True):
                with self.subTest(field=field, change_outer=change_outer):
                    port, client = self.attached()
                    data = copy.deepcopy(DONE["data"])
                    data["sample"][field] = wrong
                    if change_outer:
                        data[field] = wrong
                    port.chunks = [wire(ADMISSION, req=2), wire(DONE, req=2, data=data)]
                    self.assertEqual(client.command("read realtime").summary()["outcome"], "failed")

    def test_measurement_requires_typed_binding_and_usable_sample(self):
        for damaged in ({"address": True}, {"bindingGeneration": 1.0}, {"kind": "echo"}):
            port, client = self.attached()
            port.chunks = [wire(ADMISSION, req=2, data=dict(ADMISSION["data"], **damaged)), wire(DONE, req=2)]
            self.assertEqual(client.command("read realtime").summary()["outcome"], "failed")
        for field, wrong in (("unit", "degC"), ("quality", "Unobserved"), ("raw", None),
                             ("raw", 65536), ("observationMs", None)):
            for command in ("read realtime", "watch realtime 1 1", "readreg 0x0101"):
                with self.subTest(command=command, field=field):
                    port, client = self.attached()
                    data = copy.deepcopy(DONE["data"])
                    data["sample"][field] = wrong
                    cmd = command.split()[0]
                    port.chunks = [wire(ADMISSION, req=2, cmd=cmd), wire(DONE, req=2, cmd=cmd, data=data)]
                    self.assertEqual(client.command(command).summary()["outcome"], "failed")

    def test_control_and_original_can_arrive_in_either_order(self):
        for reverse in (False, True):
            port, client = self.attached()
            port.chunks = [wire(ADMISSION, req=2)]
            read = client.wait(client.start("read realtime"), admission=True)
            self.assertEqual(read.op, 1)
            control = wire(MODEL, req=3, cmd="cancel", data={"targetOp": 1})
            stopped = wire(DONE, req=2, code="ABORTED", data={"disposition": "Cancelled"})
            port.chunks = [stopped + control if reverse else control + stopped]
            self.assertEqual(client.command("stop 1").summary()["outcome"], "success")
            row = client.wait(read).summary()
            self.assertEqual((row["outcome"], row["code"], row["disposition"]),
                             ("failed", "ABORTED", "Cancelled"))

    def test_write_loss_reconcile_original_only(self):
        cmd = "config set threshold 750 confirm"
        port, client = self.attached()
        data = write_result("threshold", 750)
        accept = dict(ADMISSION, cmd="config set", req=2, op=17,
                      data={k: data[k] for k in ("key", "scope", "requested", "register", "model",
                            "bindingGeneration", "address", "baud", "destination", "oldEndpoint", "newEndpoint")})
        verified = dict(accept, phase="done", code="OK", detail=0, data=data)
        port.chunks = [wire(accept), wire(verified, session="old")]
        old = client.command(cmd).summary()
        self.assertEqual((old["op"], old["outcome"]), (17, "unknown"))
        self.assertEqual(port.writes, [b"@1 session bench_A\n", b"@2 config set threshold 750 confirm\n"])
        for session in ("bench_A", "stale"):
            port, new = self.attached("bench_B")
            nested = dict(verified, session=session)
            port.chunks = [wire(MODEL, session="bench_B", cmd="job status"),
                           wire(MODEL, session="bench_B", req=3, cmd="result", data={"result": nested})]
            self.assertEqual(new.reconcile(old), nested if session == "bench_A" else None)
            self.assertEqual(port.writes, [b"@1 session bench_B\n", b"@2 job status\n", b"@3 result 17\n"])

        for label in ("config set threshold 900 confirm", "config set angle 750 confirm",
                      "config set threshold 750", "setaddr 750 confirm"):
            port, new = self.attached("bench_B")
            port.chunks = [wire(MODEL, session="bench_B", cmd="job status"),
                           wire(MODEL, session="bench_B", req=3, cmd="result", data={"result": verified})]
            self.assertIsNone(new.reconcile(dict(old, command=label)))

        for field, wrong in (("register", 0x0205), ("bindingGeneration", 2), ("destination", 255),
                             ("model", "SEN0591"), ("oldEndpoint", dict(address=2, baud=115200)),
                             ("observed", 749), ("requested", 749)):
            with self.subTest(field=field):
                damaged = dict(verified, data=dict(data, **{field: wrong}))
                port, client = self.attached()
                port.chunks = [wire(accept), wire(damaged)]
                self.assertEqual(client.command(cmd).summary()["outcome"], "unknown")
                port, new = self.attached("bench_B")
                port.chunks = [wire(MODEL, session="bench_B", cmd="job status"),
                               wire(MODEL, session="bench_B", req=3, cmd="result", data={"result": damaged})]
                self.assertIsNone(new.reconcile(old))
                self.assertEqual(len(port.writes), 3)

        failed = dict(verified, code="IO", detail=-311, data=dict(data, disposition="Failed", verified=False))
        port, client = self.attached()
        port.chunks = [wire(accept), wire(failed)]
        row = client.command(cmd).summary()
        self.assertEqual((row["outcome"], row["code"], row["detail"]), ("failed", "IO", -311))
        port, new = self.attached("bench_B")
        port.chunks = [wire(MODEL, session="bench_B", cmd="job status"),
                       wire(MODEL, session="bench_B", req=3, cmd="result", data={"result": failed})]
        self.assertEqual(new.reconcile(old), failed)

    def test_retained_write_uses_operator_units_and_aliases(self):
        cases = (("setaddr 7 confirm", {"key": "address", "scope": "addressed", "requested": 7}),
                 ("setbaud 9600 confirm", {"key": "baud", "scope": "addressed",
                                           "requested": 3, "newEndpoint": {"baud": 9600}}),
                 ("broadcast set uart-unit mm confirm", {"key": "uart-unit", "scope": "send-only", "requested": 0}),
                 ("config set uart-unit us confirm", {"key": "uart-unit", "scope": "addressed", "requested": 1}))
        for command, data in cases:
            with self.subTest(command=command):
                self.assertTrue(console.matches_saved_write(command.split(), data))
                words = command.split()
                words[-2] = "4"
                self.assertFalse(console.matches_saved_write(words, data))

    def test_baud_reconciliation_requires_register_word_and_endpoint_rate(self):
        old = dict(command="setbaud 9600 confirm", cmd="config set", session="bench_A",
                   boot=ATTACH["boot"], req=5, op=2)
        for word, rate, observed, expected in ((3, 9600, 3, True), (4, 9600, 4, False),
                                               (3, 9600, 4, False), (3, 14400, 3, False),
                                               (3.0, 9600, 3, False), (3, 9600.0, 3, False)):
            with self.subTest(word=word, rate=rate, observed=observed):
                port, client = self.attached("bench_B")
                data = write_result("baud", word)
                data.update(newEndpoint={"address": 1, "baud": rate}, observed=observed)
                terminal = dict(DONE, cmd=old["cmd"], req=5, op=2, data=data)
                port.chunks = [wire(MODEL, session="bench_B", cmd="job status"),
                               wire(MODEL, session="bench_B", req=3, cmd="result", data={"result": terminal})]
                self.assertEqual(client.reconcile(old), terminal if expected else None)
                self.assertEqual(port.writes, [b"@1 session bench_B\n", b"@2 job status\n", b"@3 result 2\n"])

    def test_retained_send_only_cannot_claim_readback(self):
        old = dict(command="broadcast set baud 9600 confirm", cmd="broadcast set", session="bench_A",
                   boot=ATTACH["boot"], req=5, op=2)
        for observed in (None, 3, 4):
            with self.subTest(observed=observed):
                port, client = self.attached("bench_B")
                data = write_result("baud", 3, vendor=True)
                data.update(observed=observed)
                terminal = dict(DONE, cmd=old["cmd"], req=5, op=2, data=data)
                port.chunks = [wire(MODEL, session="bench_B", cmd="job status"),
                               wire(MODEL, session="bench_B", req=3, cmd="result", data={"result": terminal})]
                self.assertEqual(client.reconcile(old), terminal if observed is None else None)
                self.assertEqual(port.writes, [b"@1 session bench_B\n", b"@2 job status\n", b"@3 result 2\n"])

    def test_saved_read_binding_survives_reconnection(self):
        port, client = self.attached()
        port.chunks = [wire(ADMISSION, req=2)]
        old = client.command("read realtime").summary()
        self.assertEqual(old["admission"]["model"], "SEN0592")
        for model, saved_address, expected in (("SEN0591", 1, "unknown"), ("SEN0592", True, "unknown"),
                                               ("SEN0592", 1, "success")):
            old["admission"]["address"] = saved_address
            data = copy.deepcopy(DONE["data"])
            data["model"] = data["sample"]["model"] = model
            nested = dict(DONE, req=2, data=data)
            port = Port()
            port.chunks = [wire(ATTACH, session="bench_B"),
                           wire(MODEL, cmd="job status", session="bench_B"),
                           wire(MODEL, req=3, cmd="result", session="bench_B", data={"result": nested})]
            with tempfile.TemporaryDirectory() as tmp:
                report = Path(tmp) / "previous.json"
                report.write_text(json.dumps({"results": [old]}), encoding="utf-8")
                args = SimpleNamespace(timeout=0.1, command=None, reconcile=report, json=True)
                with patch.object(console.secrets, "token_hex", return_value="bench_B"):
                    with contextlib.redirect_stdout(io.StringIO()) as output:
                        code = console.run(port, args)
            recovered = json.loads(output.getvalue())["results"][-1]
            self.assertEqual(code == 0, expected == "success")
            self.assertEqual(recovered["outcome"], expected)
            if expected == "success":
                self.assertEqual(recovered["command"], "read")
            self.assertEqual(port.writes, [b"@1 session bench_B\n", b"@2 job status\n", b"@3 result 1\n"])

    def test_reboot_requires_fresh_attachment(self):
        port, client = self.attached()
        port.chunks = [wire(ADMISSION, req=2), wire(DONE, req=2, boot="fedcba0987654321")]
        self.assertEqual(client.command("read realtime").summary()["outcome"], "unknown")
        with self.assertRaises(ValueError):
            client.command("read realtime")

    def test_unattached_reboot_reply_invalidates_pending_job(self):
        port, client = self.attached()
        port.chunks = [wire(ADMISSION, req=2)]
        job = client.wait(client.start("read realtime"), admission=True)
        # A rebooted dispatcher rejects the passive query with a null session.
        port.chunks = [wire(MODEL, cmd="job status", req=3, session=None, boot="fedcba0987654321",
                            code="DISALLOWED") + wire(DONE, req=2)]
        self.assertEqual(client.command("job status").summary()["outcome"], "unknown")
        self.assertEqual(client.wait(job).summary()["outcome"], "unknown")
        self.assertFalse(client.connected)

    def test_reconcile_cli_rejects_mislabeled_saved_write(self):
        old = dict(command="broadcast set address 7 confirm", cmd="config set", session="other",
                   boot=ATTACH["boot"], req=5, op=2, outcome="unknown")
        port = Port()
        port.chunks = [RAW[0]]
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "old.json"
            path.write_text(json.dumps({"results": [old]}), encoding="utf-8")
            ClosedSerial.created.clear()
            with patch.dict(sys.modules, serial=SimpleNamespace(Serial=ClosedSerial)), \
                    patch.object(console, "SerialStream", return_value=port), \
                    patch.object(console.secrets, "token_hex", return_value="bench_A"), \
                    contextlib.redirect_stderr(io.StringIO()) as error, self.assertRaises(SystemExit) as stopped:
                console.main(["--port", "fixture", "--reconcile", str(path), "--json"])
        self.assertEqual(stopped.exception.code, 1)
        opened_without_reset(self, ClosedSerial.created[0])
        self.assertTrue(ClosedSerial.created[0]._closed)
        self.assertIn("saved command", error.getvalue())
        self.assertEqual(port.writes, [b"@1 session bench_A\n"])

    def test_reboot_during_passive_reconciliation_and_command_sequence(self):
        old = dict(command="read realtime", boot=ATTACH["boot"], req=7, op=1,
                   cmd="read", session="other")
        for reconcile in (True, False):
            port, client = self.attached()
            status = dict(MODEL, cmd="job status")
            changed = dict(status, boot="fedcba0987654321")
            combined = wire(status) + wire(changed)
            if reconcile:
                port.chunks = [combined]
                self.assertIsNone(client.reconcile(old))
                self.assertEqual(port.writes[-1], b"@2 job status\n")
                self.assertFalse(client.connected)
            else:
                port.chunks = [RAW[0], combined]
                args = SimpleNamespace(timeout=0.1, command=["job status", "read realtime"],
                                       reconcile=None, json=True)
                with patch.object(console.secrets, "token_hex", return_value="bench_A"):
                    with contextlib.redirect_stdout(io.StringIO()) as output:
                        self.assertEqual(console.run(port, args), 1)
                self.assertIn("boot changed", json.loads(output.getvalue())["error"])
                self.assertNotIn(b"@3 read realtime\n", port.writes)

    def test_short_write_requires_fresh_attachment(self):
        port, client = self.attached()
        port.write = lambda data, timeout: 1
        self.assertEqual(client.command("read realtime").summary()["outcome"], "unknown")
        with self.assertRaises(ValueError):
            client.command("read realtime")

    def test_bad_handshake_and_command_bounds(self):
        for damaged in (wire(ATTACH, v=2), wire(ATTACH, session="prior"),
                        wire(ATTACH, boot="BAD"), wire(ATTACH, data={"board": "unknown"})):
            port = Port()
            port.chunks = [damaged]
            client = console.Console(port, clock=lambda: port.now)
            self.assertEqual(client.attach("bench_A").summary()["outcome"], "unknown")
            with self.assertRaises(ValueError):
                client.start("version")
        port, client = self.attached()
        for command in ("", "ver\nread echo", "read " + "x" * 65, "x " * 10, " " * 192, "é"):
            with self.assertRaises(ValueError):
                client.start(command)
        client.next_req = 4294967295
        port.chunks = [wire(MODEL, cmd="version", req=4294967295)]
        self.assertEqual(client.command("ver").summary()["outcome"], "success")
        with self.assertRaises(ValueError):
            client.start("ver")


if __name__ == "__main__":
    unittest.main()
