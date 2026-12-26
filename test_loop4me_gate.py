from practice_fixture import agreement, confirm_design
import json
import subprocess
import sys
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from skills.loopforme.edit import edit
from skills.loopforme.gate import gate
from skills.loopforme.progress import progress
from skills.loopforme.record import save


class GateFixture:
    def configure(self, rules):
        pass

    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.folder = Path(tmp.name)
        progress(self.folder, 1)
        self.rows = {}
        rules = {}
        for role, check in [("개선", "기한 명시"), ("유지", "제목 유지"), ("금지", "주소 없음")]:
            fields = dict(method="사람", evaluator="참가자", source="본문", check=check)
            rules[role] = dict(fields, role=role, independent=False, definition=check,
                               evidence="본문 대조", tolerance="정확히", reject_example=check+" 실패")
            self.rows[role] = dict(fields, before=dict(passed=role != "개선", 관찰="제목만"),
                                  after=dict(passed=True, 관찰="제목과 기한만"))
        self.lock = dict(action="lock", input="비교", plan=dict(
            confirmed=True, rules=rules, tie="기존 유지", missing="보류"))
        self.configure(rules)
        confirm_design(self.folder, self.lock["plan"])
        a = self.run_case("연습", "기존", "제목")
        progress(self.folder, 2)
        agreement(self.folder, self.lock["plan"])
        progress(self.folder, 3)
        edit(self.folder, dict(record=a, confirmed=True, mode="품질 개선",
                               quote="제목", hypothesis="기한 칸 누락",
                               original={"양식": ["제목"]},
                               change=dict(target="양식", action="추가", item="기한")))
        progress(self.folder, 4)
        self.revise = dict(action="revise", confirmed=True,
                           change=dict(target="양식", action="추가", item="마감일"))

    def run_case(self, case, version, result):
        return save(self.folder, dict(executed=True, input=case, version=version,
                                      result=result, result_by="AI")).name

    def pair(self, n=1):
        return dict(action="B", results=self.rows,
                    before=self.run_case("비교", f"기존/{n}/B/before", "제목"),
                    after=self.run_case("비교", f"후보/{n}/B/after", "제목 기한"))

    def open_case(self):
        gate(self.folder, self.lock)
        state = gate(self.folder, self.pair())
        self.assertEqual((state["C"], state["decision"]), ("미실행", "보류"))
        progress(self.folder, 5)
        gate(self.folder, dict(action="open", input="최종"))

    def final(self, case="최종", n=1):
        return gate(self.folder, dict(action="C", results=self.rows,
                    after=self.run_case(case, f"후보/{n}/C/after", "제목 기한")))


