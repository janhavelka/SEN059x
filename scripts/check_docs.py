"""Check local documentation links, the register-command tables and the active follow-up prompts."""

import csv
import os
from pathlib import Path
import re
from urllib.parse import unquote, urlsplit


ROOT = Path(__file__).resolve().parents[1]
ARCHIVE = ("https://github.com/janhavelka/SEN059x/tree/"
           "9effb6c4315634e3c8ba804d8c26888727befb9a/docs/prompts")
MOVED = {
    "CLI_CONTRACT.md": "docs/cli-contract.md",
    "VERIFICATION.md": "docs/verification.md",
    "VERSIONS.md": "docs/versions.md",
    "OPERATIONS.csv": "docs/reference/protocol/operations.csv",
}
LINK = re.compile(r"\[[^\]\n]*\]\(([^()\s]+)\)")
FOLLOWUP_FILE = re.compile(r"(F[0-9]+)-[a-z0-9-]+\.md")
FOLLOWUP_ROW = re.compile(r"^\| (F[0-9]+) \| `([a-z0-9-]+)` \| ([^|]*?) \|[ \t]*$", re.MULTILINE)
SECTIONS = ["Start", "Inputs", "Work", "Acceptance", "Delegation and self-audit", "Handoff"]
STATUSES = ("Planned", "In progress", "Partial", "Blocked", "Complete")


def prompts_dir(root):
    return root / "docs" / "prompts"


def unfenced_lines(markdown):
    """Yield (line number, text) outside fenced code blocks."""
    fenced = False
    for number, line in enumerate(markdown.splitlines(), 1):
        if line.lstrip().startswith("```"):
            fenced = not fenced
        elif not fenced:
            yield number, line


def heading_anchors(path):
    """Return GitHub-style anchors, including the -1, -2 suffixes of repeated headings."""
    anchors, seen = set(), {}
    for _, line in unfenced_lines(path.read_text(encoding="utf-8")):
        match = re.match(r"^#{1,6}\s+(.+?)\s*$", line)
        if match:
            slug = re.sub(r"[^\w -]", "", match[1].lower()).replace(" ", "-")
            anchors.add(f"{slug}-{seen[slug]}" if slug in seen else slug)
            seen[slug] = seen.get(slug, 0) + 1
    return anchors


def markdown_sources(root):
    sources = sorted(root.glob("*.md"))
    for directory in ("docs", "examples", ".github"):
        for path in sorted((root / directory).rglob("*.md")):
            folders = path.relative_to(root / directory).parts[:-1]
            if not any(part.startswith((".", "build")) or part == "managed_components"
                       for part in folders):
                sources.append(path)
    return sources


def link_hint(root, target):
    """Point a link into a removed prompt at its replacement or the archive."""
    if not target.is_relative_to(prompts_dir(root)):
        return ""
    if target.name in MOVED:
        return f" (moved to {MOVED[target.name]})"
    if target.parent == prompts_dir(root) / "followup":
        return " (see docs/prompts/README.md#history for archived follow-ups)"
    return f" (archived at {ARCHIVE})"


def exists_exactly(root, path, listings):
    """Require the on-disk spelling of every component, as on GitHub and Linux CI."""
    folder = root
    for part in path.relative_to(root).parts:
        if folder not in listings:
            listings[folder] = set(os.listdir(folder)) if folder.is_dir() else set()
        if part not in listings[folder]:
            return False
        folder = folder / part
    return True


def check_links(root=ROOT):
    """Check every local link and Markdown heading anchor, and report all failures at once."""
    root = root.resolve()
    problems, anchors, listings, count = [], {}, {}, 0
    for source in markdown_sources(root):
        where = source.relative_to(root).as_posix()
        for number, line in unfenced_lines(source.read_text(encoding="utf-8")):
            for link in LINK.findall(line):
                url = urlsplit(link)
                if url.scheme or url.netloc:
                    continue
                count += 1
                target = Path(os.path.normpath(source.parent / unquote(url.path))) if url.path else source
                if not target.is_relative_to(root) or not exists_exactly(root, target, listings):
                    problems.append(f"{where}:{number}: missing local link {link}{link_hint(root, target)}")
                elif url.fragment and target.suffix == ".md":
                    if target not in anchors:
                        anchors[target] = heading_anchors(target)
                    if unquote(url.fragment) not in anchors[target]:
                        problems.append(f"{where}:{number}: missing heading {link}")
    if problems:
        raise ValueError(f"{len(problems)} broken local link(s):\n  " + "\n  ".join(problems))
    return count


