"""실습 시작 분기와 합성 발췌에 대한 검사."""

import unittest
from pathlib import Path

from skills.loopforme.intake import intake


class IntakeTest(unittest.TestCase):
    def test_first_question(self):
        question = "다시 해보고 싶은 업무를 AI와 진행한 대화가 있나요?"
        self.assertEqual(intake()["message"], question)
        skill = Path(__file__).parent / "skills/loopforme/SKILL.md"
        self.assertEqual(next(line for line in skill.read_text().splitlines() if "?" in line), question)

    def test_selected_quotes_and_confirmation(self):
        data = dict(history="yes", task="회의 요약")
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
        data = dict(history="yes", excerpt="나: 요약해줘", request="요약해줘")
        self.assertEqual(intake(**data)["message"].count("미확인"), 2)
        self.assertEqual(intake(**data, confirmed=True)["step"], "task")

    def test_live_paths(self):
        for history in ("none", "unknown", "skip"):
            with self.subTest(history=history):
                for missing in ("미정", "모름", "미확인", "없음", "unknown"):
                    self.assertEqual(intake(history, task=missing)["step"], "task")
                prompt = intake(history, task=" ")
                self.assertEqual(prompt["step"], "task")
                self.assertIn("최근 두 번 설명한 일이나 직접 고친 결과", prompt["message"])
                self.assertEqual(prompt["message"].count("?"), 1)
                self.assertEqual(intake(history, task="주간 보고")["step"], "prepare")