class GateTest(GateFixture, unittest.TestCase):
    def test_order_and_identical_input(self):
        for data in (dict(self.lock, input=" 연습 "), dict(self.lock, C="최종"),
                     dict(action="open", input="최종"), self.pair()):
            with self.assertRaises(ValueError):
                gate(self.folder, data)
        state = gate(self.folder, self.lock)
        self.assertEqual((state["B"], state["C"]), ("미실행", "미실행"))
        pair = self.pair()
        for invalid in (dict(pair, after=pair["before"]), dict(pair, plan={}),
                        dict(pair, before=self.run_case("별개", "v1/1/B/before", "제목")),
                        dict(pair, after=self.run_case("비교", "v1/1/B/after", "")),
                        dict(action="open", input="최종")):
            with self.assertRaises(ValueError):
                gate(self.folder, invalid)
        self.assertEqual(gate(self.folder, pair)["next"], "open")

    def test_required_violation_blocks_c_even_with_missing_evidence(self):
        gate(self.folder, self.lock)
        del self.rows["개선"]
        self.rows["금지"]["after"] = dict(passed=False, 관찰="주소 노출")
        state = gate(self.folder, self.pair())
        self.assertEqual((state["decision"], state["C"]), ("기각", "미실행"))
        progress(self.folder, 5)
        with self.assertRaises(ValueError):
            gate(self.folder, dict(action="open", input="최종"))

    def test_tie(self):
        gate(self.folder, self.lock)
        self.rows["개선"]["before"]["passed"] = True
        self.assertEqual(gate(self.folder, self.pair())["decision"], "기존 유지")

    def test_resume_and_provisional(self):
        self.open_case()
        script = Path(__file__).parent / "skills/loopforme/gate.py"
        state = json.loads(subprocess.check_output(
            [sys.executable, "-B", script, self.folder], input="{}", text=True))
        self.assertEqual((state["next"], state["C"]), ("C", "미실행"))
        with self.assertRaises(ValueError):
            self.final("비교")
        for row in self.rows.values():
            del row["before"]
        self.assertEqual(self.final()["decision"], "잠정 채택")
        with self.assertRaises(ValueError):
            self.final()

    def test_skip_unseen_c(self):
        gate(self.folder, self.lock)
        gate(self.folder, self.pair())
        progress(self.folder, 5)
        gate(self.folder, dict(action="skip"))
        state = gate(self.folder, {})
        self.assertEqual((state["C"], state["decision"], state["next"]),
                         ("미실행", "보류", "정리"))
        self.assertNotIn("final_input", state)

    def test_final_missing(self):
        self.open_case()
        del self.rows["유지"]["after"]["관찰"]
        state = self.final()
        self.assertEqual((state["C"], state["decision"]), ("실행", "보류"))
        self.assertIsNone(state["adopted"])

    def test_revision_after_opening_and_after_scoring(self):
        self.open_case()
        state = gate(self.folder, self.revise)
        self.assertEqual((state["next"], state["C"]), ("B", "미실행"))
        with self.assertRaises(ValueError):
            gate(self.folder, self.pair())
        gate(self.folder, self.pair(2))
        for case in ("연습", "비교", "최종"):
            with self.assertRaises(ValueError):
                gate(self.folder, dict(action="open", input=case))
        gate(self.folder, dict(action="open", input="새 사례"))
        self.rows["유지"]["after"] = dict(passed=False, 관찰="제목 누락")
        self.assertEqual(self.final("새 사례", 2)["decision"], "기각")
        self.assertEqual(gate(self.folder, self.revise)["round"], 3)

    def test_evidence_sources_and_selection(self):
        gate(self.folder, self.lock)
        pair = self.pair()
        pair["results"]["개선"]["after"]["origin"] = "자동"
        state = gate(self.folder, pair)
        self.assertIsNone(state["adopted"])
        self.assertEqual(state["reported_practice"]["input"], "연습")
        comparison = state["comparison"]
        self.assertEqual(comparison["results_origin"], "자기 보고")
        self.assertEqual(comparison["automatic"]["result_diff"][-2:], ["-제목", "+제목 기한"])
        for side in ("before", "after"):
            record = self.folder / "loop4me-private" / pair[side]
            self.assertEqual(comparison["reported_runs"][side], json.loads(record.read_text()))
        progress(self.folder, 5)
        gate(self.folder, dict(action="open", input="최종"))
        self.final()
        saved = gate(self.folder, {})
        self.assertEqual(saved["adopted"], saved["candidate"])
        self.assertEqual(saved["final"]["reported_runs"]["after"]["input"], "최종")
        self.assertEqual(saved["final"]["results"]["개선"]["after"]["관찰"], "제목과 기한만")
        self.assertEqual(saved["final"]["report"]["decision"], saved["decision"])
        self.assertNotIn("result_diff", saved["final"]["automatic"])

    def test_replan_preserves_history_requires_new_scores_and_cases(self):
        self.open_case()
        old = self.final()
        path = self.folder / "loop4me-private/gate-4.json"
        plan = dict(self.lock["plan"], tie="보류")
        for invalid in (self.lock["plan"], dict(plan, confirmed=False)):
            with self.assertRaises(ValueError):
                gate(self.folder, dict(action="replan", plan=invalid))
        state = gate(self.folder, dict(action="replan", plan=plan))
        self.assertEqual(json.loads(path.read_text()), old)
        self.assertEqual((state["criteria_version"], state["round"], state["next"]), (2, 2, "B"))
        self.assertIsNone(state["adopted"])
        for key in ("comparison", "final", "final_input"):
            self.assertNotIn(key, state)
        for stale in (self.pair(2), dict(self.pair(), criteria_version=2),
                      dict(self.pair(2), criteria_version=1)):
            with self.assertRaises(ValueError):
                gate(self.folder, stale)
        gate(self.folder, dict(self.pair(2), criteria_version=2))
        with self.assertRaises(ValueError):
            gate(self.folder, dict(action="open", input="최종"))
        gate(self.folder, dict(action="open", input="새 사례"))
        with self.assertRaises(ValueError):
            self.final("새 사례", 2)
        self.rows["유지"]["after"]["passed"] = False
        result = gate(self.folder, dict(action="C", results=self.rows, criteria_version=2,
                      after=self.run_case("새 사례", "후보/2/C/after", "기한")))
        self.assertEqual(result["decision"], "기각")
        self.assertEqual(result["adopted"], result["original"])

    def test_design_change_blocks_old_verdict(self):
        from skills.loopforme.design import design
        from skills.loopforme.loop import QUESTIONS, loop
        from practice_fixture import mock_decisions

        def confirm(version):
            design(self.folder, dict(version=version, confirm=True))
            loop(self.folder, dict(revision=f"v{version}-0", answers={k: k for k in QUESTIONS},
                                   decisions=mock_decisions()))
            loop(self.folder, dict(revision=f"v{version}-1", confirm=True))

        self.open_case()
        design(self.folder, dict(version=1, field={"rule": "개선"}, value="기한 명시"))
        with self.assertRaises(ValueError):
            self.final()
        confirm(2)
        self.assertEqual(gate(self.folder, {})["next"], "replan")
        with self.assertRaises(ValueError):
            self.final()
        state = gate(self.folder, dict(action="replan", plan=self.lock["plan"]))
        self.assertEqual((state["revision"], state["criteria_version"]), ("v2-2", 2))



