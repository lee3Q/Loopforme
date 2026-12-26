from practice_fixture import agreement, confirm_design
import json
import subprocess
import sys
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from skills.loopforme.progress import progress

SKILL = Path(__file__).parent / "skills/loopforme"


class ProgressTest(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.folder = Path(temp.name) / "실습 하나"

    def cli(self, *args):
        return json.loads(subprocess.check_output(
            [sys.executable, SKILL / "progress.py", self.folder, *args]
        ))

    def test_preserve_unfinished_approved_stage(self):
        with TemporaryDirectory() as temp:
            folder = Path(temp)
            stage = folder / ".loop4me-step-1.json.tmp"
            stage.write_text("다른 실습의 초안")
            with self.assertRaises(FileExistsError):
                progress(folder, 1)
            self.assertEqual(list(folder.iterdir()), [stage])
            self.assertEqual(stage.read_text(), "다른 실습의 초안")

    def test_schedule_and_resume_after_every_stage(self):
        guide = (SKILL / "PROTOCOL.md").read_text(encoding="utf-8")
        state = self.cli()
        self.assertFalse(self.folder.exists())
        elapsed = 0
        for n, (name, minutes, action) in enumerate([
            ("업무 선택", 10, "고르"),
            ("기존 실행과 기록", 15, "기록"),
            ("원인과 게이트 합의", 15, "채택할 조건"),
            ("단일 수정", 15, "한 가지만"),
            ("비교", 20, "같은 입력"),
            ("새 사례 시험", 10, "새 사례"),
            ("정리", 5, "결정 근거"),
        ], 1):
            self.assertIn(f"| {n} | {elapsed}~{elapsed + minutes}분 | {minutes}분 | {name}", guide)
            elapsed += minutes
            self.assertEqual((state["stage"], state["minutes"]), (name, minutes))
            self.assertIn(action, state["next_action"])
            if n == 2:
                plan = confirm_design(self.folder)
            if n == 3:
                agreement(self.folder, plan)
            state = self.cli("--finish", str(n))
            self.assertEqual((state["completed"], state["last_stage"]), (n, name))
            path = self.folder / f"loop4me-step-{n}.json"
            self.assertEqual(json.loads(path.read_text(encoding="utf-8")), state)
            self.assertEqual(self.cli(), state)
        self.assertEqual(elapsed, 90)
        self.assertEqual(state["stage"], "실습 종료")
        self.assertIn("다음 업무", state["next_action"])

    def test_preserve_records_on_invalid_transition_or_damage(self):
        first = progress(self.folder, 1)
        for number in (1, 3):
            with self.assertRaises(ValueError):
                progress(self.folder, number)
            self.assertEqual(progress(self.folder), first)
        with self.assertRaises(ValueError):
            progress(self.folder, 2)
        self.assertEqual(progress(self.folder), first)
        confirm_design(self.folder)
        progress(self.folder, 2)
        path = self.folder / "loop4me-step-1.json"
        path.unlink()
        with self.assertRaises(ValueError):
            progress(self.folder, 1)
        path.write_text("{}", encoding="utf-8")
        with self.assertRaises(ValueError):
            progress(self.folder, 3)
        self.assertEqual(path.read_text(encoding="utf-8"), "{}")
