# Loopforme · 내 업무 한 건으로 시작하기

**실습 참가자는 아래 주소를 Codex나 Claude Code에 보내 설치하거나 업데이트합니다.**

~~~text
https://github.com/lee3Q/Loopforme
~~~

설치 여부를 물으면 개인용으로 설치를 선택하세요. 이미 설치했다면 같은 주소와 함께 “Loopforme를 최신 버전으로 업데이트해 주세요.”라고 보내세요. **새 대화**에서 Codex는 `$loopforme`, Claude Code는 `/loopforme`를 입력하세요. ‘① 지난 대화로 시작하기’가 첫 항목이고 ③은 가상 지원사업 공고입니다.

### 설치를 맡은 AI 도구

1. 저장소 주소만 받았다면 실습용 개인 설치 경로를 안내합니다. 사용자가 설치 또는 업데이트를 요청한 경우 현재 사용하는 클라이언트 한 곳에만 설치합니다.
2. 최신 `main`을 새 임시 폴더에 복제한 뒤 그 폴더에서 Codex는 `python3 -B install.py codex --user`, Claude Code는 `python3 -B install.py claude --user`를 실행합니다. 기존 설치는 설치기가 백업합니다.
3. 다른 업무 폴더에서 설치기가 알려 준 절대 경로의 `intake.py`에 빈 JSON 객체 `{}`를 표준 입력으로 보냅니다. 세 가지 시작 방법을 확인하고 새 대화용 명령을 안내합니다. 실제 사용자 기록은 열지 않습니다.

## 폴더에서 바로 시작하기

**[최신 실습 ZIP 받기](https://raw.githubusercontent.com/lee3Q/Loopforme/main/dist/Loopforme.zip)** · [참가자 안내](docs/quickstart.md) · [진행자 안내](docs/facilitator.md)

압축을 풀고 **시작.html**을 열면 필요한 문장을 복사할 수 있습니다. 이미 저장소를 복제했다면 루트 폴더에서 그대로 시작하세요.

1. `skills`와 `install.py`가 보이는 폴더를 Codex나 Claude Code에서 여세요. 개인 설치 없이 시작할 수 있습니다.
2. 새 대화에서 Codex는 `$loopforme`, Claude Code는 `/loopforme`를 입력하세요.
3. 첫 화면이 열리면 같은 대화에 **지난 대화로 시작할게요.** 라고 보내세요. 필요한 부분만 직접 고르고 민감한 내용은 가려 주세요. 기록이 없어도 하는 일이 있으면 ② 내 업무로 시작하기, 실습할 일을 정하지 못했으면 ③ 예시로 바로 해보기를 고르세요.

명령이 없거나 겹치거나 예전 화면이 보이면 위 폴더에서 새 대화를 열고 아래 문장을 보내세요.

> 이 폴더의 skills/loopforme/SKILL.md를 읽고 Loopforme 실습을 시작해 주세요.

코치가 기록부터 확인하고, 개선할 점과 지킬 점을 하나씩 제안합니다. 판단 기준에 동의하면 한 곳만 바꿔 같은 입력으로 다시 실행합니다. 전후 근거와 채택·기각·보류 이유, 다음에 쓸 한 줄을 확인하면 마칩니다. 과정 검사, 후보 비교, 재사용은 원하는 경우에만 이어갑니다.

### 필요한 순간에만 요청하기

- 업무를 알려 준 뒤 계획을 보려면 **“내 체크리스트와 루프를 한 장으로 보여줘.”**라고 하세요. 아직 비교하지 않습니다.
- 제안을 확인하고 기준에 동의하면 **“네, 그 기준으로 한 번 비교해 주세요.”**라고 하세요.
- 끝난 뒤 새 업무에도 쓰려면 **“다음 업무에 붙여 쓸 문구도 주세요.”**라고 하세요. 지시와 두 기준이 남습니다. ‘재사용 전 확인 필요’라는 표시가 있으면 먼저 지시를 점검하세요.

## 개인용으로 설치하거나 업데이트할 때

시작 페이지에서 저장소 주소 `https://github.com/lee3Q/Loopforme`를 복사해 개인 설치를 요청한 경우, 현재 도구에 해당하는 명령만 사용합니다. 최신 `main`을 새 폴더에 복제하고 그 폴더에서 실행합니다. ZIP을 받은 경우에는 압축을 푼 폴더에서 바로 실행합니다. Python 3.10 이상이 필요하며 Windows에서는 `py -3`도 쓸 수 있습니다.

| 도구 | 개인용 명령 | 기본 설치 폴더 | 새 대화 |
|---|---|---|---|
| Codex | `python3 -B install.py codex --user` | `~/.codex/skills/loopforme` | `$loopforme` |
| Claude Code | `python3 -B install.py claude --user` | `~/.claude/skills/loopforme` | `/loopforme` |

설치기는 `CODEX_HOME`과 `CLAUDE_CONFIG_DIR`이 설정된 경우 해당 경로 아래의 `skills/loopforme`를 사용합니다. 기존 설치본이 다르거나 명령이 겹치면 기존 폴더 전체를 `loopforme-backups`에 옮기고 백업 위치를 표시합니다. 동일 버전은 그대로 둡니다. `--user`를 생략하면 프로젝트 진입점과 파일만 확인합니다.

설치를 맡은 도구는 다른 업무 폴더에서 설치기가 표시한 절대 경로의 `intake.py`에 빈 JSON 객체 `{}`를 표준 입력으로 보냅니다. ① 지난 대화로 시작하기, ② 내 업무로 시작하기, ③ 예시로 바로 해보기를 확인한 뒤 새 대화용 명령을 알려 주세요. 실제 사용자 대화나 자료는 설치 확인에 쓰지 않습니다.

## 개발용 확인

기본 실습의 공통 진입점은 [SKILL.md](skills/loopforme/SKILL.md)입니다. [실습 절차](skills/loopforme/PRACTICE.md)와 [가상 공고](skills/loopforme/sample.json)를 함께 배포합니다. `.agents`와 `.claude`의 진입 파일은 프로젝트 공통 문서를 읽습니다.

아래 명령은 순서대로 가상 사례의 제안 확인, 합성 자료로 한 바퀴 실행, 배포 파일 대조, 전체 테스트입니다.

```sh
python3 -B skills/loopforme/lap.py --sample
python3 -B skills/loopforme/lap.py --sample --agree
python3 -B package_workshop.py --check
python3 -B -m unittest discover
```

배포본은 `python3 -B package_workshop.py --build`로 만듭니다. 개인 대화와 업무 자료, 실습 결과를 저장소에 올리지 마세요.
