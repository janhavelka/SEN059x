"""Guard the documentation checker: links, register-command tables and follow-up prompts."""

from pathlib import Path
from shutil import copy2, copytree
from tempfile import TemporaryDirectory
import unittest

from scripts import check_docs as checker


COPIED = (
    "docs/cli-contract.md",
    "docs/reference/protocol/registers.csv",
    "docs/reference/protocol/modbus_vectors.csv",
    "docs/reference/protocol/operations.csv",
)


class DocsCheckTests(unittest.TestCase):
    def setUp(self):
        temporary = TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        for relative in COPIED:
            (self.root / relative).parent.mkdir(parents=True, exist_ok=True)
            copy2(checker.ROOT / relative, self.root / relative)
        copytree(checker.ROOT / "docs/prompts", self.root / "docs/prompts")
        self.prompts = self.root / "docs/prompts"
        self.followup = sorted((self.prompts / "followup").glob("F*.md"))[0]
        self.prompt_id = self.followup.name.split("-", 1)[0]

    def replace(self, path, before, after):
        original = path.read_text(encoding="utf-8")
        self.assertIn(before, original)
        path.write_text(original.replace(before, after), encoding="utf-8")
        return original

    def test_documented_operations_and_followups(self):
        self.assertEqual(checker.check_operations(self.root), (12, 20))
        count = len(list((self.prompts / "followup").glob("*.md")))
        self.assertGreater(count, 0)
        self.assertEqual(checker.check_followups(self.root), count)

    def test_missing_conditional_write_or_wrong_expected_value(self):
        operations = self.root / "docs/reference/protocol/operations.csv"
        original = operations.read_text(encoding="utf-8")
        line = next(row for row in original.splitlines(keepends=True) if row.startswith("0x0205,FC06,"))
        cases = [
            ("missing operation", ""),
            ("duplicate operation", line + line),
            ("invalid polarity", line.replace("polarity 0", "polarity 99").replace("0x0000", "0x00FF")),
            ("wrong wire value", line.replace("0x0000", "0x0001")),
        ]
        for name, replacement in cases:
            with self.subTest(name=name):
                operations.write_text(original.replace(line, replacement), encoding="utf-8")
                with self.assertRaises(ValueError):
                    checker.check_operations(self.root)

    def test_register_table_must_match_the_reference_inventory(self):
        contract = self.root / "docs/cli-contract.md"
        original = contract.read_text(encoding="utf-8")
        row = next(line for line in original.splitlines(keepends=True) if line.startswith("| `0x0209` | RW |"))
        for name, before, after, message in (
            ("missing row", row, "", "register table"),
            ("wrong access", row, row.replace("| RW |", "| R |", 1), "register table"),
            ("wrong selector", "`Setting::UartUnit`", "`Setting::Noise`", "selector"),
            ("missing section", "## Register commands", "## Registers", "Register commands"),
        ):
            with self.subTest(name=name):
                contract.write_text(original.replace(before, after, 1), encoding="utf-8")
                with self.assertRaisesRegex(ValueError, message):
                    checker.check_operations(self.root)

    def test_cli_setting_must_match_the_public_operation(self):
        self.replace(self.root / "docs/cli-contract.md", "| `0x0205` | `polarity` |", "| `0x0205` | `angle` |")
        with self.assertRaisesRegex(ValueError, "different setting key"):
            checker.check_operations(self.root)

    def test_semantic_units_and_common_sku_bounds(self):
        self.assertEqual(checker.common_write_word("baud", "14400"), 4)
        self.assertEqual(checker.common_write_word("uart-unit", "us"), 1)
        for key, value in (("uart-unit", "2"), ("baud", "4"), ("range", "5"), ("threshold", "5000")):
            with self.subTest(key=key, value=value), self.assertRaises(ValueError):
                checker.common_write_word(key, value)

    def test_followup_needs_heading_sections_and_links(self):
        prompt_id = self.prompt_id
        for before, after, message in (
            (f"# {prompt_id} — ", "# F99 — ", "first line"),
            ("## Delegation and self-audit", "## Notes", "section"),
            ("## Work\n", "## Acceptance\n", "section"),
            ("[COMMON](../COMMON.md)", "COMMON", "Start must link to COMMON.md"),
            ("[AUDIT](../AUDIT.md)", "AUDIT", "Delegation and self-audit must link to AUDIT.md"),
            ("Produce `", "Create `", "Produce"),
        ):
            with self.subTest(rule=before):
                original = self.replace(self.followup, before, after)
                with self.assertRaisesRegex(ValueError, message):
                    checker.check_followups(self.root)
                self.followup.write_text(original, encoding="utf-8")

    def test_review_cannot_drop_parallel_scope_or_actual_diff_verification(self):
        for before, after, error in (
            (f"original prompt {self.prompt_id} in full", "the prompt", "reread original prompt"),
            ("in parallel", "sequentially", "parallel subagents"),
            ("code simplicity", "naming", "six audit topics"),
            ("actual code and\ndiff", "previous summary", "inspect actual code and diff"),
            ("Fix every confirmed", "Defer every confirmed", "fix confirmed issues"),
            ("Repeat the required verification", "Record the earlier results", "verify until complete"),
            ("concise report", "status flag", "report findings"),
        ):
            with self.subTest(rule=before):
                original = self.followup.read_text(encoding="utf-8")
                if before not in original:
                    before = before.replace("\n", " ")
                original = self.replace(self.followup, before, after)
                with self.assertRaisesRegex(ValueError, error):
                    checker.check_followups(self.root)
                self.followup.write_text(original, encoding="utf-8")

    def test_followup_row_needs_matching_output_and_known_status(self):
        progress = self.prompts / "PROGRESS.md"
        row = next(line for line in progress.read_text(encoding="utf-8").splitlines()
                   if line.startswith(f"| {self.prompt_id} | `"))
        status = row.rsplit("|", 2)[1].strip()
        for after, message in (
            (row.replace(f" {status} |", " Done |"), "invalid status"),
            (row.replace(f" {status} |", " planned |"), "invalid status"),
            (row.replace("`bench-", "`old-"), "follow-up table needs the row"),
            ("", "follow-up table needs the row"),
            (row + "\n" + row, "duplicate follow-up row"),
        ):
            with self.subTest(row=after):
                original = self.replace(progress, row, after)
                with self.assertRaisesRegex(ValueError, message):
                    checker.check_followups(self.root)
                progress.write_text(original, encoding="utf-8")

    def test_archived_followup_row_must_be_complete(self):
        progress = self.prompts / "PROGRESS.md"
        text = progress.read_text(encoding="utf-8")
        progress.write_text(text.replace("| --- | --- | --- |\n| F",
                                         "| --- | --- | --- |\n| F1 | `bench-remediation` | Partial |\n| F", 1),
                            encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "F1 is Partial but has no prompt file"):
            checker.check_followups(self.root)
        progress.write_text(text.replace("| --- | --- | --- |\n| F",
                                         "| --- | --- | --- |\n| F1 | `bench-remediation` | Complete |\n| F", 1),
                            encoding="utf-8")
        checker.check_followups(self.root)

    def link_root(self):
        """Return an otherwise empty tree whose only links are the ones under test."""
        temporary = TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        root = Path(temporary.name)
        (root / "docs/prompts").mkdir(parents=True)
        (root / "docs/prompts/PROGRESS.md").write_text("# Ledger\n\n## Follow-ups\n", encoding="utf-8")
        (root / "docs/cli-contract.md").write_text("# Contract\n\n## Register commands\n", encoding="utf-8")
        return root

    def test_links_into_removed_or_moved_files_fail_with_a_hint(self):
        root = self.link_root()
        (root / "docs/ARCHITECTURE.md").write_text(
            "# Architecture\n\n[consumer](prompts/13-fieldcore-consumer.md)\n"
            "[contract](prompts/CLI_CONTRACT.md#machine-channel-for-the-host-runner)\n"
            "[ledger](prompts/PROGRESS.md#no-such-heading)\n"
            "[self](#architecture) [external](https://example.com/x.md)\n"
            "```text\n[ignored](missing-in-code-block.md)\n```\n"
            "[wrong case](CLI-contract.md)\n"
            "[closed](prompts/followup/F4-write-verification-and-vendor-settlement.md)\n",
            encoding="utf-8")
        with self.assertRaises(ValueError) as raised:
            checker.check_links(root)
        message = str(raised.exception)
        self.assertIn("5 broken local link(s)", message)
        self.assertIn("F4-write-verification-and-vendor-settlement.md "
                      "(see docs/prompts/README.md#history for archived follow-ups)", message)
        self.assertIn("docs/ARCHITECTURE.md:10: missing local link CLI-contract.md", message)
        self.assertIn("docs/ARCHITECTURE.md:3: missing local link prompts/13-fieldcore-consumer.md (archived at "
                      + checker.ARCHIVE, message)
        self.assertIn("docs/ARCHITECTURE.md:4: missing local link "
                      "prompts/CLI_CONTRACT.md#machine-channel-for-the-host-runner (moved to docs/cli-contract.md)",
                      message)
        self.assertIn("docs/ARCHITECTURE.md:5: missing heading prompts/PROGRESS.md#no-such-heading", message)
        self.assertNotIn("missing-in-code-block", message)

    def test_valid_links_and_repeated_heading_anchors_pass(self):
        root = self.link_root()
        (root / "README.md").write_text(
            "# Top\n\n## Notes\n\n## Notes\n\n[second](#notes-1) [ledger](docs/prompts/PROGRESS.md#follow-ups)\n"
            "[contract](docs/cli-contract.md#register-commands)\n", encoding="utf-8")
        cache = root / "examples/console/.pio/libdeps/peer"
        cache.mkdir(parents=True)
        (cache / "README.md").write_text("[outside the published tree](missing.md)\n", encoding="utf-8")
        self.assertEqual(checker.check_links(root), 3)


if __name__ == "__main__":
    unittest.main()
