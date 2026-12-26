"""실습 도중 이해가 막힌 참가자의 대기, 재설명 및 복귀."""
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest

from practice_fixture import confirm_design
from skills.loopforme.design import design
from skills.loopforme.edit import edit
from skills.loopforme.handoff import handoff
from skills.loopforme.intake import intake
from skills.loopforme.lesson import INTRO, lesson, pending
from skills.loopforme.loop import loop
from skills.loopforme.progress import progress
from skills.loopforme.record import save


class LessonTest(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.folder = Path(temp.name) / "실습"
        self.path = self.folder / "loop4me-private" / "lesson.json"

    def test_theory_covers_each_area_with_its_technical_distinctions(self):
        sections = dict(part.split("\n", 1) for part in INTRO.split("### ")[1:])
        self.assertEqual(list(sections), ["실행(Run)", "실행 기록(Trace)", "판단(Judge)",
                                          "수정(Edit)", "채택 결정(Gate)"])
        for heading, terms in (
            ("실행(Run)", ("입력", "기준선")),
            ("실행 기록(Trace)", ("Tool Call", "Tool Result", "미확인")),
            ("판단(Judge)", ("Observation", "Hypothesis", "결정론적 검사", "LLM-as-a-Judge")),
            ("수정(Edit)", ("Tool Description", "한 가지", "기존 절차")),
            ("채택 결정(Gate)", ("채점", "보류", "held-out data", "Stopping Criteria")),
        ):
            for term in terms:
                with self.subTest(heading=heading, term=term):
                    self.assertIn(term, sections[heading])
        self.assertNotIn("지원 사업 공고", INTRO)
        from skills.loopforme.loop import QUESTIONS
        self.assertEqual(QUESTIONS["stop"][0], "실험 종료 조건")
        self.assertNotIn("Gate", QUESTIONS["stop"][0])

    def test_harvest_does_not_repeat_lesson_after_test(self):
        data = dict(lesson="learn", passed=True, history="yes",
                    excerpt="날짜가 틀렸어요", edit="날짜가 틀렸어요", task="메일")
        self.assertEqual(intake(**data)["step"], "confirm")
        review = intake(**data, confirmed=True)
        self.assertEqual(review["step"], "prepare")
        self.assertNotIn(INTRO, review["message"])
        self.assertIn("지난번 작업의 흔적", review["message"])

    def test_five_quizzes_explain_only_when_requested(self):
        for node, correct in zip(("Run", "Trace", "Judge", "Edit", "Gate"), "21211"):
            with self.subTest(node=node):
                card = lesson(self.folder, pause=node)
                self.assertEqual(card["quiz"].count("?"), 1)
                self.assertEqual(card, lesson(self.folder))
                self.assertNotIn("message", card)
                supplement = lesson(self.folder, explain=True)
                self.assertEqual(supplement["quiz"], card["quiz"])
                self.assertIn("message", supplement)
                wrong = lesson(self.folder, answer="1" if correct == "2" else "2")
                self.assertEqual(wrong["waiting"], node)
                self.assertEqual(wrong["message"], "선택한 답은 문제의 조건과 맞지 않아요.")
                self.assertEqual(lesson(self.folder, explain=True), supplement)
                self.assertEqual(json.loads(self.path.read_text()), node)
                self.assertEqual(progress(self.folder)["waiting"], node)
                with self.assertRaises(ValueError):
                    progress(self.folder, 1)
                self.assertIsNone(lesson(self.folder, answer=correct)["waiting"])
                self.assertFalse(self.path.exists())
                self.assertEqual(progress(self.folder)["completed"], 0)

    def test_explanation_unblocks_without_changing_design(self):
        progress(self.folder, 1)
        confirm_design(self.folder)
        before = loop(self.folder, {})
        lesson(self.folder, pause="Trace")
        self.assertFalse(design(self.folder, {})["can_execute"])
        self.assertFalse(loop(self.folder, {})["can_execute"])
        with self.assertRaises(ValueError):
            save(self.folder, dict(executed=True, result="견적"))
        for bad in [dict(pause="Edit"), dict(explained="Judge")]:
            with self.assertRaises(ValueError):
                lesson(self.folder, **bad)
        self.assertEqual(pending(self.folder), "Trace")
        lesson(self.folder, explained="Trace")
        self.assertEqual(loop(self.folder, {}), before)
        self.assertEqual(progress(self.folder, 2)["completed"], 2)

    def test_unchanged_decision_cannot_hide_pending_question(self):
        progress(self.folder, 1)
        confirm_design(self.folder)
        record = save(self.folder, dict(executed=True, result="검토 기한 표시"))
        progress(self.folder, 2)
        data = dict(record=record.name, quote="기한 표시", confirmed=True,
                    mode="기존 유지", original={"양식": ["제목"]})
        lesson(self.folder, pause="Trace")
        with self.assertRaises(ValueError):
            edit(self.folder, data)
        lesson(self.folder, explained="Trace")
        edit(self.folder, data)
        lesson(self.folder, pause="Gate")
        self.assertEqual(progress(self.folder)["waiting"], "Gate")
        with self.assertRaisesRegex(ValueError, "이해 확인"):
            handoff(self.folder, {})
        lesson(self.folder, explained="Gate")
        self.assertEqual(progress(self.folder)["stage"], "실습 종료")

    def test_resume_cli_across_processes(self):
        def cli(script, *args):
            path = Path(__file__).parent / "skills/loopforme" / script
            return json.loads(subprocess.check_output([sys.executable, "-B", path, self.folder, *args]))
        self.assertIsNone(cli("lesson.py")["waiting"])
        self.assertFalse(self.folder.exists())
        self.assertNotIn("message", cli("lesson.py", "--pause", "Judge"))
        self.assertIn("정확성", cli("lesson.py", "--explain")["message"])
        cli("lesson.py", "--answer", "1")
        self.assertEqual(cli("progress.py")["waiting"], "Judge")
        self.assertIsNone(cli("lesson.py", "--answer", "2")["waiting"])
        self.assertNotIn("waiting", cli("progress.py"))

    def test_invalid_marker_cannot_be_overwritten(self):
        self.path.parent.mkdir(mode=0o700, parents=True)
        self.path.write_text("{}")
        with self.assertRaises(ValueError):
            lesson(self.folder, pause="Gate")
        self.assertEqual(self.path.read_text(), "{}")
        self.path.unlink()
        self.path.symlink_to(self.folder / "other")
        with self.assertRaises(ValueError):
            lesson(self.folder, pause="Gate")
