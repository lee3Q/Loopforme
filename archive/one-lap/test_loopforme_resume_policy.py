from pathlib import Path
import unittest


class ResumePolicyTest(unittest.TestCase):
    def test_stop_consent_and_resume(self):
        skill = Path("skills/loopforme/SKILL.md").read_text()
        stop = skill.split("## 지금까지 정리하고 저장하기", 1)[1].split("### 완료 시 공유", 1)[0]
        for phrase in ("미정", "미실행", "중단을 실습 완료나 변경 채택으로 기록하지 않는다",
                       "각 문서의 명시적 쓰기 승인", "한 문서만 승인", "응답하지 않은 문서는 쓰지 않는다",
                       "기존 내용이 다르면 그대로 두고", "현재 단계와 다음 행동 하나",
                       "복습이나 대기 해제 없이 업무부터 재개", "자동 실행하지 않는다",
                       "과거 승인이나 판정을 새 회차의 승인으로 쓰지 않는다"):
            with self.subTest(phrase=phrase):
                self.assertIn(phrase, stop)
        for section in ("배경과 목표", "결정과 이유", "검토한 대안", "관측과 판정", "남은 질문",
                        "다음에 준비할 입력", "Run · 실행", "Trace · 기록", "Judge · 평가",
                        "Edit · 수정", "Gate · 채택 결정", "종료 조건", "다음에 이어갈 행동"):
            self.assertIn(section, stop)


if __name__ == "__main__":
    unittest.main()
