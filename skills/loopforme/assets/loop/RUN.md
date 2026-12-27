# 이 루프 돌리기

프로젝트를 열고 다음처럼 요청하세요.

> 이 폴더의 RUN.md를 따라 input.json으로 루프를 실행해 줘. 끝나면 실제 결과와 멈춘 이유를 보여줘.

예제는 Python 3.9 이상과 로컬 폴더를 사용한다. 기본 회의 예제는 표준 라이브러리만으로 동작한다. 다른 입력은 파일명만 바꿔서 전달한다. Windows에서 Python 실행 명령이 `py -3`이면 아래의 `python3` 자리에 쓴다.

## 실행을 맡은 에이전트에게

1. 이 파일이 있는 폴더에서 `python3 loop.py start input.json`을 실행한다. 출력의 run_id를 기억한다. start는 매번 새 기록을 만든다.
2. 출력에 `session_job`이 있으면 **현재 대화의 모델이 그 역할을 수행한다**. instruction이 요구하는 형태로 material을 처리하고, JSON 응답만 `runs/<run_id>/reply-<ticket>.json`에 저장한다. 숫자로 시작하는 파일명은 실행기 상태 기록에 사용한다. 판정은 요청에 포함된 기준과 증거로 수행하고 실제 결과를 확인한다.
3. `python3 loop.py submit <run_id> <ticket> runs/<run_id>/reply-<ticket>.json`을 실행한다. 새 session_job이 나오면 그 역할을 계속 처리한다. 참가자는 각 단계에서 JSON이나 티켓을 복사하지 않아도 된다. 형식 오류면 status로 현재 요청을 확인하고 응답을 고친다. 이미 소비된 티켓이면 최신 상태에서 이어간다.
4. finished면 trace 경로의 JSON을 읽는다. 마지막 회차의 실제 output과 항목별 근거를 보여주고 reason을 설명한다. 미완료인 경우 최고 점수 회차와 남은 실패도 표시한다. 점수가 동률이면 실행기는 먼저 채점한 회차를 가리킨다.
5. 새 대화에서 `python3 loop.py status <run_id>`로 확인하고 `python3 loop.py resume <run_id>`로 대기 작업을 이어간다. 이제 그만하겠다면 `python3 loop.py stop <run_id>`로 종료한다. 단순 일시정지는 run_id를 보존한다. stop으로 닫은 실행을 다시 시도할 때는 새 start를 사용한다.

## 그레이더 시험하기

`python3 loop.py assess 원문.json 후보출력.json`으로 고정한 후보를 한 번만 평가한다. 두 파일에는 실제 입력과 Run이 반환하는 형태의 산출물을 각각 담는다. 참가자가 정한 기대 판정은 별도로 보관한다. 모델 요청이 나오면 위의 submit 절차를 따른다. 종료 출력의 checks와 all_required_pass를 기대와 비교한다. reason이 assessed이면 채점을 마쳤다는 뜻이다.

## 출력 읽기

| reason | 의미 |
|---|---|
| accepted | 모든 필수 기준을 통과했다. |
| round_limit | 허용 회차를 소진했다. 남은 실패를 사람이 확인한다. |
| oscillation | 서로 다른 항목별 판정 두 가지가 네 번에 걸쳐 번갈아 나왔다. |
| stalled | 설정한 회차 동안 이전 최고점을 갱신하지 못했다. |
| score_drop | 점수 하락 시 중단하도록 설정했고 직전보다 통과 수가 줄었다. |
| user_stop | 참가자가 종료를 선택했다. 채점 전이면 최고 회차가 비어 있을 수 있다. |

기본 예제는 회의 입력의 notes에 id, kind, text, owner, due가 있는 형태를 받는다. kind가 action이면 조치다. 출력은 조치별 ID·내용·담당자·기한이다. 같은 입력에 대한 새 실행과, 중단된 요청을 이어가는 resume를 구분해서 사용한다.
