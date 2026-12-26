"""기존 방식으로 실행하기 전에 참가자가 검토한 기준 버전을 확인한다."""

import argparse
import json
import os
import sys
from pathlib import Path
from tempfile import NamedTemporaryFile

if __package__:
    from .lesson import pending
    from .criteria import known
else:
    from lesson import pending
    from criteria import known

ORIGINS = ("기존 피드백", "AI 추가 제안", "참가자")


def present(state):
    ready = state["confirmed"]
    lines = [f"기준 v{state['version']}", "현재 문제 · " + state["problem"],
             "이상적인 결과 · " + state["ideal"]]
    for origin in ORIGINS:
        lines.append(f"[{origin}]")
        entries = []
        for name, item in state["rules"].items():
            if item["origin"] == origin:
                quote = f" (근거 “{item['quote']}”)" if "quote" in item else ""
                edit = " (참가자 수정)" if item.get("edited") else ""
                entries.append(f"- {name} · {item['check']}{quote}{edit}")
        lines.extend(entries or ["없음"])
    if not ready:
        lines.append("수정하거나 삭제할 항목이 있나요, 아니면 이 기준으로 확정할까요?"
                     if state["rules"] else "어떤 기준을 추가할까요?")
    return {**state, "can_execute": ready, "message": "\n".join(lines)}


def candidate(data):
    rules = data.get("rules", {})
    feedback = data.get("feedback", "")
    if not isinstance(rules, dict) or not isinstance(feedback, str):
        raise ValueError("기준과 피드백 형식을 확인하세요.")
    extracted = False
    for name, item in rules.items():
        if not known(name) or not isinstance(item, dict) or not known(item.get("check")):
            raise ValueError("기준 이름과 확인할 내용을 적으세요.")
        if item.get("origin") not in ORIGINS:
            raise ValueError("기준의 출처를 확인하세요.")
        fields = {"origin", "check"}
        if item["origin"] == ORIGINS[0]:
            fields.add("quote")
            if not known(item.get("quote")) or item["quote"] not in feedback:
                raise ValueError("선택한 피드백에서 근거를 그대로 인용하세요.")
            extracted = True
        if item.keys() != fields:
            raise ValueError("기준별 출처 항목을 확인하세요.")
    if feedback.strip() and not extracted:
        raise ValueError("제공한 피드백에서 기준을 추출하세요.")
    return dict(problem=data["problem"], ideal=data["ideal"], rules=rules)


def design(folder, data):
    if not isinstance(data, dict):
        raise ValueError("설계 입력을 확인하세요.")
    private = folder / "loop4me-private"
    if private.is_symlink() or (private.exists() and private.stat().st_mode & 0o077):
        raise ValueError("본인만 접근 가능한 비공개 폴더를 사용하세요.")
    node = pending(folder)
    if node:
        return dict(can_execute=False, step="lesson", message=f"{node}에서 막힌 부분부터 다시 볼게요.")
    version = 0
    while True:
        path = private / f"design-v{version + 1}.json"
        if path.is_symlink():
            raise ValueError("설계 파일 링크는 사용할 수 없습니다.")
        if not path.exists():
            break
        version += 1
    if not version:
        if data.keys() - {"problem", "ideal", "feedback", "rules"}:
            raise ValueError("설계 초안을 먼저 검토하세요.")
        for key, question in (("problem", "지금 결과에서 어떤 점이 아쉬운가요?"),
                              ("ideal", "어떤 결과가 나오면 만족하시겠어요?")):
            if not known(data.get(key)):
                return dict(can_execute=False, step=key, message=question)
        state = candidate(data)
    else:
        latest = private / f"design-v{version}.json"
        state = json.loads(latest.read_text(encoding="utf-8"))
        if state["version"] != version or state["confirmed"] is not False:
            raise ValueError("저장된 초안을 확인하세요.")
        approval = private / f"confirmed-v{version}.json"
        if approval.is_symlink():
            raise ValueError("확정 파일 링크는 사용할 수 없습니다.")
        if approval.exists():
            if json.loads(approval.read_text(encoding="utf-8")) != dict(state, confirmed=True):
                raise ValueError("확정한 기준과 초안이 다릅니다.")
            state["confirmed"] = True
        if not data:
            return present(state)
        if type(data.get("version")) is not int or data["version"] != version:
            raise ValueError("현재 버전을 다시 검토하세요.")
        rules = state["rules"]
        if data.keys() == {"version", "confirm"} and data["confirm"] is True and rules:
            if state["confirmed"]:
                return present(state)
            state["confirmed"] = True
            write_new(approval, state)
            return present(state)
        if data.keys() != {"version", "field", "value"}:
            raise ValueError("수정 또는 확정을 한 번에 하나씩 요청하세요.")
        field, value = data["field"], data["value"]
        if field in ("problem", "ideal") and known(value):
            state[field] = value
        elif isinstance(field, dict) and field.keys() == {"rule"} and known(field["rule"]):
            name = field["rule"]
            if value is None and name in rules:
                del rules[name]
            elif known(value):
                item = rules.setdefault(name, {"origin": "참가자"})
                if "check" in item:
                    item["edited"] = True
                item["check"] = value
            else:
                raise ValueError("수정하거나 삭제할 기준을 확인하세요.")
        else:
            raise ValueError("수정할 항목을 확인하세요.")

    state.update(version=version + 1, confirmed=False)
    private.mkdir(mode=0o700, parents=True, exist_ok=True)
    write_new(path, state)
    return present(state)


def write_new(path, state):
    with NamedTemporaryFile(mode="w", encoding="utf-8", dir=path.parent) as temp:
        json.dump(state, temp, ensure_ascii=False, indent=2)
        temp.flush()
        os.link(temp.name, path)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path)
    args = parser.parse_args()
    try:
        print(json.dumps(design(args.folder, json.load(sys.stdin)), ensure_ascii=False))
    except (OSError, ValueError) as error:
        parser.error(str(error))
