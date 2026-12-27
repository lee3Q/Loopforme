# 실행기와 배포본 확인

저장소 루트에서 다음을 실행한다.

```sh
python3 -B package_workshop.py --build
python3 -B package_workshop.py --check
python3 -B -m unittest discover -v
```

배포본은 두 클라이언트의 프로젝트 진입점, 설치기, 시작 화면, 공통 스킬과 명시된 예제 파일로 구성된다. 테스트는 압축을 푼 프로젝트를 임시 개인 폴더에 설치하고 회의 예제를 실행한다. 모델 응답 형식·대기·재개·중복 제출과 종료 분기는 고정 입력으로 재현한다.

[코드형 trace](../skills/loopforme/assets/loop/sample-trace.json)는 Python에서 실행한 결과이고 [혼합형 trace](../skills/loopforme/references/session-trace.json)는 현재 Codex 세션이 역할을 수행한 결과다. Claude Code용 설치 경로는 격리된 폴더에서 검증한다. 실습 진행 대화는 현장 참가자와 별도로 확인할 수 있다.
