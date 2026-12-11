"""Build the two desktop application fixtures and replay the SEN059x runner suites."""

import argparse
from collections import Counter
from dataclasses import dataclass
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys

from campaign_faults import run_faults
from test_machine_protocol import ROOT, Script

sys.path.insert(0, str(ROOT / "examples/python"))
from sen059x_console import Console


@dataclass
class Profile:
    name: str
    executable: list
    delay_ms: int
    framework: str


class CapturedPort:
    """Release captured console bytes to the client after checking its exact outbound command."""

    def __init__(self):
        self.sent = None
        self.chunk = b""
        self.now = 0.0

    def write(self, data, timeout):
        assert self.sent is None
        self.sent = data
        return len(data)

    def read(self, timeout):
        if not self.chunk:
            self.now += timeout
            return b""
        chunk, self.chunk = self.chunk, b""
        return chunk


def correlate(script):
    port = CapturedPort()
    requests = {}
    policies = {}
    policy = "standard"
    client = None
    for i, (step, output) in enumerate(zip(script.steps, script.output[1:]), 1):
        if step.startswith((">@", "!@", "^@")):
            prefix, command = step[1:].split(" ", 1)
            if command.startswith("session "):
                if client is not None and getattr(script, "injections", {}).get("restartBefore"):
                    assert not client.connected and client.connection_error == "boot changed, attach a fresh session"
                    assert all(req.error == client.connection_error for owner, req in requests.values()
                               if owner is client and req.terminal is None)
                client = Console(port, clock=lambda: port.now)
                port.chunk = output
                req = client.attach(command.split()[1])
                assert req.summary()["outcome"] == "success"
                output = b""
            else:
                req = client.start(command)
            assert req.req == int(prefix[1:]) and port.sent == (step[1:] + "\n").encode()
            port.sent = None
            requests[i] = (client, req)
            policies[i] = policy
        if client:
            client.receive(output)
        if i in requests and req.cmd == "profile":
            r = req.terminal
            if r and r["code"] == "OK":
                policy = r["data"]["addressPolicy"]
    return {i: owner.wait(req).summary() for i, (owner, req) in requests.items()}, policies


class Evidence:
    def __init__(self, stream, source):
        self.stream = stream
        self.source = source
        self.sequence = 0
        self.counts = Counter()
        self.seen = set()
        self.last = None

    def write(self, kind, **fields):
        print(json.dumps(dict(type=kind, **fields), separators=(",", ":"), allow_nan=False),
              file=self.stream)

    def cases(self, profile, sku, suite):
        def emit(case, script, start, end, register, expected, actual):
            key = (profile.name, sku, suite, case)
            assert key not in self.seen, key
            self.seen.add(key)
            if self.last is not script:
                self.sequence += 1
                self.last = script
                self.answers, self.policies = correlate(script)
                steps = [dict(input=step, output=output.decode("utf-8"),
                              tx=[dict(baud=baud, frame=frame.hex(" ")) for baud, frame in traffic])
                         for step, output, traffic in zip(script.steps, script.output[1:], script.tx_at[1:])]
                self.write("transcript", id=self.sequence, **self.source, profile=profile.name,
                           sku=sku, backend=script.executable, boardExecution=False,
                           startup=script.output[0].decode("utf-8"), steps=steps,
                           injections=getattr(script, "injections", {}))
            summary = self.answers[start]
            actual = actual.copy()
            if "outcome" in expected:
                actual["outcome"] = summary["outcome"]
                actual["error"] = summary.get("error")
            outcome = expected.get("outcome", "success" if expected.get("code", "OK") == "OK" else "failed")
            correct = actual == expected and summary["outcome"] == outcome
            if case in ("stale-terminal", "reboot-after-write"):
                correct &= self.answers[end]["outcome"] == "success"
                if case == "reboot-after-write":
                    interrupted = self.answers[start + 1]
                    correct &= interrupted.get("error") == expected["error"]
            traffic = [frame.hex(" ") for batch in script.tx_at[start:end + 1] for _, frame in batch]
            self.write("case", sku=sku, profile=profile.name, suite=suite, case=case, fixture="host",
                       transcript=self.sequence, steps=[start, end], command=summary["command"],
                       register=register, policy=self.policies[start], wireCount=len(traffic),
                       wire=traffic, code=summary.get("code"), detail=summary.get("detail"),
                       disposition=summary.get("disposition"), expectedOutcome=outcome, clientOutcome=summary["outcome"],
                       expected=expected, actual=actual, passed=bool(correct))
            if not correct:
                raise AssertionError((key, expected, actual, summary))
            self.counts[key[:3]] += 1
        return emit


