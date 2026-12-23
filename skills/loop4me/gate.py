"""연습 A 이후 동일 B 비교와 별도 C 시험을 순서대로 기록한다."""

import argparse
import json
from difflib import unified_diff
import re
import sys
from pathlib import Path

if __package__:
    from .check_text import inspect_text
    from .criteria import IDENTITY, absolute, assess, known, validate, mandatory_failures
    from .agreement import agreement, matching_plan, ready
    from .design import write_new
    from .edit import apply_change
    from .loop import loop
    from .progress import progress
else:
    from check_text import inspect_text
    from criteria import IDENTITY, absolute, assess, known, validate, mandatory_failures
    from agreement import agreement, matching_plan, ready
    from design import write_new
    from edit import apply_change
    from loop import loop
    from progress import progress


def read(path):
    if path.is_symlink():
        raise ValueError("기록 링크를 사용할 수 없습니다.")
    return json.loads(path.read_text(encoding="utf-8"))


def trace(private, name):
    if not isinstance(name, str) or not re.fullmatch(r"[0-9a-f]{32}\.json", name):
        raise ValueError("실행 기록 파일명을 확인하세요.")
    run = read(private / name)
    if run.get("executed") is not True or not known(run.get("input")):
        raise ValueError("실제 실행과 지정한 입력이 필요합니다.")
    return run


def judge(plan, data, final):
    results, session = data["results"], data.get("session")
    failed = mandatory_failures(plan, results, session)
    if failed:
        return {"decision": "기각", "reason": "필수 조건 위반", "items": failed}
    if not final:
        return assess(plan, results, session)
    report = absolute(plan, results, "after", session)
    if "scores" not in report:
        return report
    failed = [k for k, v in report["scores"].items() if not v["passed"]]
    if failed:
        return {"decision": "기각", "reason": "최종 조건 미달", "items": failed}
    return {"decision": "잠정 채택", "reason": "별도 사례 한 번 통과"}


def difference(before, after):
    return list(unified_diff(before.splitlines(True), after.splitlines(True),
                             fromfile="before", tofile="after", lineterm=""))


def evaluation(data, runs, state):
    # 파일 내용과 평가자의 진술은 직접 실행을 관측한 증명이 아니다.
    automatic = {"lengths": {side: len(run["result"]) for side, run in runs.items()}}
    if "before" in runs:
        automatic["result_diff"] = difference(runs["before"]["result"], runs["after"]["result"])
    rules = state["plan"]["rules"]
    tests = {name: rule["test"] for name, rule in rules.items() if "test" in rule}
    origin = "자기 보고"
    if tests:
        supplied = data["results"]
        if not isinstance(supplied, dict):
            raise ValueError("수동 결과는 항목별로, 전부 자동이면 빈 객체를 지정하세요.")
        automatic["checks"] = {side: inspect_text(run["result"], tests)
                               for side, run in runs.items()}
        combined = supplied.copy()
        for name in tests:
            row = {k: rules[name][k] for k in IDENTITY}
            row.update({side: checks[name] for side, checks in automatic["checks"].items()})
            combined[name] = row
        origin = "자동 검사" if len(tests) == len(rules) else "자동 검사와 자기 보고"
        data = dict(data, results=combined, submitted_results=supplied)
    return dict(data, criteria_version=state["criteria_version"],
                reported_runs=runs, automatic=automatic,
                results_origin=origin, report=judge(state["plan"], data, data["action"] == "C"))


def restart(state):
    for key in ("final_input", "comparison", "final"):
        state.pop(key, None)
    state["round"] += 1
    state.update(B="미실행", C="미실행", decision="보류", next="B",
                 reason="새 회차 B 재비교와 새 최종 사례 필요")


