"""참가자와 실행 구조를 정하고 확정한 설계서와 재실행 지시문을 돌려준다."""

import argparse
import json
import sys
from pathlib import Path

if __package__:
    from .design import design, known, write_new
else:
    from design import design, known, write_new


QUESTIONS = {
    "target": ("Run 대상", "지정한 어떤 입력으로 무엇을 만들까요?"),
    "procedure": ("Run 기존 절차", "지금 쓰는 방식으로 어떻게 진행할까요?"),
    "location": ("Trace 수집 위치", "지정한 자료 어디에서 실행 증거를 모을까요?"),
    "events": ("Trace 확인 가능한 사건", "그곳에서 직접 확인할 수 있는 사건은 무엇인가요?"),
    "goal": ("Judge 개선 목표", "어떤 기준에서 무엇이 나아져야 하나요?"),
    "constraints": ("Judge 제약", "반드시 지키거나 피해야 할 것은 무엇인가요?"),
    "permission": ("Edit 변경 권한", "누가 어느 부분까지 바꿔도 되나요?"),
    "budget": ("Edit 예산", "수정에 쓸 수 있는 시간이나 분량의 한도는 얼마인가요?"),
    "adopt": ("Gate 채택", "어떤 증거가 있으면 변경을 채택할까요?"),
    "reject": ("Gate 기각", "어떤 경우에 변경을 기각할까요?"),
    "hold": ("Gate 보류", "근거 부족을 포함해 언제 보류할까요?"),
    "stop": ("Gate 종료", "어디에서 이번 반복을 끝낼까요?"),
}


def render(base, revision, answers):
    lines = [f"실행 설계서 {revision} · 기준 v{base['version']}",
             "문제 · " + base["problem"], "이상적인 결과 · " + base["ideal"]]
    lines.extend(f"기준 {name} · {item['check']}" for name, item in base["rules"].items())
    lines.extend(f"{label} · {answers[key]}" for key, (label, _) in QUESTIONS.items())
    sheet = "\n".join(lines)
    prompt = f"""아래 합의로 업무를 한 바퀴 진행하세요. 새 입력은 참가자가 지정한 것만 사용하고
빠진 정보만 한 번에 하나씩 물으세요. 전체 세션 탐색, 발송, 업로드, 원본 변경과 자동 제출은 금지합니다.
{sheet}

1. 기준과 실행 구조를 다시 확인받은 뒤 연습 A를 기존 방식으로 실행하세요. 최종 사례 C는 참가자가 따로 보관합니다.
2. Trace 위치에서 실제 확인한 사건과 누락을 구분해 기록하세요. 원인 가설은 따로 두세요.
3. Judge 목표와 제약에 따라 각 기준의 증거를 제시하세요. 결과에 맞춰 기준을 낮추지 마세요.
이미 만족하면 참가자가 변경 없이 종료하거나 유지 비용 또는 개입 횟수를 비교하도록 하세요.
그대로 종료하면 기존 절차와 근거를 돌려주고 멈추세요.
4. 이번 관측과 가설에 따라 Edit 권한과 예산 안에서 한 가지만 바꾸세요. 허용되지 않으면 수정하지 마세요.
5. Gate에서는 A와 다른 비교 B 하나에 기존 방식과 후보를 모두 적용해 비교하세요.
필수 위반은 기각합니다. B를 통과하고 후보가 고정된 뒤에만 C를 받아 시험하세요.
C를 보고 고치면 B를 다시 비교하고 새로운 C를 요구하세요. 미실행은 미실행으로 남기고 한 번의 성공은 잠정 채택입니다.
6. 근거가 부족하면 보류하세요. Gate 조건에 따라 참가자가 판단하도록 근거를 보여 주고
종료 조건에 이르면 즉시 멈추세요. 다음에 유지할 절차와 판단 근거를 돌려주세요."""
    return {"sheet": sheet, "prompt": prompt}


def loop(folder, data):
    base = design(folder, {})
    if not base["can_execute"]:
        return {"can_execute": False, "step": "design", "message": base["message"]}
    private = folder / "loop4me-private"
    version = base["version"]
    index = 0
    answers = {}
    confirmed = False
    while True:
        path = private / f"loop-v{version}-{index + 1}.json"
        if path.is_symlink():
            raise ValueError("실행 설계 파일 링크는 사용할 수 없습니다.")
        if not path.exists():
            break
        index += 1
    revision = f"v{version}-{index}"
    if index:
        latest = private / f"loop-{revision}.json"
        saved = json.loads(latest.read_text(encoding="utf-8"))
        answers = saved["answers"]
        confirmed = saved["confirmed"] is True
        if saved["revision"] != revision or answers.keys() - QUESTIONS.keys() or not all(
                known(value) for value in answers.values()):
            raise ValueError("저장된 실행 설계를 확인하세요.")

    if not isinstance(data, dict):
        raise ValueError("실행 설계 입력을 확인하세요.")
    if data:
        if data.get("revision") != revision:
            raise ValueError("최신 기준과 실행 설계를 다시 확인하세요.")
        if data.keys() == {"revision", "answers"}:
            update = data["answers"]
            if (not isinstance(update, dict) or not update or update.keys() - QUESTIONS.keys()
                    or not all(known(value) for value in update.values())):
                raise ValueError("확인한 실행 설계 항목만 입력하세요.")
            answers.update(update)
            confirmed = False
        elif (data.keys() == {"revision", "confirm"} and data["confirm"] is True
              and answers.keys() == QUESTIONS.keys() and not confirmed):
            confirmed = True
        else:
            raise ValueError("모든 항목을 검토한 뒤 별도로 확정하세요.")
        revision = f"v{version}-{index + 1}"

    result = dict(revision=revision, answers=answers, confirmed=confirmed, can_execute=False)
    for key, (_, question) in QUESTIONS.items():
        if key not in answers:
            result.update(step=key, message=question)
            break
    else:
        outputs = render(base, revision, answers)
        if confirmed:
            result.update(outputs, step="ready", can_execute=True,
                          message=outputs["sheet"] + "\n\n재실행 지시문\n" + outputs["prompt"])
        else:
            result.update(step="review", message=outputs["sheet"] +
                          "\n수정할 부분이 있나요, 아니면 이 실행 구조로 확정할까요?")
    if data:
        write_new(path, result)
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path)
    args = parser.parse_args()
    try:
        print(json.dumps(loop(args.folder, json.load(sys.stdin)), ensure_ascii=False))
    except (OSError, ValueError) as error:
        parser.error(str(error))
