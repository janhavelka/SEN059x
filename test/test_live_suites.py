import contextlib
import io
import json
from pathlib import Path
import sys
from types import SimpleNamespace
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "examples/python"))
import sen059x_console as console
import sen059x_live as live


class FixtureStream:
    """Reply to a threshold case; an optional fault edits or delays one terminal."""

    def __init__(self, fault):
        self.fault = fault
        self.now = 0
        self.pending = []
        self.commands = []
        self.word = 100
        self.target = dict(model="SEN0592", address=1, baud=115200, hostBaud=115200,
                           addressPolicy="dfrobot-isolated")
        self.endpoint = dict(address=1, baud=115200)

    def read(self, timeout):
        if self.pending:
            return self.pending.pop(0)
        self.now += timeout
        return b""

    def write(self, wire, timeout):
        seq, command = wire.decode().strip().split(" ", 1)
        req = int(seq[1:])
        words = command.split()
        self.commands.append(command)
        cmd = console.canonical(words)
        job = console.is_job(cmd, words)
        data = dict(self.target)
        if cmd == "session":
            self.session = words[1]
            data.update(firmwareRevision="test", libraryVersion="test", libraryRevision="unknown",
                        framework="injected", frameworkVersion="1", target="desktop", board="test",
                        dirty=False, libraryDirty=None)
        elif cmd == "config read":
            data.update(key="threshold", register=0x0206, raw=self.word, value=self.word, endpoint=self.endpoint,
                        valid=True, trusted=True, transfers=1, attempts=1)
        elif cmd == "maintenance":
            data["granted"] = True
        elif cmd in ("config set", "broadcast set"):
            vendor = cmd == "broadcast set"
            value = int(words[3])
            data.update(key="threshold", register=0x0206, requested=value,
                        destination=255 if vendor else 1, scope="send-only" if vendor else "addressed",
                        oldEndpoint=self.endpoint.copy(), newEndpoint=self.endpoint.copy())
            if not job:
                data.update(preview=True, transfers=0)
            else:
                self.word = value
                data.update(transfers=1 if vendor else 2, attempts=1 if vendor else 2, acknowledged=not vendor,
                            verified=not vendor, effectUncertain=vendor, observed=None if vendor else value,
                            writeTx="complete", txCode="OK", txDetail=0, primary=dict(code="OK", detail=0),
                            cleanupCode="OK", cleanupDetail=0, settlementRequired=False,
                            ackOrigin="unknown" if vendor else "device", endpointTrusted=True)
                if not vendor:
                    data.update(ackCode="OK", ackDetail=0, readback=dict(code="OK", detail=0))
        record = dict(v=1, session=self.session, boot="0123456789abcdef", req=req, cmd=cmd,
                      op=req if job else None, data=data, phase="done", code="OK", detail=0)

        def encode(record):
            return b"SEN059X " + json.dumps(record).encode() + b"\n"

        if job:
            data["bindingGeneration"] = 1
            admission = {key: data[key] for key in ("model", "address", "baud", "bindingGeneration",
                         "register", "key", "scope", "requested", "destination", "oldEndpoint",
                         "newEndpoint") if key in data}
            accepted = dict(record, phase="accepted", code=None, detail=None, data=admission)
            count = self.fault(command, accepted)
            self.pending.extend([encode(accepted)] * count)
            data["disposition"] = "Ok"
        count = self.fault(command, record)
        self.pending.extend([encode(record)] * count)
        return len(wire)