def check_audit_instructions(name, body, scope):
    """Check the requested audit actions in each independently dispatched prompt."""
    words = " ".join(body.lower().replace("–", "-").split())
    opening = rf"re-?read (?:the )?original prompts? {re.escape(scope.lower())} in full"
    if not re.search(opening, words):
        raise ValueError(f"{name}: must reread original prompt {scope} in full")

    topics = ("requirements coverage", "implementation correctness", "edge cases", "tests",
              "scope", "code simplicity")
    assignments = [sentence for sentence in re.split(r"[.!?]", words)
                   if "parallel" in sentence and re.search(r"sub-?agents?\b", sentence)]
    if not any(all(topic in assignment for topic in topics) for assignment in assignments):
        raise ValueError(f"{name}: must assign all six audit topics to parallel subagents")
    actions = {
        "independent audit": r"fresh.{0,30}independent audit",
        "inspect actual code and diff": r"(?:verify|check|reproduce).{0,75}actual code.{0,20}diff",
        "avoid relying on previous summaries": r"(?:not|rather than|instead of).{0,30}(?:previous|earlier|prior) summar",
        "fix confirmed issues in scope": r"fix.{0,35}confirmed.{0,60}original scope",
        "simplify corrections": r"(?:simple|readable).{0,60}(?:remove|reduce|avoid) unnecessary complexity",
        "verify until complete": r"(?:repeat|rerun).{0,35}verification.{0,65}until.{0,80}(?:satisf|complete)",
        "report findings, fixes and checks": r"concise report.{0,40}findings.{0,30}fixes.{0,45}verification",
    }
    for action, pattern in actions.items():
        if not re.search(pattern, words):
            raise ValueError(f"{name}: missing audit instruction to {action}")


def followup_rows(root):
    """Read the follow-up table rows `| F<n> | `output` | Status |` from the status ledger."""
    progress = (prompts_dir(root) / "PROGRESS.md").read_text(encoding="utf-8")
    rows = {}
    for prompt_id, output, status in FOLLOWUP_ROW.findall(progress):
        if prompt_id in rows:
            raise ValueError(f"PROGRESS.md: duplicate follow-up row {prompt_id}")
        if status not in STATUSES:
            raise ValueError(f"PROGRESS.md: follow-up {prompt_id} has invalid status {status!r}; "
                             f"use one of {', '.join(STATUSES)}")
        rows[prompt_id] = (output, status)
    return rows


def linked_targets(source, markdown):
    return {(source.parent / unquote(urlsplit(link).path)).resolve()
            for link in LINK.findall(markdown) if not urlsplit(link).scheme and urlsplit(link).path}


def check_followups(root=ROOT):
    """Check the structure of each active follow-up prompt and its row in PROGRESS.md."""
    prompts = prompts_dir(root).resolve()
    rows = followup_rows(root)
    paths = sorted((prompts / "followup").glob("*.md"))
    active = set()
    for path in paths:
        name = f"followup/{path.name}"
        match = FOLLOWUP_FILE.fullmatch(path.name)
        if not match:
            raise ValueError(f"{name}: expected a file name F<n>-<slug>.md")
        prompt_id = match[1]
        active.add(prompt_id)
        body = path.read_text(encoding="utf-8")
        if not re.fullmatch(rf"# {prompt_id} — \S.*", body.split("\n", 1)[0]):
            raise ValueError(f"{name}: first line must be '# {prompt_id} — <title>'")
        sections = re.split(r"^## (.+)$", body, flags=re.MULTILINE)
        if sections[1::2] != SECTIONS or not all(text.strip() for text in sections[2::2]):
            raise ValueError(f"{name}: missing, empty or out-of-order section; expected {', '.join(SECTIONS)}")
        content = dict(zip(sections[1::2], sections[2::2]))
        check_audit_instructions(name, body, prompt_id)
        for section, targets in (("Start", ("COMMON.md", "PROGRESS.md")),
                                 ("Delegation and self-audit", ("AUDIT.md",)),
                                 ("Handoff", ("PROGRESS.md",))):
            linked = linked_targets(path, content[section])
            if missing := [target for target in targets if prompts / target not in linked]:
                raise ValueError(f"{name}: {section} must link to {', '.join(missing)}")
        outputs = re.findall(r"\bProduce\s+`([a-z0-9-]+)`", content["Inputs"])
        if len(outputs) != 1:
            raise ValueError(f"{name}: Inputs must name exactly one output as Produce `<output>`")
        output = outputs[0]
        if f"`{output}`" not in content["Handoff"]:
            raise ValueError(f"{name}: Handoff must record `{output}`")
        if rows.get(prompt_id, (None,))[0] != output:
            raise ValueError(f"PROGRESS.md: follow-up table needs the row | {prompt_id} | `{output}` | <status> |")
    for prompt_id, (_, status) in rows.items():
        if prompt_id not in active and status != "Complete":
            raise ValueError(f"PROGRESS.md: follow-up {prompt_id} is {status} but has no prompt file")
    return len(paths)


def csv_rows(path):
    with path.open(encoding="utf-8", newline="") as source:
        return list(csv.DictReader(source))


def common_write_word(key, value):
    """Encode a standard-profile example valid on both SKUs (DFRobot table 2)."""
    if key == "uart-unit":
        if value not in ("mm", "us"):
            raise ValueError(f"{key}: unknown unit {value}")
        return int(value == "us")
    if not re.fullmatch(r"[0-9]+", value):
        raise ValueError(f"{key}: expected decimal CLI value")
    number = int(value)
    if key == "baud":
        rates = (4800, 9600, 14400, 19200, 38400, 57600, 76800, 115200)
        if number not in rates:
            raise ValueError(f"{key}: unsupported rate {number}")
        return 2 + rates.index(number)

    limits = {"address": (1, 247), "polarity": (0, 1), "threshold": (30, 3000),
              "angle": (1, 4), "noise": (1, 5), "range": (1, 4)}
    if key not in limits:
        raise ValueError(f"Unknown setting key {key}")
    minimum, maximum = limits[key]
    if not minimum <= number <= maximum:
        raise ValueError(f"{key}: {number} is outside the shared standard-profile range")
    return number


