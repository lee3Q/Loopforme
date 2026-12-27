"""참가자와 실행 구조를 정하고 확정한 설계서와 재실행 지시문을 돌려준다."""

import argparse
import json
import re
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
    "stop": ("실험 종료 조건", "목표에 도달하거나 정해 둔 시간이 다 되는 경우처럼, 언제 실험을 멈추시겠어요?"),
}


# 실행 구조 12개 항목과 별도로, 참가자가 직접 내린 결정을 보관한다.
DECISIONS = {
    "Judge": (("goal", "constraints"), "원하는 결과인지 무엇을 보고 어떻게 확인하시겠어요?"),
    "Edit": (("permission", "budget"), "한 곳만 손댄다면 어디까지 바꾸도록 허용하시겠어요?"),
    "Gate": (("adopt", "reject", "hold", "stop"), "기존 방식과 비교해서 무엇이 나아져야 이번 수정을 받아들이시겠어요?"),
}


def participant_choice(value):
    """형식과 명백한 위임만 검사한다. 실제 발언과 일치하는지는 코치가 대조한다."""
    if not known(value):
        return False
    text = re.sub(r"[\s.,!?~…]+", "", value).lower()
    text = re.sub(r"^(그냥|다|전부|모두|나머지[는도]?)", "", text)
    return known(text) and not re.fullmatch(
        r"(네|예|응|좋아(요)?|동의(합니다)?|확정(합니다)?|그대로|모르겠(어|어요|습니다)|"
        r"미정|아무거나|아까말한대로|ok|yes|[①②12](번)?(이요|요|으로|할게요)?|"
        r"(잘|아직|진짜)?(모르겠(어|어요|습니다)|몰라요|안떠올라요|생각이안나요)|"
        r"(힌트|보기|선택지|예시|도움)(를|가)?(좀)?(줘|주세요|보여줘|필요해요|부탁해요|부탁드려요)?|"
        r"같이생각해(줘|주세요)|"
        r"((ai|코치|너)(가|한테|에게)?|네가|니가)?"
        r"(다|전부|모두)?(알아서|마음대로|대신|직접|추천대로|제안대로)?"
        r"(정해|결정해|설계해|선택해|해|맡길게|알아서|하세요)(줘|주세요|요|줘요|줄래|줄래요)?)", text)


def valid_decisions(choices):
    return (isinstance(choices, dict) and not choices.keys() - DECISIONS.keys()
            and all(participant_choice(value) for value in choices.values()))


INVITATION = "떠오르는 게 없으면 ‘모르겠어요’라고 하셔도 돼요. 같이 두 가지 방법을 살펴볼게요."


def check_hint(hint, decisions):
    if not isinstance(hint, dict) or hint.keys() not in ({"node", "options"}, {"node", "options", "pick"}):
        raise ValueError("선택지 형식을 확인하세요.")
    node, options = hint["node"], hint["options"]
    missing = next((key for key in DECISIONS if key not in decisions), None)
    if not missing or node != missing:
        raise ValueError("아직 결정하지 않은 단계에만 힌트를 쓸 수 있습니다.")
    if (not isinstance(options, list) or len(options) != 2
            or not all(participant_choice(item) for item in options)
            or len({item.strip() for item in options}) != 2):
        raise ValueError("업무에 맞는 두 가지 다른 방법을 제시하세요.")
    if "pick" in hint and (type(hint["pick"]) is not int or hint["pick"] not in (1, 2)):
        raise ValueError("보기에 있는 번호를 골라 주세요.")


def show_hint(hint):
    if "pick" in hint:
        chosen = hint["options"][hint["pick"] - 1]
        return f"‘{chosen}’을 고르셨어요. 이번 업무에 이 방법을 쓸까요? 바꿔도 괜찮아요."
    first, second = hint["options"]
    return (f"① {first}\n② {second}\n어느 쪽이 더 편하세요? "
            "번호만 말해도 되고, 두 방법을 섞거나 다른 예를 요청해도 돼요.")


