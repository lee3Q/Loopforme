import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest

from skills.loopforme import design, loop


class LoopTest(unittest.TestCase):
    def setUp(self):
        directory = TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.folder = Path(directory.name)
        doc = Path(loop.__file__).with_name("PROTOCOL.md").read_text(encoding="utf-8")
        self.example = json.loads(doc.split("### 실행 구조 합의와 출력")[1]
                                  .split("```json")[1].split("```")[0])
        design.design(self.folder, dict(problem="요청 누락", ideal="즉시 파악", rules={
            "행동": {"origin": "참가자", "check": "첫 줄에 요청 표시"}
        }))
        self.assertFalse(loop.loop(self.folder, {})["can_execute"])
        design.design(self.folder, dict(version=1, confirm=True))

    def test_every_field_required_resume_and_skip(self):
        answers = self.example["answers"]
        self.assertEqual(len(answers), 12)
        for key in answers:
            with self.subTest(key=key):
                folder = self.folder / key
                design.design(folder, dict(problem="긴 리뷰", ideal="요약", rules={
                    "길이": {"origin": "참가자", "check": "한 줄"}
                }))
                design.design(folder, dict(version=1, confirm=True))
                partial = answers.copy()
                value = partial.pop(key)
                state = loop.loop(folder, dict(revision="v1-0", answers=partial,
                                              decisions=self.example["decisions"]))
                self.assertEqual(state, loop.loop(folder, {}))
                self.assertEqual(state["step"], key)
                self.assertEqual(state["message"].count("?"), 1)
                self.assertFalse(state["can_execute"])
                with self.assertRaises(ValueError):
                    loop.loop(folder, dict(revision="v1-1", confirm=True))
                with self.assertRaises(ValueError):
                    loop.loop(folder, dict(revision="v1-1", answers={key: "미확인"}))
                review = loop.loop(folder, dict(revision="v1-1", answers={key: value}))
                self.assertEqual(review["answers"], answers)
                self.assertFalse(review["can_execute"])
                self.assertNotIn("prompt", review)

    def test_cli_review_confirm_outputs_and_invalidation(self):
        def cli(data):
            result = subprocess.run([sys.executable, "-B", loop.__file__, str(self.folder)],
                                    input=json.dumps(data), capture_output=True, text=True, check=True)
            return json.loads(result.stdout)

        self.assertEqual(cli({})["step"], "target")
        review = cli(self.example)
        self.assertEqual(review["step"], "review")
        for data in [dict(revision="v1-1", confirm=1), dict(revision="v1-0", confirm=True),
                     dict(self.example, revision="v1-1", confirm=True)]:
            with self.assertRaises(ValueError):
                loop.loop(self.folder, data)
        ready = cli(dict(revision=review["revision"], confirm=True))
        self.assertTrue(ready["can_execute"])
        self.assertEqual(ready, cli({}))
        saved = self.folder / "loop4me-private" / "loop-v1-2.json"
        self.assertEqual(json.loads(saved.read_text(encoding="utf-8")), ready)
        for item in [*self.example["answers"].values(), "요청 누락", "즉시 파악",
                     "첫 줄에 요청 표시", "Run", "Trace", "Judge", "Edit", "Gate"]:
            for output in [review["message"], ready["sheet"], ready["prompt"]]:
                self.assertIn(item, output)
        changed = cli(dict(revision=ready["revision"], answers={"budget": "3분 이내"},
                           decisions={"Edit": "문장 순서만 3분 이내에 고친다"}))
        self.assertFalse(changed["can_execute"])
        revised = cli(dict(revision=changed["revision"], confirm=True))
        self.assertIn("3분 이내", revised["prompt"])
        self.assertNotIn(self.example["answers"]["budget"], revised["prompt"])
        design.design(self.folder, dict(version=1, field="ideal", value="정확한 날짜"))
        self.assertFalse(cli({})["can_execute"])
        design.design(self.folder, dict(version=2, confirm=True))
        self.assertEqual(cli({})["revision"], "v2-0")
        self.assertFalse(cli({})["can_execute"])

    def test_completed_sheet_and_global_yes_do_not_replace_personal_choices(self):
        state = loop.loop(self.folder, dict(revision="v1-0", answers=self.example["answers"]))
        for node in ("Judge", "Edit", "Gate"):
            self.assertEqual(state["step"], node)
            self.assertEqual(state["message"].count("?"), 1)
            self.assertFalse(state["can_execute"])
            self.assertEqual(state, loop.loop(self.folder, {}))
            with self.assertRaises(ValueError):
                loop.loop(self.folder, dict(revision=state["revision"], confirm=True))
            for text in ("다 좋아요", "AI가 알아서 해 줘", "네가 다 정해줘", "네", "②",
                         "코치한테 맡길게요", "알아서 하세요", "모르겠어요", "미정", ""):
                with self.subTest(node=node, text=text), self.assertRaises(ValueError):
                    loop.loop(self.folder, dict(revision=state["revision"], decisions={node: text}))
            choice = self.example["decisions"][node]
            state = loop.loop(self.folder, dict(revision=state["revision"], decisions={node: choice}))
        self.assertEqual(state["step"], "review")
        result = loop.loop(self.folder, dict(revision=state["revision"], confirm=True))
        self.assertTrue(result["can_execute"])
        for choice in self.example["decisions"].values():
            self.assertIn(choice, result["sheet"])
            self.assertIn(choice, result["prompt"])

    def test_revisit_changed_decision_before_confirming_again(self):
        state = loop.loop(self.folder, self.example)
        state = loop.loop(self.folder, dict(revision=state["revision"], confirm=True))
        changed = loop.loop(self.folder, dict(revision=state["revision"], answers={"reject": "기한 변경"}))
        self.assertEqual(changed["step"], "Gate")
        self.assertEqual(set(changed["decisions"]), {"Judge", "Edit"})
        with self.assertRaises(ValueError):
            loop.loop(self.folder, dict(revision=changed["revision"], confirm=True))
        with self.assertRaises(ValueError):
            loop.loop(self.folder, dict(revision=changed["revision"], answers={"adopt": "AI가 알아서 해 줘"}))

    def test_read_existing_confirmed_sheet_but_require_choices_for_new_version(self):
        state = loop.loop(self.folder, self.example)
        state = loop.loop(self.folder, dict(revision=state["revision"], confirm=True))
        old = self.folder / "loop4me-private" / "loop-v1-2.json"
        del state["decisions"]
        old.write_text(json.dumps(state))
        self.assertTrue(loop.loop(self.folder, {})["can_execute"])
        revised = loop.loop(self.folder, dict(revision=state["revision"], answers={"budget": "한 줄"}))
        self.assertEqual(revised["step"], "Judge")
        self.assertFalse(revised["can_execute"])
