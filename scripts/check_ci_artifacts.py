#!/usr/bin/env python3
"""Inspect the named artifact directories downloaded from one release matrix run."""

import hashlib
import json
from pathlib import Path, PurePosixPath
import re
import struct
import subprocess
import sys

from elftools.elf.elffile import ELFFile


def check_campaign(path, revision):
    profiles = {}
    cases = transcripts = 0
    summary = None
    with path.open(encoding="utf-8") as stream:
        for line in stream:
            row = json.loads(line)
            kind = row["type"]
            if summary is not None:
                raise ValueError("Unexpected campaign record after the summary")
            if kind in ("profile", "transcript"):
                if row["commit"] != revision or row["boardExecution"] is not False:
                    raise ValueError(f"Unexpected campaign origin for {row['profile']}")
                if kind == "profile":
                    profiles[row["profile"]] = row
                else:
                    transcripts += 1
            elif kind == "case":
                if row["passed"] is not True:
                    raise ValueError(f"Failed host case {row['case']}")
                cases += 1
            elif kind == "summary":
                summary = row["passed"], row["transcripts"]
            else:
                raise ValueError(f"Unexpected campaign record: {kind}")
    expected = {"sen059x-cli-esp32s3", "sen059x-cli-fieldcore-esp32s3", "espidf_basic"}
    if not cases or not transcripts or summary != (cases, transcripts) or profiles.keys() != expected:
        raise ValueError("Incomplete host campaign")
    print(f"Host campaign: {cases} passed cases, {transcripts} transcripts, {len(profiles)} profiles")
    return profiles


def check_console(directory, profile):
    # setup() loads the constant ConsoleIdentity aggregate from flash. Read its six
    # pointers from the ELF, without depending on objdump's nearest symbol name.
    setup = (directory / "setup.txt").read_text(encoding="utf-8")
    with (directory / "firmware.elf").open("rb") as stream:
        section = ELFFile(stream).get_section_by_name(".flash.rodata")
        base, data = section["sh_addr"], section.data()
    fields = ("framework", "frameworkVersion", "target", "board")
    expected = [profile["hostIdentity"][key] for key in fields]
    state = "dirty" if profile["dirty"] else "clean"
    for literal in re.findall(r"\bl32r\b[^\n]*?\(([0-9a-f]+)(?:\s|[)])", setup):
        offset = int(literal, 16) - base
        if not 0 <= offset <= len(data) - 24:
            continue
        pointers = struct.unpack_from("<6I", data, offset)
        if not all(base <= ptr < base + len(data) for ptr in pointers):
            continue
        offsets = [ptr - base for ptr in pointers]
        values = [data[start:start + 128].partition(b"\0")[0] for start in offsets]
        commit = values[0].decode("ascii", errors="replace")
        if (re.fullmatch(r"[a-f0-9]{4,40}", commit) and profile["commit"].startswith(commit)
                and values[1:] == [v.encode("ascii") for v in [state, *expected]]):
            print(f"{directory.name}: {commit} {state}, " + ", ".join(expected))
            return
    raise ValueError(f"{directory.name}: setup() identity differs from {profile['profile']}")


def check_install(artifacts, name):
    archive = artifacts / name / "sen059x.tar.gz"
    installed = artifacts / f"installed-{name}"
    digest = hashlib.sha256(archive.read_bytes()).hexdigest()
    if digest != (installed / "archive.sha256").read_text().split()[0]:
        raise ValueError(f"{name}: downloaded and installed tarballs differ")
    inventory = {PurePosixPath(line) for line in (installed / "inventory.txt").read_text().splitlines()}
    sources = {p for p in inventory if p.suffix == ".cpp"}
    compiled = []
    for row in json.loads((installed / "compile_commands.json").read_bytes()):
        if "__idf_sen059x.dir" in row["command"]:
            build = PurePosixPath(row["directory"].replace("\\", "/"))
            source = PurePosixPath(row["file"].replace("\\", "/"))
            compiled.append(source.relative_to(build.parent / "components/sen059x"))
    if not sources or sorted(compiled) != sorted(sources):
        raise ValueError(f"{name}: installed compiler inputs differ from the archive inventory")
    check_linked_api(installed)
    print(f"{name}: {digest}, {len(compiled)} installed sources, linked request, reply and health")


def check_linked_api(installed):
    with (installed / "sen059x_package_consumer.elf").open("rb") as stream:
        symbols = ELFFile(stream).get_section_by_name(".symtab")
        if symbols is None:
            raise ValueError(f"{installed.name}: consumer ELF has no symbol table")
        functions = {s.name: s["st_value"] for s in symbols.iter_symbols()
                     if s["st_info"]["type"] == "STT_FUNC" and s["st_info"]["bind"] == "STB_GLOBAL"
                     and isinstance(s["st_shndx"], int)}
    decoded = subprocess.run(["c++filt"], input="\n".join(functions) + "\n",
                             capture_output=True, text=True, check=True).stdout.splitlines()
    addresses = {signature.partition("(")[0]: address
                 for signature, address in zip(decoded, functions.values(), strict=True)}
    link_map = (installed / "sen059x_package_consumer.map").read_text(encoding="utf-8")
    for symbol, source in (("SEN059x::buildReadRegisters", "ReadCodec"),
                           ("SEN059x::validateReadResponseExpected", "ReadCodec"),
                           ("SEN059x::DeviceHealth::isOnline", "DeviceHealth")):
        if symbol not in addresses:
            raise ValueError(f"{installed.name}: missing ELF definition for {symbol}")
        address = addresses[symbol]
        # Match the input section's address and archive member. The linker's
        # separate symbol-name row may be mangled or demangled on different hosts.
        member = re.escape(f"esp-idf/sen059x/libsen059x.a({source}.cpp.obj)")
        if not re.search(rf"^[ \t]*0x0*{address:x}[ \t]+0x[0-9a-f]+[ \t]+{member}[ \t]*$", link_map, re.M):
            raise ValueError(f"{installed.name}: {symbol} at {address:#x} is missing from {source} in the map")
        print(f"{installed.name}: {symbol} at {address:#x} from {source}.cpp.obj")


def main(artifacts, revision):
    html = artifacts / "public-reference"
    # Doxygen escapes capital letters in filenames on case-insensitive hosts.
    health_pages = [p for p in html.glob("class*.html")
                    if p.stem.replace("_", "").lower() == "classsen059x11devicehealth"]
    if ("SEN059x" not in (html / "index.html").read_text(encoding="utf-8")
            or len(health_pages) != 1 or "isOnline" not in health_pages[0].read_text(encoding="utf-8")):
        raise ValueError("Public HTML is missing the project index or DeviceHealth::isOnline")
    print(f"Public HTML: index.html and {health_pages[0].name} (DeviceHealth::isOnline)")
    for name in ("platformio-archive", "compote-archive"):
        check_install(artifacts, name)
    profiles = check_campaign(artifacts / "runner-evidence/campaign.jsonl", revision)
    check_console(artifacts / "arduino-primary-console", profiles["sen059x-cli-esp32s3"])
    check_console(artifacts / "arduino-fieldcore-console", profiles["sen059x-cli-fieldcore-esp32s3"])


if __name__ == "__main__":
    main(Path(sys.argv[1]), sys.argv[2])