def build_fixtures(build):
    if not (build / "CMakeCache.txt").exists():
        subprocess.run(["cmake", "-S", str(ROOT / "test/native"), "-B", str(build),
                        "-G", "Ninja", "-DCMAKE_BUILD_TYPE=Release"], check=True)
    subprocess.run(["cmake", "--build", str(build), "--config", "Release", "--target",
                    "machine_parity", "idf_monitor"], check=True)
    def binary(name):
        filename = name + (".exe" if os.name == "nt" else "")
        return str(next(p for p in (build / filename, build / "Release" / filename) if p.is_file()))
    arduino = binary("machine_parity")
    return [Profile("sen059x-cli-esp32s3", [arduino, "3.3.12"], 10, "Arduino-ESP32 3.3.12"),
            Profile("sen059x-cli-fieldcore-esp32s3", [arduino, "3.3.11"], 10, "Arduino-ESP32 3.3.11"),
            Profile("espidf_basic", [binary("idf_monitor")], 18, "ESP-IDF 5.5.5")]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--build-dir", type=Path, default=ROOT / ".pio/runner-host")
    parser.add_argument("--output", type=Path, help="JSONL evidence (default: build-dir/campaign.jsonl)")
    suites = ("addressed", "vendor", "blocks", "faults")
    parser.add_argument("--suite", choices=("all", *suites), default="all")
    args = parser.parse_args()
    if not __debug__:
        parser.error("run with Python assertions enabled")
    build = args.build_dir.resolve()
    profiles = build_fixtures(build)
    output = args.output or build / "campaign.jsonl"
    def git(*args):
        return subprocess.check_output(["git", "-C", str(ROOT), *args]).decode().strip()
    dirty = bool(git("diff", "--name-only", "HEAD") or git("ls-files", "--others", "--exclude-standard"))
    source = dict(commit=git("rev-parse", "HEAD"), dirty=dirty)
    with output.open("w", encoding="utf-8") as file:
        evidence = Evidence(file, source)
        for profile in profiles:
            exe = Path(profile.executable[0])
            handshake = Script(profile.executable, True).run()
            identity = handshake.answer(1)["data"]
            assert not handshake.tx
            if profile.name != "espidf_basic":
                assert identity["target"] == "esp32s3"
                assert identity["framework"] + " " + identity["frameworkVersion"] == profile.framework
            evidence.write("profile", profile=profile.name, firmwareTarget="esp32s3",
                           firmwareFramework=profile.framework, backend=profile.executable, hostIdentity=identity,
                           hostBinarySHA256=hashlib.sha256(exe.read_bytes()).hexdigest(),
                           boardExecution=False, **source)
            for sku in ("SEN0591", "SEN0592"):
                # Independently enumerated case totals per SKU/profile. The extra range
                # level on SEN0592 contributes preview, refusal, send and separate read.
                # Blocks: SEN0591 admits 18 spans plus a timeout, an exception and 7 refusals.
                # SEN0592 refuses its three configuration pairs instead, so both total 27.
                required = dict(addressed=78, vendor=177 if sku == "SEN0591" else 181, blocks=27, faults=9)
                for suite in suites if args.suite == "all" else (args.suite,):
                    emit = evidence.cases(profile, sku, suite)
                    try:
                        if suite == "faults":
                            run_faults(profile, sku, emit)
                        else:
                            from campaign_operations import run_cases
                            run_cases(profile, sku, suite, emit)
                        count = evidence.counts[profile.name, sku, suite]
                        assert count == required[suite], (profile.name, sku, suite, count, required[suite])
                    except Exception as exc:
                        evidence.write("failure", profile=profile.name, sku=sku, suite=suite,
                                       error=repr(exc))
                        raise
                    print(f"{profile.name} {sku} {suite}: {count} passed")
        evidence.write("summary", passed=sum(evidence.counts.values()), transcripts=evidence.sequence)
    print(f"Evidence: {output}")


if __name__ == "__main__":
    main()
