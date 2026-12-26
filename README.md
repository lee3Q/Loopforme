# Loop4Me · 내 일로 루프 한 바퀴

OOO Seed 1기에서 쓰는 90분 실습입니다. 지난주에 두 번 고쳐 준 일 하나를 가져오세요. 평소 방식으로 한 건을 처리하고 어디를 바꿀지, 내일도 그 방법을 쓸지 직접 결정합니다.

**[실습 시작 · 설치 문장과 실행 명령 복사](https://lee3q.github.io/ooo-seed-notes/start/)**　·　[터미널 한 줄 설치](https://lee3q.github.io/ooo-seed-notes/start/#terminal)　·　[진행자 안내](docs/facilitator.md)

## 처음이라면

**1.** 아래 문장을 평소 쓰는 Codex나 Claude Code 대화창에 붙여 넣으세요.

```text
https://github.com/lee3Q/Loopforme 에 있는 Loop4Me 스킬을 지금 쓰는 도구에 개인용으로 설치해 줘. 기존 설치는 덮어쓰지 말고, 설치를 확인한 뒤 새 대화에서 쓸 명령을 알려 줘.
```

**2.** 설치가 끝나면 **새 대화**에 사용하는 도구의 명령을 하나만 입력하세요.

| Codex | Claude Code |
|---|---|
| `$loopforme` | `/loopforme` |

이전 대화 발췌, 새 업무, 가상 예시 중 고를 수 있습니다. 이미 할 일이 있으면 이렇게 바로 적으세요.

> $loopforme 회의에서 제안만 한 걸 AI가 결정 사항으로 적어요. 지난주에도 제가 고쳤어요.

막히면 “방법 두 개만 보여 주세요”라고 하세요. 명령이 안 보이면 도구를 다시 여세요. 기존 설치와 충돌하면 지우지 말고 [참가자 ZIP](https://github.com/lee3Q/Loopforme/raw/refs/heads/main/dist/Loop4Me.zip)을 풀어 `README.md`, `skills`, `install.py`가 보이는 폴더를 여세요. [프로젝트로 여는 방법](docs/quickstart.md)을 따르거나 이 폴더의 새 대화에 아래 문장을 넣으세요.

> 지금 연 폴더의 skills/loopforme/SKILL.md를 읽고 그 현장판으로 실습을 시작해 줘. 질문은 한 번에 하나만 해 줘.

실명·고객 자료·비밀값을 가리세요. 업무 자료를 도구에 입력할 수 없을 때는 가상의 예를 씁니다. 코치는 실제 메일을 보내거나 개인 기록을 이 저장소에 올리지 않습니다.

## 기본 실습은 한 바퀴면 끝입니다

강의 전에 설치하고 첫 인사까지 확인하세요. 강의가 끝나면 같은 대화에 업무 한 줄을 입력하세요. 자료가 없으면 **③ 예시로 바로 해보기**를 고르세요.

> 회의록에서 제안과 결정을 구분하고 싶어요. 다음 회의 날짜는 꼭 남겨 주세요.

무엇을 개선하고 무엇을 지킬지 정하면 코치가 비교 방법을 제안합니다. 동의하면 같은 입력에서 한 곳만 바꿔 전후를 비교합니다. 기존 방식이 낫거나 판단을 보류해도 마칠 수 있습니다. 추가 검증이나 저장은 필수가 아닙니다.

**원하는 분만 심화 하나를 고르세요.** ① 과정 검사로 빠뜨린 단계를 찾거나 ② 후보 비교로 다른 방식의 장점을 살피거나 ③ 재사용으로 새 사례에 규칙 한 줄을 적용해 볼 수 있습니다. 업무 절차 전체를 검증하려면 별도로 요청하세요.

## 멈추거나 이어갈 때

“여기까지 하자”라고 말하세요. 저장은 선택입니다. 결정과 이유는 `ADR.md`, 다음에 할 일은 `LOOP.md`로 미리 보고, 개인 폴더와 내용을 확인한 뒤 원하는 파일만 승인하세요. 새 대화에서 실제 저장한 경로를 지정하면 이어갈 수 있습니다.

> $loopforme 실습결과/ADR.md와 실습결과/LOOP.md를 읽고 다음에 할 일 하나만 알려 줘.

[결과 한 장](https://github.com/lee3Q/Loopforme/raw/refs/heads/main/docs/공유-한장.html)을 받아 두 번 클릭하면 브라우저에서 직접 쓸 수 있습니다. 수업이 끝나면 **내 기록 저장**을 누르세요. [Markdown 양식](docs/공유-한장.md)과 [종이 기록지](docs/종이-기록지.pdf)도 있습니다.

## 저장소로 시작하거나 개인 설치하기

이미 복제했다면 저장소 루트에서 위와 똑같이 시작합니다. 이 폴더에서는 `$loop4me`와 `/loop4me`도 쓸 수 있습니다. Python 3.10 이상을 권장합니다. Python을 쓸 수 없으면 대화와 기록지로 진행하고 검사하지 못한 항목을 표시합니다. Ouroboros 설치는 필요 없습니다.

```sh
git clone https://github.com/lee3Q/Loopforme.git
cd Loopforme
```

위 폴더에서 사용할 도구의 명령 한 줄만 실행하면 어느 폴더에서나 쓸 수 있습니다. 이미 AI가 설치했다면 이 단계는 건너뛰세요.

| 도구 | 개인 설치 | 이후 새 대화에서 호출 |
|---|---|---|
| Codex | `python3 -B install.py codex --user` | `$loopforme` |
| Claude Code | `python3 -B install.py claude --user` | `/loopforme` |

설치할 때는 [skills/loopforme](skills/loopforme) 전체를 사용합니다. `.agents`와 `.claude`는 이 프로젝트에서만 쓰는 연결 파일입니다. 기존 설치와 내용이 다르면 중단하고, 기존 파일을 보존한 채 위의 폴더 열기 방식으로 진행하세요.

## 진행자와 개발자

[설치 문장과 명령 복사](https://lee3q.github.io/ooo-seed-notes/start/) · [90분 진행 순서](docs/facilitator.md) · [메일 예시](docs/scenario.md) · [실습 코치](skills/loopforme/SKILL.md) · [실행과 판정 규칙](skills/loopforme/FIELD.md)

저장소 루트에서 아래 명령으로 공지 예시를 실행합니다. 링크를 전부 지웠을 때 기존 모집 공지에서 무슨 일이 생기는지 먼저 확인하세요. 합성 입력만 쓰며 발송하지 않습니다.

```sh
python3 -B skills/loopforme/field.py --demo
```

## 합성 사례로 판정 확인하기

[현장판 검증과 재현 방법](docs/verification.md) · [이전 버전 실행 기록](evidence/tests.txt)

저장소 루트에서 `python3 -B -m unittest test_loop4me_scenarios -v`로 아래 여섯 사례를 재현합니다.
전체 검사는 `python3 -B -m unittest discover`로 실행합니다.

| 합성 사례 | 예상 판정 | 로컬 실행에서 확인한 결과 |
|---|---|---|
| 기록 있음 · 발표 원고 윤문 | 발췌 확인 후 준비, 보호 문단 변경 시 기각 | confirm → prepare. 작성 과정에 관한 단정을 고쳤지만 보호 문단 변경으로 기각 |
| 기록 없음 · 신규 PDF 조사 | 업무 선택 후 기준과 실행 구조를 확인해야 실행 가능 | task → prepare. 두 확인을 마친 뒤 ‘3쪽 · 응답률 82%’를 A로 저장 |
| 기존 결과 만족 · 반복 코드 리뷰 | 기존 유지 | 빈 목록 오류 지적에 만족해 후보 없이 기존 유지로 종료 |
| 업무 이메일 · 누락 감소와 새 약속 | 필수 조건 위반으로 기각 | 화요일 기한을 복원했지만 입력에 없는 ‘오늘 발송하겠습니다.’를 추가해 기각, 기존안 선택 |
| 업무 이메일 · 최종 사례 부족 | 보류 | 동일 B 비교 통과 후 C 미실행, 채택본 없음 |
| 업무 이메일 · 정상 채택 | 별도 C 통과 후 잠정 채택 | B의 계약서 검토와 C의 예산 승인 모두 통과, 기한 칸을 추가한 양식 잠정 채택 |

macOS arm64, Python 3.12.16에서 Python 분기와 검사, 임시 폴더 저장 및 게이트 재조회를 실행했습니다.
참가자 답변과 AI 출력은 합성한 모의 자료입니다. PDF는 지정 발췌문만 사용했고 이메일 검사는
이 예시의 발송 약속 표현만 검사합니다. 표의 판정은 자동 테스트로 대조했습니다.
위 모의 시험과 별도로 Codex 실제 호출, 독립 세션 채점과 [실제 PDF 추출](examples/survey/README.md)을 시험했습니다. Claude Code 대화와 강의 현장, 다른 OS는 미검증입니다.

## 선택 제출

공개 저장소입니다. 실제 업무 자료를 올리지 마세요. [Issue 양식](.github/ISSUE_TEMPLATE/workshop.md)이나 [PR 양식](.github/pull_request_template.md)에 합성 예시만 직접 작성합니다. 공유본 자동 검사는 일부 형식만 거르므로 게시 전 반드시 본인이 확인하세요. 코치는 제출하지 않습니다.
