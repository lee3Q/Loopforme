"""실습 시작 분기와 합성 발췌에 대한 검사."""

import unittest

from skills.loopforme.intake import ORDER, WELCOME, intake
from skills.loopforme.lesson import REVIEW, review_prompt


class IntakeTest(unittest.TestCase):
    def test_start_modes_both_wait_at_run(self):
        self.assertEqual(intake(), {"step": "onboarding", "message": WELCOME})
        for label in ("안녕하세요", "개념 복습", "바로 한 문장으로 복습", "건너뛰기"):
            self.assertIn(label, WELCOME)
        for mode in ("learn", "skip"):
            reply = intake(lesson=mode, history="yes", task="이미 정한 업무")
            self.assertEqual((reply["step"], reply["concept"], reply["completed"]), ("concept", "Run", []))
            self.assertTrue(reply["message"].endswith(review_prompt("Run")))
            self.assertEqual(reply["message"].count("한 문장으로 설명해 주세요."), 1)
            self.assertEqual(REVIEW["Run"][1] in reply["message"], mode == "learn")
            self.assertNotIn(REVIEW["Trace"][1], reply["message"])
            self.assertNotIn("Harvest", reply["message"])

    def test_each_turn_advances_one_concept_after_understanding_or_skip(self):
        completed = []
        reply = intake(lesson="learn")
        for index, concept in enumerate(ORDER):
            self.assertEqual(reply["concept"], concept)
            self.assertEqual(reply["completed"], completed)
            for node, (_, summary, _, _) in REVIEW.items():
                self.assertEqual(summary in reply["message"], node == concept)
            self.assertEqual(reply["message"].count("한 문장으로 설명해 주세요."), 1)
            self.assertTrue(reply["message"].endswith(f"{concept}의 역할을 한 문장으로 설명해 주세요."))
            self.assertNotIn(reply["check"], reply["message"])
            advance = "skip" if index in (1, 4) else "understood"
            reply = intake(lesson="learn", completed=completed, concept=concept, action=advance)
            completed.append("skipped" if advance == "skip" else "understood")
        self.assertEqual(reply["step"], "work")
        self.assertEqual(reply["completed"], completed)
        self.assertIn("Harvest", reply["message"])
        self.assertIn("새 업무", reply["message"])

    def test_retry_and_requested_supplement_stay_on_current_concept(self):
        for index, concept in enumerate(ORDER):
            question = review_prompt(concept)
            _, summary, _, hint = REVIEW[concept]
            completed = ["understood"] * index
            for action in ("retry", "explain"):
                reply = intake(lesson="learn", completed=completed, concept=concept, action=action)
                self.assertEqual(reply["concept"], concept)
                self.assertEqual(reply["completed"], completed)
                self.assertTrue(reply["message"].endswith(question))
                self.assertNotIn(summary, reply["message"])
                self.assertEqual(hint in reply["message"], action == "explain")

    def test_stale_concept_or_invalid_progress_cannot_advance(self):
        for extra in ({"concept": "Gate", "action": "skip"},
                      {"completed": ["understood"], "concept": "Run", "action": "understood"},
                      {"completed": ["maybe"]}, {"completed": ["skipped"] * 6},
                      {"concept": "Run", "action": "next"}):
            with self.subTest(extra=extra), self.assertRaises(ValueError):
                intake(lesson="learn", **extra)

    def test_selected_quotes_and_confirmation(self):
        data = dict(lesson="skip", completed=["understood"] * 5, history="yes", task="회의 요약")
        self.assertEqual(intake(**data)["step"], "excerpt")
        data.update(excerpt="나: 회의를 요약해줘\nAI: 목요일 출시\n나: 금요일로 수정",
                    request="회의를 요약해줘", result="목요일 출시", edit="금요일로 수정")
        review = intake(**data)
        self.assertEqual(review["step"], "confirm")
        self.assertEqual(review["message"].splitlines(), [
            "원래 요청 · 회의를 요약해줘", "AI 결과 · 목요일 출시",
            "사람이 고친 부분 · 금요일로 수정", "이 정리가 맞나요?",
        ])
        self.assertEqual(intake(**data, confirmed="false")["step"], "confirm")
        self.assertEqual(intake(**data, confirmed=True)["step"], "prepare")
        for field in ("request", "result", "edit"):
            with self.subTest(field=field), self.assertRaises(ValueError):
                intake(**{**data, field: "다른 대화 내용"}, confirmed=True)

    def test_partial_excerpt(self):
        data = dict(lesson="skip", completed=["understood"] * 5, history="yes", excerpt="나: 요약해줘", request="요약해줘")
        self.assertEqual(intake(**data)["message"].count("미확인"), 2)
        self.assertEqual(intake(**data, confirmed=True)["step"], "task")

    def test_live_paths(self):
        for history in ("none", "unknown", "skip"):
            with self.subTest(history=history):
                for missing in ("미정", "모름", "미확인", "없음", "unknown"):
                    self.assertEqual(intake(lesson="skip", completed=["understood"] * 5, history=history, task=missing)["step"], "task")
                prompt = intake(lesson="skip", completed=["understood"] * 5, history=history, task=" ")
                self.assertEqual(prompt["step"], "task")
                self.assertIn("최근 두 번 설명한 일이나 직접 고친 결과", prompt["message"])
                self.assertEqual(prompt["message"].count("?"), 1)
                prepare = intake(lesson="skip", completed=["understood"] * 5, history=history, task="주간 보고")
                self.assertEqual(prepare["step"], "prepare")
                self.assertIn("어떤 결과", prepare["message"])
