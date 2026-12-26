"""기존 실행에서 확인한 근거와 참가자가 선택한 단일 수정안을 보관한다."""

import argparse
import json
import math
import re
import sys
from copy import deepcopy
from pathlib import Path

if __package__:
    from .lesson import pending
    from .criteria import known
    from .design import write_new
    from .progress import progress
else:
    from lesson import pending
    from criteria import known
    from design import write_new
    from progress import progress

TARGETS = ("지시문", "양식", "자료 제공 방식", "도구", "스킬")


def apply_change(original, change):
    """항목 하나를 추가·제거하거나 그 항목에서 연속된 일부만 덜어낸다."""
    if not isinstance(original, dict) or not original or not any(original.values()) or original.keys() - set(TARGETS):
        raise ValueError("기존 절차의 분류를 확인하세요.")
    for items in original.values():
        if not isinstance(items, list) or not all(known(item) for item in items):
            raise ValueError("기존 절차를 항목별 문자열 배열로 구분하세요.")
    if not isinstance(change, dict) or change.keys() != {"target", "action", "item"}:
        raise ValueError("한 가지 수정만 지정하세요.")
    target, action, item = change["target"], change["action"], change["item"]
    if target not in TARGETS or not known(item) or len(item.splitlines()) != 1:
        raise ValueError("수정 대상과 한 항목을 확인하세요.")
    candidate = deepcopy(original)
    items = candidate.setdefault(target, [])
    if action == "추가" and item.strip() not in [line.strip() for line in items]:
        items.append(item)
    elif action == "제거" and items.count(item) == 1:
        items.remove(item)
    elif action == "축소" and sum(line.count(item) for line in items) == 1:
        index = next(i for i, line in enumerate(items) if item in line)
        reduced = items[index].replace(item, "", 1).strip()
        if not known(reduced):
            raise ValueError("항목 전체를 없앨 때는 제거를 선택하세요.")
        items[index] = reduced
    else:
        raise ValueError("중복 없이 한 곳만 바뀌도록 작업과 항목을 확인하세요.")
    return candidate


def edit(folder, data):
    if pending(folder):
        raise ValueError("이해 확인을 먼저 마치세요.")
    stage = progress(folder)["completed"]
    if not isinstance(data, dict) or data.get("confirmed") is not True:
        raise ValueError("참가자의 선택을 확인하세요.")
    mode = data.get("mode")
    fields = {"mode", "confirmed", "record", "quote"}
    if mode == "기존 유지":
        if "original" not in data:
            raise ValueError("다음 실행을 위해 기존 절차가 필요합니다.")
        fields.add("original")
        original = data["original"]
        if (not isinstance(original, dict) or not original or original.keys() - set(TARGETS)
                or not all(isinstance(items, list) and items and all(map(known, items))
                           for items in original.values())):
            raise ValueError("유지할 기존 절차를 확인하세요.")
        if stage not in (2, 3) or data.keys() != fields:
            raise ValueError("기존 실행 후 수정 없이 종료할 때만 선택하세요.")
    elif mode in ("품질 개선", "유지 비용", "개입 횟수"):
        if stage != 3 or data.keys() != fields | {"original", "change", "hypothesis"}:
            raise ValueError("사전 합의 후 기존 절차, 가설과 수정 하나를 지정하세요.")
        if not known(data["hypothesis"]):
            raise ValueError("관측과 별도로 원인 가설이 필요합니다.")
    else:
        raise ValueError("참가자가 선택한 목표를 확인하세요.")

    private = folder / "loop4me-private"
    name = data["record"]
    if not isinstance(name, str) or not re.fullmatch(r"[0-9a-f]{32}\.json", name):
        raise ValueError("지정한 실행 기록 파일명을 확인하세요.")
    source = private / name
    if private.is_symlink() or private.stat().st_mode & 0o077 or source.is_symlink():
        raise ValueError("비공개 실행 기록을 확인하세요.")
    trace = json.loads(source.read_text(encoding="utf-8"))
    observations = [trace.get("result"), trace.get("user_edit")]
    if isinstance(trace.get("tools"), list):
        for tool in trace["tools"]:
            observations.extend([tool["returned_scope"], tool["error"]])
    quote = data["quote"]
    if trace.get("executed") is not True or not known(quote) or not any(
        known(value) and quote in value for value in observations
    ):
        raise ValueError("이번 실행의 결과, 사용자 수정 또는 도구 관측에서 근거를 인용하세요.")
    if __package__:
        from .agreement import agreement, ready
    else:
        from agreement import agreement, ready
    if trace.get("revision") != ready(folder):
        raise ValueError("최신 설계로 연습 A를 다시 실행하세요.")
    if mode != "기존 유지":
        agreement(folder)
    decision = dict(data)
    if mode == "기존 유지" and "original" in data:
        decision.update(adopted=data["original"], reported_practice=trace,
                        decision=mode, results_origin="자기 보고")
    if mode != "기존 유지":
        decision["candidate"] = apply_change(data["original"], data["change"])
    write_new(private / "edit.json", decision)
    return decision


def compare(folder, measurements):
    """동일한 단위로 관측한 두 값을 대조한다. 채택 판정은 별도로 한다."""
    if progress(folder)["completed"] < 4:
        raise ValueError("수정 후 두 실행을 측정하세요.")
    decision = folder / "loop4me-private" / "edit.json"
    mode = json.loads(decision.read_text(encoding="utf-8"))["mode"]
    if mode not in ("유지 비용", "개입 횟수"):
        raise ValueError("비용이나 횟수를 선택한 실습에서만 비교하세요.")
    if not isinstance(measurements, dict) or measurements.keys() - {"before", "after", "unit"}:
        raise ValueError("측정값과 공통 단위를 확인하세요.")
    unit = measurements.get("unit")
    if not known(unit) or (mode == "개입 횟수" and unit != "회"):
        raise ValueError("사전 합의한 단위를 확인하세요.")
    before, after = measurements.get("before"), measurements.get("after")
    for value in (before, after):
        if value is None:
            return {"mode": mode, "status": "보류", "reason": "측정 누락"}
        if type(value) is not int and not (
            mode == "유지 비용" and type(value) is float and math.isfinite(value)
        ):
            raise ValueError("비용은 수치, 개입 횟수는 정수로 입력하세요.")
        if value < 0:
            raise ValueError("음수 측정값은 사용할 수 없습니다.")
    return dict(measurements, mode=mode, delta=after - before)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path)
    parser.add_argument("--compare", action="store_true")
    args = parser.parse_args()
    operation = compare if args.compare else edit
    try:
        print(json.dumps(operation(args.folder, json.load(sys.stdin)), ensure_ascii=False))
    except (ValueError, OSError) as error:
        parser.error(str(error))
