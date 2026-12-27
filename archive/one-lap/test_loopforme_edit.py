from practice_fixture import agreement, confirm_design
import json
import subprocess
import sys
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from skills.loopforme.edit import apply_change, compare, edit
from skills.loopforme.progress import progress
from skills.loopforme.record import save


class EditTest(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.folder = Path(temp.name)
        progress(self.folder, 1)
        plan = confirm_design(self.folder)
        self.record = save(self.folder, {"executed": True, "result": "기한 표시",
                                         "user_edit": "제목 수정 3회"})
        progress(self.folder, 2)
        agreement(self.folder, plan)
        self.base = dict(record=self.record.name, quote="기한 표시", confirmed=True,
                         mode="기존 유지", original={"양식": ["제목"]})
        self.data = dict(self.base, mode="품질 개선", quote="제목 수정",
                         hypothesis="기한 칸 누락", original={"양식": ["제목"]},
                         change=dict(target="양식", action="추가", item="기한"))

    def test_each_target_and_action(self):
        for target in ("지시문", "양식", "자료 제공 방식", "도구", "스킬"):
            original = {target: ["본문 및 부록", "제목"]}
            for action, item, expected in [
                ("추가", "기한", ["본문 및 부록", "제목", "기한"]),
                ("축소", " 및 부록", ["본문", "제목"]),
                ("제거", "본문 및 부록", ["제목"]),
            ]:
                with self.subTest(target=target, action=action):
                    change = dict(target=target, action=action, item=item)
                    self.assertEqual(apply_change(original, change), {target: expected})
                    self.assertEqual(original[target], ["본문 및 부록", "제목"])

    def test_keep_cli_resume_without_fake_steps(self):
        script = Path(__file__).parent / "skills/loopforme/edit.py"
        output = subprocess.check_output([sys.executable, "-B", script, self.folder],
                                         input=json.dumps(self.base), text=True)
        self.assertEqual(json.loads(output)["adopted"], self.base["original"])
        state = progress(self.folder)
        self.assertEqual((state["completed"], state["stage"]), (2, "실습 종료"))
        with self.assertRaises(ValueError):
            progress(self.folder, 3)

    def check_mode(self, mode):
        progress(self.folder, 3)
        decision = edit(self.folder, dict(self.data, mode=mode))
        saved = json.loads((self.record.parent / "edit.json").read_text(encoding="utf-8"))
        self.assertEqual(saved, decision)
        self.assertEqual(saved["mode"], mode)
        self.assertEqual(saved["candidate"], {"양식": ["제목", "기한"]})
        with self.assertRaises(FileExistsError):
            edit(self.folder, self.data)
        self.assertEqual(progress(self.folder, 4)["stage"], "비교")

    def test_cost(self):
        self.check_mode("유지 비용")
        values = dict(before=2.5, after=3, unit="분")
        self.assertEqual(compare(self.folder, values)["delta"], 0.5)
        self.assertEqual(compare(self.folder, dict(values, after=None))["status"], "보류")

    def test_interventions(self):
        self.check_mode("개입 횟수")
        values = dict(before=3, after=0, unit="회")
        self.assertEqual(compare(self.folder, values)["delta"], -3)
        for invalid in (False, 1.5, -1):
            with self.assertRaises(ValueError):
                compare(self.folder, dict(values, before=invalid))

    def test_quality(self):
        self.check_mode("품질 개선")

    def test_reject_unsupported_or_multiple_edits(self):
        with self.assertRaises(ValueError):
            edit(self.folder, self.data)
        progress(self.folder, 3)
        change = self.data["change"]
        for patch in [dict(confirmed=False), dict(quote="추측"), dict(hypothesis=""),
                      dict(change=[change, change]), dict(change=dict(change, item="제목")),
                      dict(change=dict(change, target="게이트")), dict(mode="기존 유지"),
                      dict(change=dict(change, action="축소", item="제목")),
                      dict(record="../other.json")]:
            with self.subTest(patch=patch), self.assertRaises(ValueError):
                edit(self.folder, dict(self.data, **patch))
        self.assertFalse((self.record.parent / "edit.json").exists())

    def test_keep_evidence(self):
        procedure = {"양식": ["기한"]}
        result = edit(self.folder, dict(self.base, original=procedure))
        self.assertEqual(result["adopted"], procedure)
        self.assertEqual(result["reported_practice"]["result"], result["quote"])
        self.assertEqual(result["results_origin"], "자기 보고")
