"""워크숍 현장 경로. 외부 호출 없이 합성 입력으로 실제 코드와 저장/재채점을 실행한다."""

import copy
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest

from skills.loopforme.field import demo, evaluate, plan
from skills.loopforme.intake import intake


def runitem(value):
    return dict(executed=True, result=value)


def scenario():
    """합성 명세서의 납기만 선택한다. C의 값은 고정한 규칙에 주어지지 않는다."""
    data = dict(confirmed=True, version="v1", mode="system", change="납기행 선택",
                rules={"납기": {"role": "개선", "expected": "equals"}}, runs={})
    data["plan_id"] = plan(data)
    for case, source, answer in (
        ("A", "검토 2일\n납기 9일", "9일"),
        ("B", "견적 12일\n납기 13일", "13일"),
        ("R", "납기 5일", "5일"),
        ("C", "검토 4일", "미정"),
    ):
        lines = source.splitlines()
        row = data["runs"][case] = {"input":source, "expected":{"납기":answer}}
        if case != "C":
            row["before"] = runitem(lines[0].split()[-1])
        row["after"] = runitem(next((v[3:] for v in lines if v.startswith("납기 ")), "미정"))
    return data


class FieldTest(unittest.TestCase):
    def cli(self, args=(), data=None, fail=False):
        command = [sys.executable, "-B", "skills/loopforme/field.py", *args]
        result = subprocess.run(command, text=True, capture_output=True, input=json.dumps(data))
        if fail:
            self.assertNotEqual(result.returncode, 0, result.stdout)
            self.assertIn("보류", result.stderr)
            return
        self.assertEqual(result.returncode, 0, result.stderr)
        return json.loads(result.stdout)

    def test_fit_requires_participant(self):
        for fit in ("simple", "keep", "case", "system"):
            self.assertEqual(intake(fit=fit, confirmed="yes")["step"], "fit")
            self.assertEqual(intake(fit=fit, confirmed=True)["needs_edit"], fit in ("case", "system"))

    def test_already_good_and_simple_no_candidate(self):
        for mode,expected in (("simple", "단순 처리"), ("keep", "기존 유지")):
            value = "2026/12/27".replace("/", "-")
            data = dict(confirmed=True, version="1", mode=mode,
                        rules={"형식":{"role":"유지", "test":{"op":"equals","value":"2026-12-27"}}},
                        runs={"A":{"input":"2026/12/27","before":runitem(value)}})
            self.assertEqual(evaluate(data)["decision"], expected)
            self.assertRaises(ValueError, evaluate, dict(data, change="강제 변경"))
            data["runs"]["A"]["after"] = runitem(value)
            self.assertRaises(ValueError, evaluate, data)

    def test_existing_one_run_still_needs_evidence(self):
        data = dict(confirmed=True, version="1", mode="keep",
                    rules={"형식":{"role":"유지", "test":{"op":"equals","value":"2026-12-27"}}},
                    runs={"A":{"input":"날짜 바꾸기"}})
        self.assertEqual(evaluate(data)["decision"],"보류")
        data["runs"]["A"]["before"] = runitem("2026/12/27")
        self.assertEqual(evaluate(data)["decision"],"보류")

    def test_guide_example_one_output_only(self):
        guide = Path("skills/loopforme/FIELD.md").read_text()
        data = json.loads(guide.split("```json")[1].split("```")[0])
        self.assertEqual(evaluate(data)["decision"],"보류")
        data["plan_id"] = self.cli(["--plan"], {k:v for k,v in data.items() if k!="runs"})["plan_id"]
        self.assertEqual(self.cli(data=data)["report"]["decision"],"이번 결과 채택")

    def test_changed_criteria_force_retest(self):
        data = scenario()
        self.assertRaises(ValueError, evaluate, dict(data, confirmed=False))
        self.assertRaises(ValueError, evaluate, dict(data, version="v2"))
        data["rules"]["납기"]["expected"] = "contains"
        self.assertRaises(ValueError, evaluate, data)

    def test_regression_blocks_trial_even_without_c(self):
        first, second = self.cli(["--demo", "--detail"])
        self.assertEqual(first["검사"]["decision"], "기각")
        self.assertEqual(first["검사"]["failed"], ["R/after/신청 대상에게만 링크"])
        self.assertNotIn("C", first["실행"])
        self.assertEqual(second["검사"]["decision"], "잠정 채택")
        self.assertIn("C", second["실행"])

    def test_floor_11_is_not_1(self):
        example = demo("수신자 확인")
        data = dict(mode="system", version="1", confirmed=True, change="수신자 확인",
                    rules={"장소 유지":{"role":"유지","expected":"contains"},
                           "신청 대상에게만 링크":{"role":"개선","expected":"equals"}},runs=example["실행"])
        data["plan_id"] = plan(data)
        data["runs"]["C"]["after"]["result"] = "장소는 11층입니다."
        self.assertIn("C/after/장소 유지", evaluate(data)["failed"])

    def test_missing_test_or_unseen_input_forces_hold(self):
        for case in ("B","C","R"):
            d=scenario()
            del d["runs"][case]
            self.assertEqual(evaluate(d)["decision"],"보류")
        d=scenario()
        d["runs"]["C"]["input"] = d["runs"]["R"]["input"]
        self.assertEqual(evaluate(d)["decision"],"보류")
        d=scenario()
        d["runs"]["A"]["after"]["input"]="다른 입력"
        self.assertEqual(evaluate(d)["decision"],"보류")

    def test_no_pass_for_unobserved_data(self):
        for item in [dict(executed=False,result="미정"), runitem(""), runitem("미실행"),runitem("미확인")]:
            d=scenario()
            d["runs"]["C"]["after"]=item
            self.assertEqual(evaluate(d)["decision"],"보류")
        d=scenario()
        del d["runs"]["C"]["expected"]
        self.assertEqual(evaluate(d)["decision"],"보류")

    def test_missing_deadline_is_valid_result(self):
        d=scenario()
        for text in ("미정","없음"):
            d["runs"]["C"]["expected"]["납기"]=text
            d["runs"]["C"]["after"]["result"]=text
            self.assertEqual(evaluate(d)["decision"],"잠정 채택")

    def test_subjective_requires_evidence_and_separate_session(self):
        data = dict(confirmed=True, version="1", mode="case", change="문장 순서만 이동",session="writer",
                    rules={"명료성":{"role":"개선","evaluator":"LLM","independent":True}},
                    runs={"A":{"input":"제안서", "before":runitem("기타\n가격"), "after":runitem("가격\n기타")}})
        data["plan_id"]=plan(data)
        self.assertEqual(evaluate(data)["decision"],"보류")
        for side, desc in (("before","기타"),("after","가격")):
            item = data["runs"]["A"][side]
            item["reviews"]={"명료성":{"passed":side=="after", "evidence":f"첫 줄 {desc}", "session":"writer"}}
        self.assertEqual(evaluate(data)["decision"],"보류")
        for side in ("before","after"):
            data["runs"]["A"][side]["reviews"]["명료성"]["session"]="reviewer"
        self.assertEqual(evaluate(data)["decision"],"이번 결과 채택")

    def test_tie_does_not_mean_improvement(self):
        d=scenario()
        d["runs"]["A"]["before"]["result"]="9일"
        self.assertEqual(evaluate(d)["decision"],"기존 유지")
        d["tie"]="보류"
        d["plan_id"]=plan(d)
        self.assertEqual(evaluate(d)["decision"],"보류")

    def test_save_no_overwrite_and_replay(self):
        with TemporaryDirectory() as tmp:
            path = Path(tmp)/"개인 기록.json"
            d=scenario()
            self.cli(["--save",str(path)],d,fail=True)
            self.assertFalse(path.exists())
            saved=self.cli(["--save",str(path),"--approved"],d)
            self.assertEqual(saved,json.loads(path.read_text()))
            self.assertEqual(path.stat().st_mode & 0o077,0)
            old = path.read_bytes()
            self.cli(["--save",str(path),"--approved"],d,fail=True)
            self.assertEqual(path.read_bytes(),old)
            replay=self.cli(["--replay",str(path)])
            self.assertTrue(replay["저장 판정과 일치"])
            self.assertEqual(replay["기록 재채점"]["decision"],"잠정 채택")
            mismatch=copy.deepcopy(saved)
            mismatch["data"]["runs"]["C"]["after"]["result"]="4일"
            path.write_text(json.dumps(mismatch))
            self.assertFalse(self.cli(["--replay",str(path)])["저장 판정과 일치"])

    def test_invalid_check_rejected(self):
        d=scenario()
        d["rules"]["납기"]["expected"]="approximate"
        self.assertRaises(ValueError,plan,d)


if __name__ == "__main__":
    unittest.main()
