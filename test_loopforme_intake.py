"""첫 화면, 실습 첫 행동, 선택한 발췌만 쓰는 경로의 행동 검사."""
import unittest
from pathlib import Path
from skills.loopforme.intake import intake
from skills.loopforme.lap import sample


class IntakeTest(unittest.TestCase):
    def test_start_and_existing_work(self):
        reply = intake()
        self.assertEqual(reply["step"], "onboarding")
        for text in ("① 지난 대화로 시작하기", "② 내 업무로 시작하기", "③ 예시로 바로 해보기", "체크리스트"):
            self.assertIn(text, reply["message"])
        for text in ("복습", "퀴즈", "강의", "Harvest"):
            self.assertNotIn(text, reply["message"])
        for extra in ({}, {"lesson": "learn"}, {"lesson":"skip", "completed":[]}):
            reply = intake(task="주간 보고", **extra)
            self.assertEqual(reply["step"], "prepare")
            for text in ("주간 보고", "입력", "작은 예"):
                self.assertIn(text, reply["message"])
            self.assertNotIn("①",reply["message"])

    def test_first_lines_and_fallback(self):
        doc = Path("skills/loopforme/SKILL.md").read_text()
        for prefix in ["","$loopforme ","/loopforme "]:
            self.assertEqual(intake(task=prefix.strip()), intake())
            past = intake(task=prefix+"지난 대화로 시작할게요.")
            self.assertEqual(past, intake(choice="1"))
            self.assertEqual(past["step"], "excerpt")
        for row in [intake(),past]:
            for line in row["message"].splitlines():
                if line: self.assertIn("> "+line, doc)
            for field in ("lesson","completed","concept","action"):
                self.assertNotIn(field,row)
        self.assertEqual(intake(choice=3)["message"], sample()["안내"])
        self.assertEqual(intake(choice=2)["step"],"task")

    def test_selected_quotes_and_confirmation(self):
        data=dict(history="yes",task="회의 요약")
        self.assertEqual(intake(**data)["step"],"excerpt")
        data.update(excerpt="나: 회의를 요약해줘\nAI: 목요일 출시\n나: 금요일로 수정",
                    request="회의를 요약해줘",result="목요일 출시",edit="금요일로 수정")
        review=intake(**data)
        self.assertEqual(review["step"],"confirm")
        self.assertEqual(review["trace"],{"원래 요청":"회의를 요약해줘","당시 입력":"미확인",
                  "기존 지시·버전":"미확인","처음 받은 답":"목요일 출시","도구 요청과 반환":"미확인",
                  "내가 남긴 피드백":"금요일로 수정"})
        self.assertEqual(intake(**data, confirmed="false")["step"],"confirm")
        self.assertEqual(intake(**data, confirmed=True)["step"],"prepare")
        for field in ("request","input","base","result","tools","edit"):
            with self.subTest(field=field), self.assertRaises(ValueError):
                intake(**{**data,field:"다른 대화 내용"},confirmed=True)

    def test_partial_excerpt(self):
        data=dict(lesson="skip",completed=["understood"]*5,history="yes",excerpt="나: 요약해줘",request="요약해줘")
        self.assertEqual(intake(**data)["message"].count("미확인"),5)
        self.assertEqual(intake(**data,confirmed=True)["step"],"task")
        self.assertEqual(intake(excerpt="답: 끝",result="끝")["trace"]["당시 입력"],"미확인")

    def test_live_paths(self):
        for history in ("none","unknown","skip"):
            for missing in ("","미정","모름","미확인","없음","unknown"):
                response=intake(history=history,task=missing)
                self.assertEqual(response["step"],"task")
                self.assertIn("반복하는 일",response["message"])
                self.assertIn("작은 예",response["message"])
            self.assertEqual(intake(history=history,task="주간 보고")["step"],"prepare")

    def test_change_choice_while_waiting_for_first_excerpt(self):
        for token in ("2", "②", "내 업무로 시작할게요.", "② 내 업무로 시작하기"):
            with self.subTest(token=token):
                self.assertEqual(intake(history="yes", task=token), intake(choice=2))
                self.assertEqual(intake(history="yes", choice=token), intake(choice=2))
        for token in (3, "3", "③", "③ 예시로 바로 해보기"):
            with self.subTest(token=token):
                redirected = intake(history="yes", choice=token)
                self.assertEqual(redirected, intake(choice=3))
                self.assertIn("보류", redirected["message"])
                self.assertNotIn("결정", redirected)
        self.assertEqual(intake(history="yes", task="③"), intake(choice=3))

    def test_change_choice_before_own_input(self):
        for prev in ("none", "unknown", "skip"):
            for key in ("①", "1", "③", "3"):
                with self.subTest(history=prev, key=key):
                    self.assertEqual(intake(history=prev, task=key), intake(choice=key))
        self.assertEqual(intake(history="yes", task=""), intake(choice="①"))

    def test_number_in_excerpt_is_data(self):
        for val in ("2", "②", "3", "③", "③ 예시로 바로 해보기"):
            with self.subTest(text=val):
                row = intake(history="yes", task=val, excerpt=val, result=val)
                self.assertEqual(row["step"], "confirm")
                self.assertEqual(row["trace"]["처음 받은 답"], val)
                self.assertEqual(intake(history="yes", choice=val, input="주문 3권")["step"],"excerpt")
                self.assertEqual(intake(history="yes", choice=val, confirmed=True)["step"],"excerpt")
                self.assertEqual(intake(history="yes", task=val+"번 책")["step"],"excerpt")
