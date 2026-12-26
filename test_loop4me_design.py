import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest

from skills.loopforme import design


class DesignTest(unittest.TestCase):
    def setUp(self):
        directory = TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.folder = Path(directory.name)
        doc = Path(design.__file__).with_name("PROTOCOL.md").read_text(encoding="utf-8")
        self.draft = json.loads(doc.split("## 2단계 실행 전 설계 대화")[1]
                                .split("```json")[1].split("```")[0])

    def send(self, **data):
        return design.design(self.folder, data)

    def test_questions_skip_answers_and_require_both(self):
        for answers, key in [({}, "problem"), ({"ideal": "간단히"}, "problem"),
                             ({"problem": "복잡해요"}, "ideal")]:
            response = self.send(**answers)
            self.assertEqual(response["step"], key)
            self.assertEqual(response["message"].count("?"), 1)
            self.assertFalse(response["can_execute"])
        self.assertFalse(list(self.folder.iterdir()))
        with self.assertRaises(ValueError):
            self.send(**self.draft, confirm=True)

    def test_cli_review_edit_delete_confirm_resume(self):
        def cli(data):
            run = subprocess.run([sys.executable, "-B", design.__file__, str(self.folder)],
                                 input=json.dumps(data), text=True, capture_output=True, check=True)
            return json.loads(run.stdout)

        draft = cli(self.draft)
        self.assertFalse(draft["can_execute"])
        for key in ("problem", "ideal", "rules"):
            self.assertEqual(draft[key], self.draft[key])
        feedback, ai = draft["message"].split("[AI 추가 제안]")
        self.assertIn("[기존 피드백]", feedback)
        self.assertIn("맨 앞으로 옮겼어요", feedback)
        self.assertNotIn("기한", feedback)
        self.assertIn("기한", ai)
        edited = cli(dict(version=1, field={"rule": "요청"}, value="첫 줄에 동사가 있는가?"))
        self.assertTrue(edited["rules"]["요청"]["edited"])
        current = cli(dict(version=2, field={"rule": "기한"}, value=None))
        self.assertFalse(current["can_execute"])
        self.assertNotIn("기한", current["rules"])
        self.assertEqual(current["rules"]["요청"]["quote"], "맨 앞으로 옮겼어요")
        for data in [dict(version=2, confirm=True), dict(version=3, confirm=1),
                     dict(version=3, confirm=True, rules={})]:
            with self.assertRaises(ValueError):
                self.send(**data)
        approved = cli(dict(version=3, confirm=True))
        self.assertTrue(approved["can_execute"])
        self.assertEqual(cli({}), approved)
        private = self.folder / "loop4me-private"
        self.assertEqual(json.loads((private / "design-v1.json").read_text())["rules"],
                         self.draft["rules"])
        saved = json.loads((private / "confirmed-v3.json").read_text())
        self.assertTrue(saved["confirmed"])
        self.assertEqual(saved["rules"], current["rules"])
        self.assertFalse(cli(dict(version=3, field="ideal", value="한 줄이면 돼요"))["can_execute"])
        self.assertFalse(cli({})["can_execute"])

    def test_no_feedback_and_empty_review(self):
        self.send(problem="지금도 좋아요", ideal="표현을 유지해요")
        with self.assertRaises(ValueError):
            self.send(version=1, confirm=True)
        added = self.send(version=1, field={"rule": "문체"}, value="존댓말인가?")
        self.assertEqual(added["rules"]["문체"]["origin"], "참가자")
        self.assertTrue(self.send(version=2, confirm=True)["can_execute"])
        self.assertFalse(self.send(version=2, field={"rule": "문체"}, value=None)["can_execute"])
        with self.assertRaises(ValueError):
            self.send(version=3, confirm=True)

    def test_reject_untraceable_rules(self):
        for rules in [{}, {"가": dict(check="명확한가?")},
                      {"가": dict(origin="기존 피드백", quote="다른 문장", check="명확한가?")},
                      {"가": dict(origin="AI 추가 제안", check="명확한가?")}]:
            with self.assertRaises(ValueError):
                self.send(**dict(self.draft, rules=rules))
        self.assertFalse(self.send()["can_execute"])