class ReportedCheckTest(GateFixture, unittest.TestCase):
    def configure(self, rules):
        rules["개선"].update(method="코드", evaluator="검사기")

    def test_pasted_code_output_is_reported_even_when_results_identical(self):
        rule = self.lock["plan"]["rules"]["개선"]
        rule.update(method="코드", evaluator="검사기")
        self.rows["개선"].update(method="코드", evaluator="검사기")
        for side in ("before", "after"):
            self.rows["개선"][side] = dict(passed=False, 검사출력="기한 없음")
        gate(self.folder, self.lock)
        pair = self.pair()
        pair["after"] = self.run_case("비교", "후보/1/B/after", "제목")
        state = gate(self.folder, pair)
        self.assertEqual(state["comparison"]["automatic"],
                         dict(lengths=dict(before=2, after=2), result_diff=[]))
        self.assertEqual(state["comparison"]["results_origin"], "자기 보고")
        self.assertEqual(state["decision"], "기존 유지")
        self.assertEqual(state["adopted"], state["original"])


class AutomaticCheckTest(GateFixture, unittest.TestCase):
    def configure(self, rules):
        for name, op, value in (("개선", "contains", "기한"), ("유지", "contains", "제목"),
                                ("금지", "excludes", "주소")):
            rules[name].update(method="코드", evaluator="검사기", test=dict(op=op, value=value))

    def test_saved_text_overrides_pasted_claims(self):
        gate(self.folder, self.lock)
        pair = self.pair()
        pair["after"] = self.run_case("비교", "후보/1/B/after", "제목 기한 주소")
        result = gate(self.folder, pair)
        self.assertEqual(result["decision"], "기각")
        comp = result["comparison"]
        self.assertTrue(comp["submitted_results"]["금지"]["after"]["passed"])
        self.assertFalse(comp["automatic"]["checks"]["after"]["금지"]["passed"])
        self.assertEqual(comp["results_origin"], "자동 검사")

    def test_automatic_comparison_and_final(self):
        self.rows = {}
        self.open_case()
        final = self.final()
        self.assertEqual(final["decision"], "잠정 채택")
        self.assertEqual(final["final"]["automatic"]["checks"]["after"]["개선"]["검사출력"],
                         "contains count=1")
