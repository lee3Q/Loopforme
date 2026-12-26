"""합성 대화의 저장 경계: 실제 모델 대화 검증은 아니다."""
import tempfile
import unittest
from pathlib import Path

from skills.loopforme.handoff import takeaway


class StopSyntheticTest(unittest.TestCase):
    def test_stop_refusal_silence_and_resume(self):
        data = {
            'confirmed': False, 'status': '중단',
            'adr': dict(zip(('배경과 목표', '결정과 이유', '검토한 대안', '관측과 판정', '남은 질문'),
                            ('확정: 업무', '미정', '후보: 대안', '보류: 검사 미실행', '미정'))),
            'loop': dict(zip(('다음에 준비할 입력', 'Run · 실행', 'Trace · 기록', 'Judge · 평가',
                              'Edit · 수정', 'Gate · 채택 결정', '종료 조건', '다음에 이어갈 행동'),
                             ('확정: 입력', '미실행', '미정', '미정', '후보', '보류: 미실행', '미정', '확정: 입력 확인'))),
        }
        with tempfile.TemporaryDirectory() as temp:
            folder = Path(temp)
            lesson = folder / 'lesson-wait.txt'
            lesson.write_text('기존 대기 자료', encoding='utf-8')
            before = {p.name: p.read_bytes() for p in folder.iterdir()}
            events = ['사용자: 중단', '응답: Run 단계, 다음 입력 확인, 실행 미실행']
            # 중단 이후 사용자가 저장을 거절하고 다른 문서에는 응답하지 않는다.
            events += ['사용자: ADR 거절', '사용자: LOOP 미응답']
            self.assertEqual(before, {p.name: p.read_bytes() for p in folder.iterdir()})
            events += ['사용자: 재개', '응답: Run 단계, 다음 입력 확인; 실행 승인 필요']
            self.assertEqual(lesson.read_bytes(), before['lesson-wait.txt'])
            self.assertEqual(before, {p.name: p.read_bytes() for p in folder.iterdir()})
            # 재개 후 새 요청으로 미리보고 각 문서에 별도 승인을 받는다.
            events += ['사용자: ADR 미리보기 요청', '도구 요청: ADR 미리보기']
            preview = takeaway(folder, data, only='ADR.md')['preview']
            events += ['도구 반환: ADR 미리보기', '사용자: ADR 경로와 미리보기 전체 내용 생성 승인']
            self.assertEqual(before, {p.name: p.read_bytes() for p in folder.iterdir()})
            events += ['도구 요청: ADR 저장']
            takeaway(folder, dict(data, confirmed=True), only='ADR.md')
            events += ['도구 반환: ADR 저장', '사용자: LOOP 거절']
            self.assertEqual((folder / 'ADR.md').read_text(), preview['ADR.md'])
            self.assertFalse((folder / 'LOOP.md').exists())
            self.assertEqual(lesson.read_bytes(), before['lesson-wait.txt'])
            self.assertLess(events.index('사용자: ADR 경로와 미리보기 전체 내용 생성 승인'), events.index('도구 요청: ADR 저장'))
            self.assertFalse(any('도구' in e for e in events[:events.index('사용자: 재개')]))
            self.assertNotIn('도구 요청: 업무 실행', events)

    def test_conflicting_existing_documents_are_preserved(self):
        data = {
            'confirmed': True, 'status': '중단',
            'adr': dict.fromkeys(('배경과 목표', '결정과 이유', '검토한 대안', '관측과 판정', '남은 질문'), '미정'),
            'loop': dict.fromkeys(('다음에 준비할 입력', 'Run · 실행', 'Trace · 기록', 'Judge · 평가',
                                   'Edit · 수정', 'Gate · 채택 결정', '종료 조건', '다음에 이어갈 행동'), '미실행'),
        }
        with tempfile.TemporaryDirectory() as temp:
            folder = Path(temp)
            for name in ('ADR.md', 'LOOP.md', 'lesson-wait.txt'):
                (folder / name).write_text('보존할 기존 내용: ' + name, encoding='utf-8')
            before = {p.name: p.read_bytes() for p in folder.iterdir()}
            for name in ('ADR.md', 'LOOP.md'):
                with self.assertRaises(ValueError):
                    takeaway(folder, data, only=name)
                self.assertEqual(before, {p.name: p.read_bytes() for p in folder.iterdir()})


if __name__ == '__main__':
    unittest.main()
