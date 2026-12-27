# 실행기와 배포본 확인

저장소 루트에서 다음을 실행한다.

```sh
python3 -B -m unittest discover -v
```

참가자가 설치하는 배포본은 공개 저장소의 main이다. 실습에서 찾은 개선은 최신 main의 공통 스킬에 반영하고, 테스트와 사례 재실행을 거쳐 게시한다. 게시 뒤 원격 main의 커밋을 확인한다. 별도로 건네는 ZIP과 개인 설치본도 같은 버전에서 갱신한다. 설치 테스트는 두 클라이언트의 프로젝트 진입점을 확인하고, 공통 스킬을 임시 개인 폴더에 설치해 회의 예제를 실행한다. 모델 응답 형식·대기·재개·중복 제출과 종료 분기는 고정 입력으로 재현한다.

[코드형 trace](../skills/loopforme/assets/loop/sample-trace.json)는 Python에서 실행한 결과이고 [혼합형 trace](../skills/loopforme/references/session-trace.json)는 현재 Codex 세션이 역할을 수행한 결과다. Claude Code용 설치 경로는 격리된 폴더에서 검증한다. 실습 진행 대화는 현장 참가자와 별도로 확인할 수 있다.
