"""실습 스킬의 쓰기 및 공개 승인 경계를 확인한다."""
import unittest
from pathlib import Path


class WriteConsentPolicyTest(unittest.TestCase):
    def test_write_and_remote_consent_boundaries(self):
        skill = (Path(__file__).parent / "skills/loopforme/SKILL.md").read_text()
        policy = skill.split("## 모든 쓰기와 원격 공개의 승인 경계", 1)[1].split("## 채팅에서 시작하기", 1)[0]
        for requirement in (
            "새 파일과 기존 파일", "정확한 경로", "쓸 내용 전체",
            "작업 종류(생성·수정·덮어쓰기)", "명시적 동의",
            "미응답이나 거부", "내용이 충돌하면 보존",
            "경로·내용·작업 종류가 바뀌면 다시 승인",
            "서비스, 정확한 대상, 전송 내용 전체, 공유 범위",
            "어느 하나라도 바뀌면 다시 승인", "전송하지 않는다",
        ):
            with self.subTest(requirement=requirement):
                self.assertIn(requirement, policy)


if __name__ == "__main__":
    unittest.main()
