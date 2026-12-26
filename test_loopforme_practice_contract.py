from pathlib import Path
import unittest


class PracticeContractTest(unittest.TestCase):
    def test_write_and_remote_consent_boundaries(self):
        skill = (Path(__file__).parent / 'skills/loopforme/SKILL.md').read_text(encoding='utf-8')
        policy = skill.split('## 모든 쓰기와 원격 공개의 승인 경계', 1)[1].split('## 실습 설계와 개선', 1)[0]
        for requirement in ('설계 승인은 대화 내 실행만 허용', '새 파일과 기존 파일 모두',
                            '정확한 경로, 쓸 내용 전체, 작업 종류', '명시적 동의',
                            '미응답이나 거부', '내용이 충돌하면 보존',
                            '경로·내용·작업 종류가 바뀌면 다시 승인',
                            '파일 쓰기 동의와 별개', '서비스, 정확한 대상, 전송 내용 전체, 공유 범위',
                            '어느 하나라도 바뀌면 다시 승인', '미응답이나 거부 시 전송하지 않는다'):
            self.assertIn(requirement, policy)

    def test_stop_handoff_and_resume(self):
        skill = (Path(__file__).parent / 'skills/loopforme/SKILL.md').read_text(encoding='utf-8')
        for requirement in ('즉시 추가 실행을 멈추고 현재 단계, 다음 한 행동, 미실행 사항',
                            '각 항목에 미정·후보·확정·보류', '해당하면 미실행도 표시',
                            '각 문서의 명시적 쓰기 승인', '거절하거나 응답하지 않은 문서는 쓰지 않는다',
                            '복습이나 대기 해제 없이 업무부터 재개', '자동 실행하지 않는다',
                            '과거 승인이나 판정을 새 회차의 승인으로 쓰지 않는다'):
            self.assertIn(requirement, skill)
        self.assertNotIn('먼저 그 대기를 푼다', skill)

    def test_design_and_evidence_boundaries(self):
        skill = (Path(__file__).parent / 'skills/loopforme/SKILL.md').read_text(encoding='utf-8')
        policy = skill.split('## 실습 설계와 개선: 대화 우선 규칙', 1)[1].split('## 채팅에서 시작하기', 1)[0]
        for requirement in ('하나씩 묻고 답을 기다린다', '각각 확정', '별도로 참가자에게 설계 승인',
                            '대화 초안만 작성하고 실행하지 않는다', '요청한 도구와 실제 반환',
                            '사실과 원인에 대한 가설', '재실행, 다른 사례, 회귀 확인 각각에 실행 여부',
                            '결과 확인 여부, 결과와 근거', '통과로 취급하지 않는다',
                            '채택', '보류', '종료'):
            self.assertIn(requirement, policy)


if __name__ == '__main__':
    unittest.main()
