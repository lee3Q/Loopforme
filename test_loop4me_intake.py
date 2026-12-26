"""실습 시작 분기와 합성 발췌에 대한 검사."""

import unittest

from skills.loopforme.intake import intake


class IntakeTest(unittest.TestCase):
    def test_start_and_existing_work(self):
        reply = intake()
        self.assertEqual(reply["step"], "onboarding")
        for text in ("안녕하세요", "설계", "실행", "개선", "Harvest", "새 업무"):
            self.assertIn(text, reply["message"])
        for text in ("복습", "퀴즈", "강의"):
            self.assertNotIn(text, reply["message"])
        for extra in ({}, {"lesson": "learn"}, {"lesson": "skip", "completed": []}):
            reply = intake(task="주간 보고", **extra)
            self.assertEqual(reply["step"], "prepare")
            for text in ("안녕하세요", "설계", "실행", "개선", "주간 보고", "어떤 결과"):
                self.assertIn(text, reply["message"])
            self.assertNotIn("Harvest", reply["message"])
            self.assertEqual(reply["message"].count("?"), 1)

    def test_first_question_matches_manual_fallback(self):
        from pathlib import Path
        skill = (Path(__file__).parent / "skills/loopforme/SKILL.md").read_text()
        fallback = skill.split("## 채팅에서 시작하기", 1)[1].split("**어느 단계", 1)[0]
        for line in intake()["message"].splitlines():
            if line:
                self.assertIn("> " + line, fallback)
        self.assertEqual(intake()["message"].count("?"), 1)
        for field in ("lesson", "completed", "concept", "action"):
            self.assertNotIn(field, intake())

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
