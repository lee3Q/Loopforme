import unittest
from skills.loopforme.intake import intake
from skills.loopforme.field import evaluate, plan
from test_field import scenario


class OneLap(unittest.TestCase):
    def test_quick_start(self):
        self.assertIn("③ 예시", intake()["message"])
        self.assertIn("가상", intake(history="example")["message"])
        self.assertEqual(intake(task="회의 요약")["step"], "prepare")

    def test_no_auto_advance(self):
        for choice in [None, "마침", "다음", "알아서", 0, 4]:
            reply = intake(finished=True, choice=choice)
            self.assertEqual(reply["step"], "done")
            self.assertNotIn("extension", reply)

    def test_choice_is_only_an_offer(self):
        for number, key in enumerate(("process", "compare", "reuse"), 1):
            reply = intake(finished=True, choice=number)
            self.assertEqual((reply["step"], reply["extension"]), ("offer", key))

    def test_one_input_gate(self):
        d = scenario()
        d["mode"] = "case"
        d["runs"] = {"A": d["runs"]["A"]}
        d["plan_id"] = plan(d)
        self.assertEqual(evaluate(d)["decision"], "이번 결과 채택")
        d["runs"]["A"].pop("after")
        self.assertEqual(evaluate(d)["decision"], "보류")
