# Loopforme · 내 업무로 실행 가능한 루프 만들기

끝내고 싶은 업무 한 건이나, 여러 번 같은 실수를 한 업무 스킬을 가져오세요. Loopforme가 평소 방식의 결과를 먼저 만들고, 여러분과 “언제 이 결과를 쓸 수 있는가?”를 정합니다. 그 기준으로 평가하고 고쳐서 다시 실행하는 **업무 패키지와 설계 이유를 적은 ADR 한 장**이 남습니다.

[참가자 안내](docs/quickstart.md) · [진행자 안내](docs/facilitator.md) · [루프 엔지니어링 발표자료 (PDF, 20장)](docs/presentation/loop-engineering.pdf)

## 시작

사용하는 도구에 **“https://github.com/lee3Q/Loopforme 의 main에서 Loopforme 스킬을 설치하거나 업데이트해 줘.”**라고 요청하세요. 새 대화를 여세요. Codex는 `$loopforme`, Claude Code는 `/loopforme`로 부릅니다. 같은 대화에서 다음처럼 덧붙이면 됩니다.

> 회의 메모에서 기한이 정해지지 않은 할 일이 자꾸 빠져. 내 업무로 루프를 만들어 보자.

처음에는 코치가 완성품의 모습과 대화로 선택하는 방법을 설명합니다. 업무 입력 한 건, 직접 고친 결과, 이전 세션에서 고른 대목 중 가진 것부터 시작하세요. “예시 먼저”, “추천대로”, “여기까지”라고 해도 됩니다.

## 설치 또는 업데이트

다른 업무 프로젝트에서도 호출하려면 사용하는 도구에 “https://github.com/lee3Q/Loopforme 의 Loopforme 스킬을 개인용으로 설치 또는 업데이트해 줘”라고 요청하세요. 설치를 맡은 에이전트는 최신 main을 받아 그 폴더에서 현재 클라이언트에 맞는 명령을 실행합니다. Python 3.9 이상을 사용합니다.

| 도구 | 설치 명령 | 새 대화에서 호출 |
|---|---|---|
| Codex | `python3 -B install.py codex --user` | `$loopforme` |
| Claude Code | `python3 -B install.py claude --user` | `/loopforme` |

기존 개인 설치 내용이 다르면 설치기가 백업 위치를 표시합니다. 설치 확인은 설치된 폴더의 `SKILL.md`와 `assets/loop/RUN.md`를 읽어 수행합니다. 프로젝트 진입점 확인은 같은 명령에서 `--user`를 생략합니다.

## 실습에서 직접 정할 세 가지

원문과 결과를 보며 꼭 필요한 검사 기준을 한 줄씩 채웁니다. 코치가 비어 있는 항목만 짧게 묻고, 최소 기준이 모이면 “이 정도면 충분할까요?”라고 묻습니다. 그다음 숫자·ID처럼 코드로 대조할 항목과 문맥을 읽어 판단할 항목을 고릅니다. 마지막으로 실패한 부분을 이번 출력에서 고칠지, 다음 실행의 지시나 규칙을 바꿀지 정합니다. 참가자가 사용·반려를 정한 결과를 고정해 실제 그레이더로 다시 채점합니다. [체크리스트 진행 예시](skills/loopforme/references/checklist.md)

## 한 바퀴가 도는 방식

문제 해결 루프에서는 Run이 일을 하고 Trace가 입력·후보·출력을 기록합니다. 참가자와 만든 필수 체크리스트에서 코드로 확인할 수 있는 칸은 바로 채웁니다. Gate가 이 기록만으로 결정할 수 있으면 추가 채점 없이 넘어갑니다. 뜻이나 어조를 읽어야 하는 칸은 Judge가 근거와 함께 채웁니다. Gate가 계속을 선택하면 Edit가 실패 근거를 사용해 다음 후보를 만들고 다시 Run합니다.

자기 개선 루프에서는 Edit에서 스킬 후보를 만들고, 기존 버전과 수정 후보의 첫 결과를 같은 입력과 기준으로 비교합니다. 이 Gate는 다음 업무에서 쓸 버전의 채택·기각을 결정합니다. 비교와 결정은 업무 폴더의 ADR에 남깁니다.

문제 해결 루프는 현재 결과가 필수 기준을 충족하면 완료합니다. 스킬 개선 루프는 수정한 지시나 함수를 다른 입력에서도 시험하고 채택 여부를 정합니다. 횟수 상한, 진동, 정체, 점수 하락에 의한 중단은 업무에 맞게 고릅니다.

## 실행해 보기

```sh
python3 -B skills/loopforme/assets/loop/loop.py start
```

회의 예제는 첫 회차에서 기한 없는 A2 조치를 빠뜨립니다. 기한 필터를 고친 두 번째 회차에서 A2가 ‘태오 / 미정’으로 돌아오고 세 가지 기준을 통과합니다. [실행 기록](skills/loopforme/assets/loop/sample-trace.json) · [예제 ADR](skills/loopforme/assets/loop/ADR.md)

코드형은 Python으로 끝까지 돕니다. [혼합형 예시](skills/loopforme/references/session_task.py)는 실행기가 요청한 생성·의미 판정·수정을 현재 Codex 또는 Claude Code 대화가 수행합니다. 만든 업무 폴더를 나중에 열어 “RUN.md대로 이 입력으로 다시 돌려줘”라고 하면 됩니다.

[공통 스킬](skills/loopforme/SKILL.md) · [추가 개선 실습](skills/loopforme/references/improve.md) · [설치와 실행 검증](docs/verification.md)
