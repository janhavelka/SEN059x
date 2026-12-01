"""Verify attribution in the post-upload reader with unchanged campaign totals."""

import json
from pathlib import Path
import tempfile
import unittest

from scripts.check_ci_artifacts import check_campaign


PROFILES = ("sen059x-cli-esp32s3", "sen059x-cli-fieldcore-esp32s3", "espidf_basic")
REVISION = "ab" * 20


class CampaignArtifactTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.path = Path(temporary.name) / "campaign.jsonl"
        self.rows = []
        number = 0
        for profile in PROFILES:
            origin = dict(profile=profile, backend=[profile], commit=REVISION, boardExecution=False)
            self.rows.append(dict(type="profile", **origin))
            for sku in ("SEN0591", "SEN0592"):
                number += 1
                reply = dict(req=2, cmd="model", phase="done", code="OK", data=dict(model=sku))
                step = dict(input=f">@2 model {sku}", output="SEN059X " + json.dumps(reply) + "\n")
                self.rows.append(dict(type="transcript", sku=sku, id=number, steps=[step], **origin))
                self.rows.append(dict(type="case", case="read", profile=profile, sku=sku,
                                      transcript=number, passed=True))
        self.rows.append(dict(type="summary", passed=number, transcripts=number))

    def check(self):
        self.path.write_text("".join(json.dumps(row) + "\n" for row in self.rows), encoding="utf-8")
        return check_campaign(self.path, REVISION)

    def test_complete_campaign(self):
        self.assertEqual(set(self.check()), set(PROFILES))

    def test_relabelled_idf_evidence(self):
        for row in self.rows:
            if row["type"] in ("case", "transcript") and row["profile"] == "espidf_basic":
                row["profile"] = "sen059x-cli-esp32s3"
        with self.assertRaisesRegex(ValueError, "transcript origin"):
            self.check()

    def test_sku_missing_despite_matching_case_and_transcript(self):
        for row in self.rows:
            if row.get("profile") == "espidf_basic" and row.get("sku") == "SEN0591":
                row["sku"] = "SEN0592"
                if row["type"] == "transcript":
                    step = row["steps"][0]
                    step["input"] = step["input"].replace("SEN0591", "SEN0592")
                    step["output"] = step["output"].replace("SEN0591", "SEN0592")
        with self.assertRaisesRegex(ValueError, "Missing campaign coverage.*espidf_basic.*SEN0591"):
            self.check()

    def test_case_refers_to_another_transcript(self):
        self.rows[-2]["transcript"] -= 1
        with self.assertRaisesRegex(ValueError, "does not match its transcript"):
            self.check()

    def test_sku_disagrees_with_model_command(self):
        self.rows[-3]["steps"][0]["input"] = ">@2 model SEN0591"
        with self.assertRaisesRegex(ValueError, "selects SEN0591, expected SEN0592"):
            self.check()

    def test_model_reply_belongs_to_another_request(self):
        self.rows[-3]["steps"][0]["input"] = ">@3 model SEN0592"
        with self.assertRaisesRegex(ValueError, "no matching model reply"):
            self.check()
