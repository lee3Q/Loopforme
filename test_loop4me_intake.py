"""실습 시작 분기와 합성 발췌에 대한 검사."""

import unittest

from skills.loopforme.intake import QUIZZES, WELCOME, intake
from skills.loopforme.lesson import INTRO


class IntakeTest(unittest.TestCase):
    def test_first_message_and_lesson_choices(self):
        self.assertEqual(intake(), {"step": "onboarding", "message": WELCOME})
        for label in ("안녕하세요", "강의(선택)", "이해 테스트", "정리·저장", "②"):
            self.assertIn(label, WELCOME)
        study = intake(lesson="learn", history="yes")
        skip = intake(lesson="skip", history="none", task="주간 보고")
        self.assertEqual(study["step"], "test")
        self.assertEqual(skip["step"], "test")
        self.assertIn(INTRO, study["message"])
        self.assertNotIn(INTRO, skip["message"])
        self.assertTrue(study["message"].endswith(skip["message"]))
        self.assertTrue(study["lecture_shown"])
        retry = intake(lesson="learn", lecture_shown=True, attempt=2, answer="1")
        self.assertEqual(retry["attempt"], 0)
        self.assertEqual(intake(lesson="learn", lecture_shown=True, attempt=0), skip)

    def test_wrong_answer_stays_in_test_and_correct_answer_opens_work_choice(self):
        wrong = intake(lesson="skip", answer="1", history="yes")
        self.assertEqual((wrong["step"], wrong["attempt"]), ("test", 1))
        self.assertNotIn("Harvest", wrong["message"])
        self.assertIn("도구 반환 기록", wrong["message"])
        self.assertNotIn(QUIZZES[0][2], wrong["message"])
        self.assertNotIn(QUIZZES[1][2], wrong["message"])
        correct = intake(lesson="skip", attempt=1, answer="1")
        self.assertEqual(correct["step"], "work")
        self.assertTrue(correct["passed"])
        self.assertIn("Harvest", correct["message"])
        self.assertIn("새 업무", correct["message"])
        self.assertNotIn(QUIZZES[1][2], correct["message"])

    def test_requested_supplement_keeps_current_question_without_repeating_lecture(self):
        for choice in ("learn", "skip"):
            for attempt, (quiz, _, explanation) in enumerate(QUIZZES):
                with self.subTest(choice=choice, attempt=attempt):
                    reply = intake(lesson=choice, attempt=attempt, explain=True)
                    self.assertEqual((reply["step"], reply["attempt"]), ("test", attempt))
                    self.assertIn(explanation, reply["message"])
                    self.assertTrue(reply["message"].endswith(quiz))
                    self.assertNotIn(INTRO, reply["message"])
        with self.assertRaises(ValueError):
            intake(lesson="skip", answer="2", explain=True)

    def test_selected_quotes_and_confirmation(self):
        data = dict(lesson="skip", passed=True, history="yes", task="회의 요약")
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
        data = dict(lesson="skip", passed=True, history="yes", excerpt="나: 요약해줘", request="요약해줘")
        self.assertEqual(intake(**data)["message"].count("미확인"), 2)
        self.assertEqual(intake(**data, confirmed=True)["step"], "task")

    def test_live_paths(self):
        for history in ("none", "unknown", "skip"):
            with self.subTest(history=history):
                for missing in ("미정", "모름", "미확인", "없음", "unknown"):
                    self.assertEqual(intake(lesson="skip", passed=True, history=history, task=missing)["step"], "task")
                prompt = intake(lesson="skip", passed=True, history=history, task=" ")
                self.assertEqual(prompt["step"], "task")
                self.assertIn("최근 두 번 설명한 일이나 직접 고친 결과", prompt["message"])
                self.assertEqual(prompt["message"].count("?"), 1)
                prepare = intake(lesson="skip", passed=True, history=history, task="주간 보고")
                self.assertEqual(prepare["step"], "prepare")
                self.assertIn("어떤 결과", prepare["message"])
