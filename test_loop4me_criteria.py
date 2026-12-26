import json
import subprocess
import sys
import unittest
from copy import deepcopy
from pathlib import Path

from skills.loopforme.criteria import assess, validate

SKILL = Path(__file__).parent / "skills/loopforme"


class CriteriaTest(unittest.TestCase):
    def setUp(self):
        guide = (SKILL / "PROTOCOL.md").read_text(encoding="utf-8")
        section = guide.split("## 3단계에서 채택 조건 정하기")[1]
        self.plan = json.loads(section.split("```json")[1].split("```")[0])["plan"]
        self.plan["confirmed"] = True
        self.rows = {}
        for name, key, old, new in [
            ("요청", "인용", "안녕하세요.", "견적서를 보내 주세요."),
            ("주소", "검사출력", "주소 0건", "주소 0건"),
            ("기한", "관찰", "둘 다 3일", "둘 다 3일"),
        ]:
            rule = self.plan["rules"][name]
            self.rows[name] = {
                **{k: rule[k] for k in ("method", "evaluator", "source", "check")},
                "before": {"passed": name != "요청", key: old},
                "after": {"passed": True, key: new},
            }

    def cli(self, *args, **extra):
        return json.loads(subprocess.check_output(
            [sys.executable, SKILL / "criteria.py", *args],
            input=json.dumps({"plan": self.plan, **extra}), text=True
        ))

    def test_guide_and_cli(self):
        self.plan["confirmed"] = False
        self.assertEqual(self.cli()["decision"], "보류")
        self.plan["confirmed"] = True
        self.assertEqual(self.cli(), {"status": "기준 확인"})
        self.assertEqual(self.cli(results=self.rows)["decision"], "조건 충족")

    def test_required_agreement(self):
        for field in self.plan:
            plan = deepcopy(self.plan)
            del plan[field]
            self.assertTrue(validate(plan))
        for name, rule in self.plan["rules"].items():
            plan = deepcopy(self.plan)
            del plan["rules"][name]
            self.assertTrue(validate(plan))
            for field in rule:
                plan = deepcopy(self.plan)
                plan["rules"][name][field] = " "
                self.assertTrue(validate(plan))
        self.plan["missing"] = "기존 유지"
        self.assertTrue(validate(self.plan))

    def test_only_verified_mandatory_failure_overrides_missing(self):
        self.rows["주소"]["after"]["passed"] = False
        for name, row in self.rows.items():
            for field in row:
                rows = deepcopy(self.rows)
                del rows[name][field]
                self.assertEqual(assess(self.plan, rows)["decision"],
                                 "보류" if name == "주소" and field != "before" else "기각")
            for side in ("before", "after"):
                for invalid in ({"passed": True}, {"passed": 1}, {"passed": True, "관찰": "미확인"}):
                    rows = deepcopy(self.rows)
                    rows[name][side] = invalid
                    self.assertEqual(assess(self.plan, rows)["decision"],
                                     "보류" if name == "주소" and side == "after" else "기각")
        self.rows["주소"]["after"] = {"passed": True, "인용": "주소가 없습니다."}
        self.assertEqual(assess(self.plan, self.rows)["decision"], "보류")
        del self.rows["요청"]
        self.assertEqual(assess(self.plan, self.rows)["decision"], "보류")

    def test_ties_regression_and_mandatory_conditions(self):
        self.rows["요청"]["before"]["passed"] = True
        for tie in ("기존 유지", "보류"):
            self.plan["tie"] = tie
            self.assertEqual(assess(self.plan, self.rows)["decision"], tie)
        for name in self.rows:
            rows = deepcopy(self.rows)
            rows[name]["after"]["passed"] = False
            self.assertEqual(assess(self.plan, rows)["decision"], "기각")

    def test_every_improvement_required(self):
        self.plan["rules"]["추가"] = dict(self.plan["rules"]["요청"], check="요청이 한 가지인가?")
        self.rows["추가"] = dict(deepcopy(self.rows["요청"]), check="요청이 한 가지인가?")
        self.rows["추가"]["after"]["passed"] = False
        self.assertEqual(assess(self.plan, self.rows)["decision"], "기존 유지")
        self.rows["추가"]["evaluator"] = "다른 모델"
        self.assertEqual(assess(self.plan, self.rows)["decision"], "보류")

    def test_each_rubric_requires_all_details(self):
        for name in self.plan["rules"]:
            for key in ("definition", "evidence", "evaluator", "tolerance", "reject_example",
                        "independent"):
                plan = deepcopy(self.plan)
                del plan["rules"][name][key]
                self.assertEqual(assess(plan, self.rows)["decision"], "보류")

    def test_absolute_one_side_without_comparison(self):
        for side in ("before", "after"):
            rows = deepcopy(self.rows)
            for row in rows.values():
                del row["before" if side == "after" else "after"]
            report = self.cli("--absolute", side, results=rows)
            self.assertNotIn("decision", report)
            self.assertEqual(report["scores"]["요청"]["passed"], side == "after")
            self.assertFalse(report["scores"]["요청"]["independent"])
            self.assertEqual(assess(self.plan, rows)["decision"], "보류")

    def test_independence_required_on_both_sides(self):
        for name, rule in self.plan["rules"].items():
            rule["independent"] = True
            for side in ("before", "after"):
                self.rows[name][side].update(separate_session=True, review_session="검토")
            for side in ("before", "after"):
                item = self.rows[name][side]
                for separate, reviewer in [(True, " 작성 "), (False, "다른 역할"), (True, "")]:
                    item.update(separate_session=separate, review_session=reviewer)
                    self.assertEqual(assess(self.plan, self.rows, "작성")["decision"], "보류")
                item.update(separate_session=True, review_session="검토")
        self.assertEqual(assess(self.plan, self.rows)["decision"], "보류")
        self.assertEqual(self.cli(session="작성", results=self.rows)["decision"], "조건 충족")
        for row in self.rows.values():
            row["after"]["separate_session"] = False
        self.assertEqual(assess(self.plan, self.rows, "작성")["decision"], "보류")

    def test_private_packet_only_requested_material_and_rules(self):
        from tempfile import TemporaryDirectory
        from skills.loopforme.criteria import packet

        with TemporaryDirectory() as folder:
            material = {"input": "요청서", "output": "한 결과"}
            with self.assertRaises(ValueError):
                packet(Path(folder), self.plan, material)
            self.plan["rules"]["요청"]["independent"] = True
            with self.assertRaises(ValueError):
                packet(Path(folder), self.plan, dict(material, history="비공개"))
            paths = []
            for output in ("기존 문장", "새 문장"):
                material["output"] = output
                path = Path(self.cli("--packet", folder, material=material,
                                     results=self.rows, history="비공개")["packet"])
                paths.append(path)
                self.assertEqual(path.stat().st_mode & 0o077, 0)
                data = json.loads(path.read_text())
                self.assertEqual(set(data), {"안내", "material", "rules"})
                self.assertEqual(data["material"], material)
                self.assertEqual(list(data["rules"]), ["요청"])
                rule = data["rules"]["요청"]
                for key in ("definition", "evidence", "evaluator", "tolerance", "reject_example"):
                    self.assertEqual(rule[key], self.plan["rules"]["요청"][key])
            self.assertNotEqual(*paths)