class LiveSuitesTests(unittest.TestCase):
    def exercise(self, suite, fault=lambda cmd, record: 1, *, value="750", model="SEN0592"):
        stream = FixtureStream(fault)
        stream.target["model"] = model
        client = console.Console(stream, clock=lambda: stream.now)
        args = SimpleNamespace(suite=suite, key="threshold", value=value, model=model,
                               address=1, sensor_baud=115200, isolated=True, fixture="test", port="injected")
        journal = []
        report = live.run(client, args, journal.append)
        return report, stream.commands, journal

    def test_unchanged_word_needs_no_restoration(self):
        for model in ("SEN0591", "SEN0592"):
            for suite in ("commission", "vendor"):
                with self.subTest(model=model, suite=suite):
                    result, commands, _ = self.exercise(suite, value="100", model=model)
                    self.assertEqual(result["outcome"], "passed")
                    self.assertEqual(result["lastVerified"], result["original"])
                    self.assertEqual(result["lastVerified"]["word"], 100)
                    self.assertIs(result["restored"], False)
                    verb = "config" if suite == "commission" else "broadcast"
                    self.assertEqual([cmd for cmd in commands if cmd.endswith(" confirm")],
                                     [f"{verb} set threshold 100 confirm"])

    def test_vendor_has_independent_read_and_addressed_restoration(self):
        result, commands, rows = self.exercise("vendor")
        self.assertEqual(result["outcome"], "passed")
        self.assertEqual(result["lastVerified"], result["original"])
        self.assertTrue(result["restored"])
        self.assertEqual(commands[5:], ["config read threshold", "broadcast set threshold 750",
                                        "maintenance on isolated", "broadcast set threshold 750 confirm",
                                        "config read threshold", "config set threshold 100",
                                        "maintenance on isolated", "config set threshold 100 confirm"])
        sends = [r for r in rows if r.get("pendingChange")]
        self.assertEqual([r["pendingChange"]["requested"] for r in sends], [750, 100])
        self.assertEqual(sends[0]["original"]["word"], 100)

    def test_invalid_original_or_wrong_preview_prevents_first_write(self):
        for field, value, target in (("raw", 65535, "config read threshold"),
                                     ("raw", 749, "config read threshold"),
                                     ("value", 100.0, "config read threshold"),
                                     ("register", 0x0208, "config read threshold"),
                                     ("oldEndpoint", {"address": True, "baud": 115200}, "config set threshold 750"),
                                     ("requested", 749, "config set threshold 750")):
            def fault(cmd, record):
                if cmd == target:
                    record["data"][field] = value
                return 1
            with self.subTest(field=field):
                result, commands, _ = self.exercise("commission", fault)
                self.assertEqual(result["outcome"], "stopped")
                self.assertFalse(any(c.endswith(" confirm") for c in commands))
                if target == "config read threshold":
                    self.assertIsNone(result["lastVerified"])

    def test_unknown_or_contradictory_send_stops_before_restoration(self):
        for scenario in ("silent", "ack", "duplicate-preview", "mismatched-readback", "terminal-detail"):
            def fault(cmd, record):
                if record["phase"] != "done":
                    return 1
                if cmd == "broadcast set threshold 750" and scenario == "duplicate-preview":
                    return 2
                if cmd.endswith(" confirm") and scenario == "silent":
                    return 0
                if cmd.endswith(" confirm") and scenario == "ack":
                    record["data"]["acknowledged"] = True
                if cmd == "broadcast set threshold 750 confirm" and scenario == "terminal-detail":
                    record["detail"] = -311
                if cmd == "config read threshold" and scenario == "mismatched-readback":
                    if record["data"]["raw"] == 750:
                        record["data"].update(raw=749, value=749)
                return 1
            with self.subTest(scenario=scenario):
                result, commands, _ = self.exercise("vendor", fault)
                self.assertEqual(result["outcome"], "stopped")
                self.assertNotIn("restored", result)
                sent = [c for c in commands if c.endswith(" confirm")]
                if scenario == "terminal-detail":
                    self.assertEqual(commands[-1], "broadcast set threshold 750 confirm")
                self.assertEqual(len(sent), 0 if scenario == "duplicate-preview" else 1)
                if sent:
                    self.assertEqual(result["pendingChange"]["requested"], 750)
                expected_last = 749 if scenario == "mismatched-readback" else 100
                self.assertEqual(result["lastVerified"]["word"], expected_last)

    def test_conflicting_vendor_job_evidence_stops_after_one_confirmation(self):
        for phase, field, value in (("accepted", "register", 0x0205), ("done", "address", 17),
                                    ("done", "bindingGeneration", 2), ("done", "attempts", 3),
                                    ("done", "ackOrigin", "device"), ("done", "ackCode", "OK"),
                                    ("done", "primary", {"code": "IO", "detail": -311}),
                                    ("done", "primary", {"code": "OK", "detail": -311}),
                                    ("done", "cleanupDetail", -311),
                                    ("done", "readback", {"code": "OK", "detail": 0})):
            def fault(cmd, record):
                if cmd == "broadcast set threshold 750 confirm" and record["phase"] == phase:
                    record["data"][field] = value
                return 1
            with self.subTest(phase=phase, field=field):
                result, commands, _ = self.exercise("vendor", fault)
                self.assertEqual(result["outcome"], "stopped")
                self.assertEqual(result["pendingChange"]["requested"], 750)
                self.assertEqual(commands[-1], "broadcast set threshold 750 confirm")

    def test_isolation_and_argument_validation_before_opening_port(self):
        base = ["--port", "fixture", "--fixture", "test", "--model", "SEN0591", "--address", "1",
                "--sensor-baud", "115200"]
        for args in (["vendor", "angle", "1"], ["commission", "range", "1"],
                     ["--isolated", "vendor", "threshold", "3001"],
                     ["--isolated", "vendor", "angle", "2 confirm"]):
            with self.subTest(args=args), self.assertRaises(SystemExit) as rejected, \
                    contextlib.redirect_stderr(io.StringIO()):
                live.main(base + args)
            self.assertEqual(rejected.exception.code, 2)

    def test_console_port_opens_with_dtr_and_rts_low(self):
        class ClosedSerial:
            """Unopened pyserial stand-in recording attribute writes and open()."""

            def __init__(self, *args, **kwargs):
                self.__dict__["events"] = [("Serial", args, kwargs)]
                ports.append(self)

            def __setattr__(self, name, value):
                self.events.append((name, value))
                super().__setattr__(name, value)

            def open(self):
                self.events.append(("open",))

            def __enter__(self):
                return self

            def __exit__(self, *exc):
                self.events.append(("close",))

        ports = []
        argv = ["--port", "fixture", "--fixture", "test", "--model", "SEN0592", "--address", "1",
                "--sensor-baud", "115200", "block", "0x0100", "3"]
        with patch.dict(sys.modules, serial=SimpleNamespace(Serial=ClosedSerial)), \
                patch.object(live, "run", return_value={"outcome": "passed"}) as run:
            self.assertEqual(live.main(argv), 0)
        self.assertEqual(len(ports), 1)
        events = ports[0].events
        self.assertEqual(events[0], ("Serial", (), {}))
        self.assertEqual(events.count(("open",)), 1)
        opened = events.index(("open",))
        self.assertEqual(dict(events[1:opened]),
                         dict(port="fixture", baudrate=115200, timeout=0, dtr=False, rts=False))
        self.assertEqual(events[opened + 1:], [("close",)])
        self.assertIs(run.call_args.args[0].stream.port, ports[0])


if __name__ == "__main__":
    unittest.main()