def check_operations(root=ROOT):
    """Cross-check the CLI contract tables, the operation cases and the protocol references."""
    protocol = root / "docs" / "reference" / "protocol"
    inventory = {row["address"]: row["access"] for row in csv_rows(protocol / "registers.csv")}
    vectors = {row["case"]: row for row in csv_rows(protocol / "modbus_vectors.csv")}
    cli = (root / "docs" / "cli-contract.md").read_text(encoding="utf-8")
    section = re.search(r"^## Register commands$(.*?)(?=^## |\Z)", cli, re.MULTILINE | re.DOTALL)
    if not section:
        raise ValueError("cli-contract.md needs a '## Register commands' section")
    rows = re.findall(r"^\| `(0x[0-9A-F]{4})` \| (R|RW) \| ([^|]+)\| `([^`]+)`", section[1], re.MULTILINE)
    if len(rows) != len(inventory) or {addr: access for addr, access, _, _ in rows} != inventory:
        raise ValueError("cli-contract.md register table must match every reference address and access mode")

    cli_rows = re.findall(r"^\| `(0x[0-9A-F]{4})` \| `([a-z-]+)` \|", cli, re.MULTILINE)
    cli_settings = dict(cli_rows)
    writable = {addr for addr, access in inventory.items() if access == "RW"}
    if set(cli_settings) != writable or len(cli_rows) != len(writable):
        raise ValueError("cli-contract.md must name exactly one setting key for each writable register")

    expected = {}
    for addr, access, command_cell, selector in rows:
        functions = ["FC03", "FC06"] if access == "RW" else ["FC03"]
        commands = re.findall(r"`([^`]+)`", command_cell)
        if len(commands) != len(functions):
            raise ValueError(f"{addr}: missing or extra command in the cli-contract.md register table")
        for function, command in zip(functions, commands):
            expected[addr, function] = (selector, command)

    cases = csv_rows(protocol / "operations.csv")
    seen_vectors = set()
    for row in cases:
        addr, function = row["register"], row["function"]
        key = (addr, function)
        if key not in expected:
            raise ValueError(f"{addr}/{function}: duplicate or undocumented operation")
        selector, command = expected.pop(key)
        if not re.fullmatch(r"0x[0-9A-F]{4}", row["word"]):
            raise ValueError(f"{addr}/{function}: expected a 16-bit test word")
        expected_word = int(row["word"], 16)
        tokens = row["human_command"].split()
        if function == "FC06":
            if len(tokens) != 5 or tokens[:2] != ["config", "set"] or tokens[-1] != "confirm":
                raise ValueError(f"{addr}: expected a confirmed named setting and value")
            if tokens[2] != cli_settings[addr]:
                raise ValueError(f"{addr}: operation uses a different setting key from the CLI contract")
            if common_write_word(tokens[2], tokens[3]) != expected_word:
                raise ValueError(f"{addr}: CLI setting value disagrees with the expected wire word")
            tokens = tokens[:3]
        if row["selector"] != selector or " ".join(tokens) != command:
            raise ValueError(f"{addr}/{function}: mismatch with public selector or CLI command")
        case = row["manufacturer_case"]
        if case:
            if case not in vectors or case in seen_vectors:
                raise ValueError(f"{addr}/{function}: duplicate or unknown manufacturer case {case}")
            seen_vectors.add(case)
            request = bytes.fromhex(vectors[case]["request_hex"])
            response = bytes.fromhex(vectors[case]["response_hex"])
            word = request[4:6] if function == "FC06" else response[3:5]
            published = (request[1], int.from_bytes(request[2:4], "big"), int.from_bytes(word, "big"))
            if published != (int(function[2:], 16), int(addr, 16), expected_word):
                raise ValueError(f"{addr}/{function}: word or request differs from manufacturer case {case}")

    if expected:
        raise ValueError(f"Missing operations {sorted(expected)}")
    if seen_vectors != set(vectors):
        raise ValueError(f"Missing manufacturer cases {sorted(set(vectors) - seen_vectors)}")
    return len(inventory), len(cases)


def main():
    results, errors = {}, []
    for name, check in (("followups", check_followups), ("operations", check_operations),
                        ("links", check_links)):
        try:
            results[name] = check()
        except (KeyError, OSError, ValueError) as error:
            errors.append(f"{error.__class__.__name__}: {error}" if isinstance(error, KeyError) else str(error))
    if errors:
        raise SystemExit("\n".join(errors))
    registers, operations = results["operations"]
    print(f"Verified {results['followups']} follow-up prompts, {registers} registers, "
          f"{operations} operations and local links.")


if __name__ == "__main__":
    main()