def render(base, revision, answers, decisions, assisted):
    lines = [f"실행 설계서 {revision} · 기준 v{base['version']}",
             "문제 · " + base["problem"], "이상적인 결과 · " + base["ideal"]]
    lines.extend(f"기준 {name} · {item['check']}" for name, item in base["rules"].items())
    lines.extend(f"{label} · {answers[key]}" for key, (label, _) in QUESTIONS.items())
    for node in DECISIONS:
        if node in decisions:
            origin = "AI 제안 · 참가자 채택" if node in assisted else "참가자가 정한"
            lines.append(f"{origin} {node} · {decisions[node]}")
    sheet = "\n".join(lines)
    prompt = f"""아래 합의로 업무를 한 바퀴 진행하세요. 새 입력은 참가자가 지정한 것만 사용하고
빠진 정보만 한 번에 하나씩 물으세요. 전체 세션 탐색, 발송, 업로드, 원본 변경과 자동 제출은 금지합니다.
{sheet}

새 실습이면 기존 대화를 써도 다섯 단계를 짧게 소개하세요. 과거 기록은 이번 실행의 증거로 쓰지 마세요.
Judge의 검사법, Edit의 허용 범위, Gate의 채택 조건은 참가자에게 하나씩 들으세요.
방법이 안 떠오르면 모른다고 해도 됩니다. 업무에 맞는 보기 두 개를 제시하고 고른 내용을 확인받으세요.
도움을 받아 정한 부분은 AI 제안과 참가자 채택을 구분해 적으세요.
1. 기준과 실행 구조를 다시 확인받은 뒤 연습 A를 기존 방식으로 실행하세요. 최종 사례 C는 참가자가 따로 보관합니다.
2. Trace 위치에서 실제 확인한 사건과 누락을 구분해 기록하세요. 원인 가설은 따로 두세요.
3. Judge 목표와 제약에 따라 각 기준의 증거를 제시하세요. 결과에 맞춰 기준을 낮추지 마세요.
이미 만족하면 참가자가 변경 없이 종료하거나 유지 비용 또는 개입 횟수를 비교하도록 하세요.
그대로 종료하면 기존 절차와 근거를 돌려주고 멈추세요.
4. 이번 관측과 가설에 따라 Edit 권한과 예산 안에서 참가자가 선택한 한 가지만 바꾸세요. 허용되지 않으면 수정하지 마세요.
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
    decisions = {}
    assisted = []
    hint = None
    legacy = False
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
        decisions = saved.get("decisions", {})
        # 이전 강의판에서 이미 확정한 기록은 그대로 읽되 새 수정에는 현행 절차를 적용한다.
        legacy = confirmed and "decisions" not in saved
        if not valid_decisions(decisions) or (
                confirmed and not legacy and decisions.keys() != DECISIONS.keys()):
            raise ValueError("참가자의 세 가지 설계 결정을 다시 확인하세요.")
        assisted = saved.get("assisted", [])
        hint = saved.get("hint")
        if (not isinstance(assisted, list) or any(not isinstance(k, str) or k not in decisions
                                                 for k in assisted)):
            raise ValueError("저장된 선택의 출처를 확인하세요.")
        if hint is not None:
            check_hint(hint, decisions)
            if confirmed:
                raise ValueError("확정본에 미결정 보기가 있습니다.")
        if saved["revision"] != revision or answers.keys() - QUESTIONS.keys() or not all(
                known(value) for value in answers.values()):
            raise ValueError("저장된 실행 설계를 확인하세요.")

    if not isinstance(data, dict):
        raise ValueError("실행 설계 입력을 확인하세요.")
    if data:
        if data.get("revision") != revision:
            raise ValueError("최신 기준과 실행 설계를 다시 확인하세요.")
        if data.keys() == {"revision", "hint"}:
            hint = data["hint"]
            check_hint(hint, decisions)
            if "pick" in hint or confirmed:
                raise ValueError("먼저 두 가지 보기를 제시하세요.")
        elif hint is not None:
            if data.keys() == {"revision", "pick"}:
                hint["pick"] = data["pick"]
                check_hint(hint, decisions)
            elif data.keys() == {"revision", "adopt_hint"} and type(data["adopt_hint"]) is bool:
                if data["adopt_hint"]:
                    if "pick" not in hint:
                        raise ValueError("먼저 제안 중 하나를 선택하세요.")
                    decisions[hint["node"]] = hint["options"][hint["pick"] - 1]
                    assisted.append(hint["node"])
                hint = None
            else:
                raise ValueError("열린 보기를 선택하거나 닫은 뒤 계속하세요.")
        elif data.keys() - {"revision"} in ({"answers"}, {"decisions"}, {"answers", "decisions"}):
            update = data.get("answers", {})
            choices = data.get("decisions", {})
            if not valid_decisions(choices) or not (update or choices):
                raise ValueError("위임이나 단순 동의로 대신할 수 없습니다. 참가자의 선택을 한 가지씩 확인하세요.")
            if (not isinstance(update, dict) or update.keys() - QUESTIONS.keys()
                    or not all(known(value) for value in update.values())
                    or any(not participant_choice(update[key]) for keys, _ in DECISIONS.values()
                           for key in keys if key in update)):
                raise ValueError("확인한 실행 설계 항목만 입력하세요.")
            assisted = [node for node in assisted
                        if node not in choices or choices[node] == decisions[node]]
            for node, (keys, _) in DECISIONS.items():
                if any(k in answers and k in update and answers[k] != update[k] for k in keys):
                    decisions.pop(node, None)
            decisions.update(choices)
            assisted = [node for node in assisted if node in decisions]
            legacy = False
            answers.update(update)
            confirmed = False
        elif (data.keys() == {"revision", "confirm"} and data["confirm"] is True
              and answers.keys() == QUESTIONS.keys() and decisions.keys() == DECISIONS.keys()
              and not confirmed):
            confirmed = True
        else:
            raise ValueError("모든 항목을 검토한 뒤 별도로 확정하세요.")
        revision = f"v{version}-{index + 1}"

    result = dict(revision=revision, answers=answers, confirmed=confirmed, can_execute=False)
    if not legacy:
        result["decisions"] = decisions
    if assisted:
        result["assisted"] = assisted
    if hint is not None:
        result.update(hint=hint, step=hint["node"], message=show_hint(hint))
        if data:
            write_new(path, result)
        return result
    for key, (_, question) in QUESTIONS.items():
        node = next((name for name, (keys, _) in DECISIONS.items() if key == keys[0]), None)
        if node and node not in decisions and not legacy:
            result.update(step=node, message=DECISIONS[node][1] + " " + INVITATION)
            break
        if key not in answers:
            result.update(step=key, message=question)
            break
    else:
        outputs = render(base, revision, answers, decisions, assisted)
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