def gate(folder, data):
    stage = progress(folder)["completed"]
    private = folder / "loop4me-private"
    if stage < 4 or private.stat().st_mode & 0o077 or not isinstance(data, dict):
        raise ValueError("수정 확정 후 비공개 폴더에서 진행하세요.")
    index = 1
    state = {"B": "미실행", "C": "미실행", "decision": "보류", "next": "lock"}
    while True:
        path = private / f"gate-{index}.json"
        if path.is_symlink():
            raise ValueError("게이트 링크를 사용할 수 없습니다.")
        if not path.exists():
            break
        state = read(path)
        index += 1
    revision = ready(folder)
    action = data.get("action")
    changed = "plan" in state and revision != state.get("revision")
    if changed and action != "replan":
        if data:
            raise ValueError("설계가 바뀌어 새 평가가 필요합니다.")
        return dict(next="replan", decision="보류", revision=revision)
    if not data:
        return state
    if (action == "skip" and stage <= 6 and state["next"] in ("B", "open", "C")
            and set(data) == {"action"}):
        state.update(next="정리", decision="보류", reason="비교 또는 최종 시험 미실행")
    elif action == "revise" and "final_input" in state and stage <= 6:
        if set(data) != {"action", "change", "confirmed"} or data["confirmed"] is not True:
            raise ValueError("새 단일 변경을 확인하세요.")
        state["candidate"] = apply_change(state["original"], data["change"])
        state["change"] = data["change"]
        restart(state)
    elif action == "replan" and "plan" in state and stage <= 6:
        if set(data) != {"action", "plan"} or validate(data["plan"]):
            raise ValueError("참가자가 새로 확정한 전체 기준표가 필요합니다.")
        matching_plan(folder, data["plan"])
        if not changed and data["plan"] == state["plan"]:
            raise ValueError("변경된 기준이 없습니다.")
        state.update(plan=data["plan"], revision=revision,
                     criteria_version=state.get("criteria_version", 1) + 1)
        restart(state)
    elif action != state["next"] or stage > 6:
        raise ValueError("현재 게이트 순서를 확인하세요.")
    elif action == "lock":
        if stage != 4 or set(data) != {"action", "plan", "input"}:
            raise ValueError("사전 기준과 B 입력만 지정하세요.")
        problem = validate(data["plan"])
        if problem:
            raise ValueError(problem)
        if data["plan"] != agreement(folder):
            raise ValueError("수정 전에 합의한 평가표만 사용할 수 있습니다.")
        edit = read(private / "edit.json")
        practice = trace(private, edit["record"])
        if practice.get("revision") != revision:
            raise ValueError("연습 기록이 현재 설계와 다릅니다.")
        a = practice["input"].strip()
        if not known(data["input"]) or data["input"].strip() == a:
            raise ValueError("연습 A와 다른 비교 B를 정하세요.")
        state.update(A=edit["record"], original=edit["original"], candidate=edit["candidate"],
                     reported_practice=practice, quote=edit["quote"], change=edit["change"],
                     revision=revision, criteria_version=1,
                     plan=data["plan"], comparison_input=data["input"], round=1,
                     used=[a, data["input"].strip()], next="B")
    elif action == "open":
        if stage < 5 or set(data) != {"action", "input"} or not known(data["input"]):
            raise ValueError("비교 후 참가자가 별도 보관한 C를 받으세요.")
        if data["input"].strip() in state["used"]:
            raise ValueError("이미 사용한 사례입니다. 새 최종 사례가 필요합니다.")
        state["used"].append(data["input"].strip())
        state.update(final_input=data["input"], next="C")
    elif action in ("B", "C"):
        final = action == "C"
        sides = ("after",) if final else ("before", "after")
        version = data.get("criteria_version", 1)
        if type(version) is not int or version != state["criteria_version"]:
            raise ValueError("현재 기준 버전으로 다시 평가하세요.")
        if (set(data) - {"session", "criteria_version"} != {"action", "results", *sides}
                or (final and stage < 5)):
            raise ValueError("실행 기록과 평가 결과를 확인하세요.")
        key = "final" if final else "comparison"
        runs = {}
        for side in sides:
            run = trace(private, data[side])
            runs[side] = run
            suffix = f"/{state['round']}/{action}/{side}"
            if (run.get("revision") != revision or run["input"] != state[key + "_input"] or not known(run.get("result"))
                    or not known(run.get("version")) or not run["version"].endswith(suffix)):
                raise ValueError("지정 입력, 절차 버전과 실행 결과를 확인하세요.")
        state[key] = evaluation(data, runs, state)
        report = state[key]["report"]
        state[action] = "실행"
        if report["decision"] == "조건 충족":
            state.update(next="open", decision="보류", reason="B 통과, C 미실행")
        else:
            state.update(next="정리", decision=report["decision"], reason=report["reason"])
    else:
        raise ValueError("판정 기록을 확인하세요.")
    selected = None
    if state["decision"] == "잠정 채택":
        selected = "candidate"
    elif state["decision"] in ("기존 유지", "기각"):
        selected = "original"
    state["adopted"] = state.get(selected)
    state["selected"] = selected
    write_new(path, state)
    return state


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path)
    args = parser.parse_args()
    try:
        print(json.dumps(gate(args.folder, json.load(sys.stdin)), ensure_ascii=False))
    except (ValueError, OSError) as error:
        parser.error(str(error))
