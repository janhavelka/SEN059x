"""Verify attribution in the post-upload reader with unchanged campaign totals."""

import json
from pathlib import Path
import tempfile
import unittest

from scripts.check_ci_artifacts import check_campaign


PROFILES = ("sen059x-cli-esp32s3", "sen059x-cli-fieldcore-esp32s3", "espidf_basic")
REVISION = "ab" * 20


def step(request, name, argument, session, data, boot="1234567890abcdef"):
    reply = dict(req=request, cmd=name, phase="done", code="OK", session=session, boot=boot, data=data)
    return dict(input=f">@{request} {name} {argument}", output="SEN059X " + json.dumps(reply) + "\n")


class CampaignArtifactTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.path = Path(temporary.name) / "campaign.jsonl"
        self.rows = []
        number = 0
        for profile in PROFILES:
            origin = dict(profile=profile, backend=[profile], commit=REVISION, boardExecution=False)
            identity = dict(libraryVersion="0.0.0-dev.0", libraryRevision="unknown", libraryDirty=None,
                            firmwareRevision="abc123", dirty=False, framework=profile,
                            frameworkVersion="1", target="esp32s3", board="test")
            self.rows.append(dict(type="profile", hostIdentity=identity, **origin))
            for sku in ("SEN0591", "SEN0592"):
                number += 1
                steps = [step(1, "session", "bench", "bench", identity),
                         step(2, "model", sku, "bench", dict(model=sku))]
                self.rows.append(dict(type="transcript", sku=sku, id=number, steps=steps, **origin))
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
                    model = row["steps"][1]
                    model["input"] = model["input"].replace("SEN0591", "SEN0592")
                    model["output"] = model["output"].replace("SEN0591", "SEN0592")
        with self.assertRaisesRegex(ValueError, "Missing campaign coverage.*espidf_basic.*SEN0591"):
            self.check()

    def test_case_refers_to_another_transcript(self):
        self.rows[-2]["transcript"] -= 1
        with self.assertRaisesRegex(ValueError, "does not match its transcript"):
            self.check()

    def test_sku_disagrees_with_model_command(self):
        self.rows[-3]["steps"][1]["input"] = ">@2 model SEN0591"
        with self.assertRaisesRegex(ValueError, "selects SEN0591, expected SEN0592"):
            self.check()

    def test_model_reply_belongs_to_another_request(self):
        self.rows[-3]["steps"][1]["input"] = ">@3 model SEN0592"
        with self.assertRaisesRegex(ValueError, "no matching model reply"):
            self.check()

    def test_steps_from_another_profile_with_same_sku(self):
        transcripts = {r["profile"]: r for r in self.rows if r["type"] == "transcript" and r["sku"] == "SEN0591"}
        transcripts["sen059x-cli-esp32s3"]["steps"] = transcripts["espidf_basic"]["steps"]
        with self.assertRaisesRegex(ValueError, "handshake differs from profile"):
            self.check()

    def test_restarted_session(self):
        profile = self.rows[0]
        steps = self.rows[1]["steps"]
        new_boot = "0000000000000002"
        steps.append(step(1, "session", "recovered", "recovered", profile["hostIdentity"], new_boot))
        steps.append(step(2, "model", "SEN0591", "recovered", dict(model="SEN0591"), new_boot))
        self.check()
        steps[-1] = steps[1]  # Stale reply to the same request ID on the original boot.
        with self.assertRaisesRegex(ValueError, "no matching model reply"):
            self.check()
