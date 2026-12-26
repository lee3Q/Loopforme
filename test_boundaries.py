"""합의되지 않은 기록과 수정, 기존 판정의 재사용을 차단하는 통합 회귀 검사."""
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from practice_fixture import agreement, confirm_design, mock_plan
from skills.loopforme.design import design
from skills.loopforme.edit import edit, apply_change
from skills.loopforme.gate import gate
from skills.loopforme.handoff import summary
from skills.loopforme.loop import loop
from skills.loopforme.progress import progress
from skills.loopforme.record import save


class Boundaries(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)

    def test_record_requires_design_and_structure(self):
        run = dict(executed=True, input="A", result="출력")
        with self.assertRaises(ValueError):
            save(self.root, run)
        design(self.root, dict(problem="문제", ideal="목표", rules={
            "한 가지": dict(origin="참가자", check="근거가 있는가")}))
        design(self.root, dict(version=1, confirm=True))
        with self.assertRaises(ValueError):
            save(self.root, run)

    def test_no_judge_bypass_or_substitution(self):
        with self.assertRaises(ValueError):
            progress(self.root, True)
        progress(self.root, 1)
        plan = confirm_design(self.root)
        run = save(self.root, dict(executed=True, input="A", result="출력"))
        progress(self.root, 2)
        with self.assertRaises(ValueError):
            edit(self.root, dict(mode="기존 유지", quote="출력", record=run.name, confirmed=True))
        with self.assertRaises(ValueError):
            progress(self.root, 3)
        changed = mock_plan()
        changed["rules"]["금지"]["check"] = "다른 질문"
        with self.assertRaises(ValueError):
            agreement(self.root, changed)
        agreement(self.root, plan)
        progress(self.root, 3)
        edit(self.root, dict(record=run.name, quote="출력", confirmed=True, mode="품질 개선",
                             original={"양식": ["표제"]}, hypothesis="기한 누락",
                             change=dict(action="추가", target="양식", item="기한")))
        progress(self.root, 4)
        with self.assertRaises(ValueError):
            gate(self.root, dict(action="lock", input="B", plan=dict(plan, tie="보류")))
        with self.assertRaises(ValueError):
            apply_change({}, dict(target="양식", action="추가", item="기한"))
        prompt = loop(self.root, {})["prompt"]
        for phrase in ["연습 A", "비교 B", "최종 사례 C", "새로운 C"]:
            self.assertIn(phrase, prompt)

    def test_partial_copy_and_short_input(self):
        for text in ["대외비 가상 명세 문구", "가상 XY 내용"]:
            with self.assertRaises(ValueError):
                summary(text, [{"input": "XY", "result": "편집 전 대외비 가상 명세 문구 끝"}])
