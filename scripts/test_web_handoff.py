"""Only explicitly selected timing measurements may leave the local handoff."""

import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from project_link import exchange
from web_handoff import handoff


class WebTests(unittest.TestCase):
    def setUp(self):
        self.home = Path(self.enterContext(tempfile.TemporaryDirectory())).resolve()
        (self.home / "folder.txt").write_text(str(self.home / "private recordings"))
        self.data: dict = {
            "token": "private-token",
            "name": "private song",
            "id": "private id",
            "locale": "ko",
            "language": "ja-JP",
            "choices": [{"selected": "private choice"}],
            "reference": "private.wav",
            "tracks": [{"name": "private.wav", "role": "private role"}],
            "bpm": 120,
            "rate": 48000,
            "frames": 960000,
            "analysis": [
                {
                    "bar": 2,
                    "beat": 2,
                    "sub": "&",
                    "ms": 12.5,
                    "source": "snare1",
                    "bass": "4.5",
                    "lead": "",
                    "flags": "listen,private comment",
                    "path": "/private/file.wav",
                },
                {
                    "bar": 4,
                    "beat": 3,
                    "sub": "1",
                    "ms": -8,
                    "source": "private name.wav",
                    "extra": "private field",
                },
            ],
        }
        self.share()
        self.row = {"first": 2, "last": 2, "bar": 2, "beat": 2.5, "ms": -12}
        self.payload = {"token": self.prompt()["token"], "sections": [self.row]}

    def share(self):
        exchange({"action": "share", "summary": self.data}, self.home)

    def call(self, action, **kwargs):
        return handoff(
            {"action": action, "token": self.data["token"], **kwargs}, self.home
        )

    def prompt(self):
        prompt = self.call("web_prompt")["prompt"]
        self.assertNotIn("private", prompt)
        self.assertNotIn("choices", prompt)
        return json.loads(prompt.splitlines()[-1])

    def test_minimal_prompt_and_numeric_inbox(self):
        payload = self.prompt()
        self.assertEqual(set(payload), {"token", "bpm", "hits"})
        self.assertEqual(
            payload["hits"][0],
            {
                "bar": 2,
                "beat": 2.5,
                "drum": "snare",
                "gridMs": 12.5,
                "bassMs": 4.5,
                "flags": ["listen"],
            },
        )
        self.assertEqual(payload["hits"][1]["drum"], "drum")
        self.assertIn("드럼", self.call("web_prompt")["prompt"])
        result = self.call("web_propose", text=json.dumps(self.payload))
        self.assertEqual(result, {"pending_user_review": True, "count": 1})
        reply = exchange({"action": "inbox"}, self.home)["reply"]
        self.assertEqual(reply["source"], "web")
        self.assertEqual(reply["sections"], [self.row])
        self.assertEqual(reply["view"], "")
        self.assertFalse((self.home / "decisions").exists())

    def test_prompts_are_localized_and_omit_private_model_and_plan_details(self):
        before = self.prompt()
        self.data["analysis"][0].update(
            suggested_samples=124,
            confidence=0.84,
            evidence="private instructions",
            matched_sample=7788,
            model_supported=True,
            editable=1,
        )
        self.data["model_evidence"] = {
            "beats": {"pack": "small", "status": "half_double"}
        }
        for locale, cue, owner in (
            ("ko", "편집 가능 여부", "연주자만"),
            ("en", "edit eligibility", "Only the musician"),
        ):
            self.data.update(locale=locale, language=locale)
            self.share()
            for action in ("web_prompt", "web_local_prompt"):
                message = self.call(action, summary=self.data)["prompt"]
                self.assertIn(cue, message)
                self.assertIn(owner, message)
                for field in (
                    "private",
                    "suggested_samples",
                    "model_supported",
                    "half_double",
                ):
                    self.assertNotIn(field, message)
                payload = json.loads(message.splitlines()[-1])
                self.assertEqual(set(payload), {"token", "bpm", "hits"})
                self.assertEqual(payload["hits"], before["hits"])

    def test_fail_closed(self):
        valid = json.dumps(self.payload)
        self.call("web_propose", text=valid)
        reply = self.home / "DesktopLink/reply.json"
        original = reply.read_bytes()
        for text in [
            valid.replace('"sections"', '"token":"duplicate","sections"'),
            valid.replace("-12", "NaN"),
            valid.replace("-12", "Infinity"),
            valid.replace("-12", "1e999"),
            " " * 33000 + valid,
            "[]",
            "note " + valid,
            json.dumps(self.payload | {"token": "private-token"}),
            json.dumps(self.payload | {"layout": "<p>unexpected</p>"}),
            json.dumps(self.payload | {"approved": "B"}),
            json.dumps(self.payload | {"sections": [self.row, self.row]}),
            *(
                json.dumps(self.payload | {"sections": [self.row | change]})
                for change in [
                    {"ms": 0},
                    {"ms": True},
                    {"ms": 1e100},
                    {"bar": 3},
                    {"beat": 1},
                    {"last": 80},
                    {"file": "a.wav"},
                    {"approved": True},
                ]
            ),
        ]:
            with self.assertRaises(ValueError):
                self.call("web_propose", text=text)
        self.assertFalse(
            self.call("web_propose", text=json.dumps(self.payload | {"sections": []}))[
                "pending_user_review"
            ]
        )
        self.assertEqual(reply.read_bytes(), original)

    def test_current_share_only(self):
        self.data.update(token="private-new", locale="en", language="en")
        self.share()
        self.assertIn("Suggest drum", self.call("web_prompt")["prompt"])
        with self.assertRaises(ValueError):
            self.call("web_propose", text=json.dumps(self.payload))
        with self.assertRaises(ValueError):
            self.call("web_prompt", token="private-token")
        (self.home / "folder.txt").write_text(str(self.home / "other"))
        with self.assertRaises(ValueError):
            self.call("web_prompt")
        exchange({"action": "unshare"}, self.home)
        with self.assertRaises(ValueError):
            self.call("web_prompt")

    def test_meter_and_missing_analysis(self):
        self.data["tempoChanges"] = ["1:120:4/4", "3:90:7/8"]
        self.share()
        self.assertEqual(self.prompt()["tempoChanges"], self.data["tempoChanges"])
        with self.assertRaises(ValueError):
            self.call("web_propose", text=json.dumps(self.payload))
        self.data["analysis"] = []
        self.share()
        with self.assertRaises(ValueError):
            self.call("web_prompt")

    def test_desktop_flow_requires_no_disk_or_shared_folder(self):
        exchange({"action": "unshare"}, self.home)
        with (
            patch("web_handoff.read", side_effect=AssertionError),
            patch("web_handoff.current_share", side_effect=AssertionError),
            patch("web_handoff.atom", side_effect=AssertionError),
        ):
            prompt = handoff({"action": "web_local_prompt", "summary": self.data})[
                "prompt"
            ]
            self.assertNotIn("private", prompt)
            token = json.loads(prompt.splitlines()[-1])["token"]
            self.assertNotEqual(token, self.payload["token"])
            req = {
                "action": "web_local_propose",
                "summary": self.data,
                "text": json.dumps(self.payload | {"token": token}),
            }
            self.assertEqual(handoff(req), {"count": 1, "sections": [self.row]})
            self.data["frames"] -= 1
            with self.assertRaises(ValueError):
                handoff(req)
            with self.assertRaises(ValueError):
                handoff({"action": "web_local_prompt"})
