from pathlib import Path
import unittest


class PracticeFlowInstructionsTest(unittest.TestCase):
    def test_design_execution_and_decision_contract(self):
        doc = Path("skills/loopforme/SKILL.md").read_text(encoding="utf-8")
        flow = doc.split("## 실습 설계와 개선: 대화 우선 규칙", 1)[1].split("## 채팅에서 시작하기", 1)[0]
        for phrase in ("목적, 성공 기준, 실행 범위", "하나씩", "답을 기다린다",
                       "대화 초안", "승인 전에는 대화 초안만 작성하고 실행하지 않는다", "승인된 범위",
                       "실제 반환", "미실행", "관측한", "가설", "변경 한 가지",
                       "같은 조건으로 재실행", "다른 사례", "회귀", "채택", "보류",
                       "종료", "현재 위치와 다음 행동 하나"):
            with self.subTest(phrase=phrase):
                self.assertIn(phrase, flow)
        self.assertIn("개념 확인이나 저장 명령은 실습의 선행 조건이 아니다", flow)


if __name__ == "__main__":
    unittest.main()
