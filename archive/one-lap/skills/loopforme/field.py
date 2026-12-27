"""현장용 판정. 입력 JSON은 코치가 실제 실행 후 구성한다. --demo는 합성 공지만 생성한다."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import sys

if __package__:
    from .check_text import inspect_text
    from .build_checks import validate
    from .criteria import known
else:
    from check_text import inspect_text
    from build_checks import validate
    from criteria import known


def require(ok, reason):
    if not ok:
        raise ValueError(reason)


def key(value):
    return hashlib.sha256(json.dumps(value, ensure_ascii=False, sort_keys=True,
                                     separators=(",", ":")).encode()).hexdigest()


def plan(data):
    mode = data.get("mode")
    require(mode in ("case", "system", "simple", "keep"), "판정 범위가 필요합니다.")
    require(data.get("confirmed") is True and known(data.get("version")), "참가자가 확정한 기준 버전이 필요합니다.")
    rules = data.get("rules")
    require(isinstance(rules, dict) and rules, "검사할 기준이 필요합니다.")
    for name, rule in rules.items():
        require(known(name) and isinstance(rule, dict) and rule.get("role") in ("개선", "금지", "유지"), "기준 이름과 역할을 확인하세요.")
        kinds = set(rule) & {"test", "tests", "evaluator", "expected"}
        require(len(kinds) == 1, "기준별로 test, tests, expected, evaluator 중 하나를 지정하세요.")
        if "expected" in rule:
            require(rule["expected"] in ("equals", "contains", "excludes", "paragraph"), "입력별 검사 방식을 확인하세요.")
            require(not rule.get("independent"), "독립 세션이 필요하면 별도 평가자를 지정하세요.")
        elif "evaluator" in rule:
            require(rule["evaluator"] in ("사람", "LLM", "별도 코드"), "평가자를 확인하세요.")
            require(type(rule.get("independent", False)) is bool, "독립 세션 여부를 확인하세요.")
        else:
            require(not rule.get("independent"), "이 검사기로 독립 평가를 대체할 수 없습니다.")
            tests = {"all": rule["test"]} if "test" in rule else rule["tests"]
            require(isinstance(tests, dict) and tests, "검사할 규칙이 필요합니다.")
            for spec in tests.values():
                validate(dict(confirmed=True, version=data["version"], rules={name: spec}))
    if mode in ("case", "system"):
        require(any(r["role"] == "개선" for r in rules.values()), "개선할 항목이 필요합니다.")
        require(known(data.get("change")), "한 가지 변경을 확인하세요.")
    else:
        require(not data.get("change"), "현재 방식으로 끝낼 때는 수정안을 만들지 않습니다.")
    require(data.get("tie", "기존 유지") in ("기존 유지", "보류"), "동점 처리를 정하세요.")
    return key({n: data.get(n) for n in ("version", "mode", "rules", "change", "tie")})


def score(case, item, name, rule, session, expected):
    # 저장한 결과에 대한 계산과 사람·모델·외부 검사기의 진술을 구분한다.
    if "evaluator" not in rule:
        if "expected" in rule:
            value = expected.get(name)
            if not isinstance(value, str) or not value.strip():
                return None
            spec = {"op": rule["expected"], "value": value}
        else:
            spec = rule.get("test") or rule["tests"].get(case)
        if not spec:
            return None
        return {"source": "본문 직접 검사", **inspect_text(item["result"], {name: spec})[name]}
    review = item.get("reviews", {}).get(name, {})
    if not isinstance(review, dict) or type(review.get("passed")) is not bool or not known(review.get("evidence")):
        return None
    if rule.get("independent") and not (known(session) and known(review.get("session"))
                                        and session.strip() != review["session"].strip()):
        return None
    return dict(source=rule["evaluator"] + " 판단 기록", passed=review["passed"], evidence=review["evidence"])


def evaluate(data):
    tag = plan(data)
    if "plan_id" in data:
        require(data["plan_id"] == tag, "사전 기준 또는 변경이 달라졌습니다. 다시 확정하고 양쪽을 재실행하세요.")
    mode, rules, runs = data["mode"], data["rules"], data.get("runs", {})
    paired = mode in ("case", "system")
    cases = ("A", "B", "R", "C") if mode == "system" else ("A",)
    require(isinstance(runs, dict) and not set(runs) - set(cases), "실행할 사례 범위를 확인하세요.")
    report = {"plan_id": tag, "scores": {}, "missing": [], "failed": [], "tied": []}
    seen = set()
    for case in cases:
        run = runs.get(case, {})
        if not isinstance(run, dict) or not known(run.get("input")):
            report["missing"].append(case + " 입력 또는 실행")
            continue
        identity = " ".join(run["input"].split())
        if identity in seen:
            report["missing"].append(case + " 별도 입력 필요")
            continue
        seen.add(identity)
        sides = ("before", "after") if paired and case != "C" else (("after",) if paired else ("before",))
        require(not ({"before", "after"}.intersection(run) - set(sides)), "선택한 범위에 없는 실행이 포함됐습니다.")
        scores = report["scores"][case] = {}
        for side in sides:
            item = run.get(side, {})
            if not isinstance(item, dict) or item.get("executed") is not True or not isinstance(item.get("result"), str) or not item["result"].strip() or item["result"].strip() in ("미확인", "미실행"):
                report["missing"].append(f"{case}/{side} 실제 결과")
                continue
            if "input" in item and item["input"] != run["input"]:
                report["missing"].append(f"{case}/{side} 다른 입력")
                continue
            rows = scores[side] = {}
            for name, rule in rules.items():
                row = score(case, item, name, rule, data.get("session"), run.get("expected", {}))
                label = f"{case}/{side}/{name}"
                if row is None:
                    report["missing"].append(label)
                    continue
                rows[name] = row
                if not row["passed"]:
                    if case == "R" and side == "before":
                        report["missing"].append(f"{label} 기존 성공 사례 필요")
                    elif side == "after" and (case in ("C", "R") or rule["role"] != "개선"):
                        report["failed"].append(label)
                    elif not paired:
                        report["failed"].append(label)
        if paired and case in ("A", "B"):
            for name, rule in rules.items():
                if rule["role"] != "개선" or not all(name in scores.get(s, {}) for s in sides):
                    continue
                before, after = [scores[s][name]["passed"] for s in sides]
                if before and not after:
                    report["failed"].append(f"{case}/{name} 악화")
                elif before == after:
                    report["tied"].append(f"{case}/{name}")
    if report["failed"]:
        decision, reason = ("기각", "필수 조건 위반 또는 악화") if paired else ("보류", "현재 결과가 기준에 미달")
    elif report["missing"]:
        decision, reason = "보류", "미실행 또는 증거 부족"
    elif report["tied"]:
        decision, reason = data.get("tie", "기존 유지"), "개선 기준 동점"
    elif paired and not data.get("plan_id"):
        decision, reason = "보류", "사전에 확인한 기준 번호가 필요합니다."
    else:
        decision, reason = {
            "case": ("이번 결과 채택", "같은 입력에서 개선하고 필수 조건을 충족"),
            "system": ("잠정 채택", "이번 범위에서 재실행·비교·회귀·새 사례 통과"),
            "simple": ("단순 처리", "한 건 확인, 별도 루프 없음"),
            "keep": ("기존 유지", "현재 기준 충족, 변경 없음"),
        }[mode]
    return dict(report, decision=decision, reason=reason)


def demo(strategy):
    """공지 생성 로직을 실제로 두 번 실행한다. 원문이나 외부 발송은 쓰지 않는다."""
    cases = {"A": ("신청 완료", "3층"), "B": ("신청 완료", "5층"),
             "R": ("신규 모집", "2층"), "C": ("신청 완료", "1층")}
    suffix = " · [참가 신청]"
    def notice(person, place, how):
        add = how == "항상" or (how == "수신자 확인" and person == "신규 모집")
        return f"장소는 {place}입니다." + (suffix if add else "")

    data = {"mode": "system", "version": "공지-1", "confirmed": True, "change": strategy,
            "rules": {
                "신청 대상에게만 링크": {"role": "개선", "expected": "equals"},
                "장소 유지": {"role": "유지", "expected": "contains"}},
            "runs": {}}
    data["plan_id"] = plan(data)
    for case, (person, place) in cases.items():
        if case == "C":
            interim = evaluate(data)
            if interim["failed"] or interim["tied"] or interim["missing"] != ["C 입력 또는 실행"]:
                break
        row = data["runs"][case] = {"input": f"{person} / {place}"}
        row["expected"] = {"장소 유지": f"장소는 {place}입니다.",
                           "신청 대상에게만 링크": f"장소는 {place}입니다." + (suffix if case == "R" else "")}
        for side, how in (("before", "항상"), ("after", strategy)):
            if case == "C" and side == "before":
                continue
            row[side] = {"executed":True, "result":notice(person, place, how)}
    return {"구분": "합성 입력에 공지 코드를 실제 실행, 발송 없음", "변경": strategy,
            "실행":data["runs"], "검사": evaluate(data)}


def archive(path, value, approved):
    require(approved is True, "파일 저장 승인이 필요합니다.")
    raw = (json.dumps(value, ensure_ascii=False, indent=2) + "\n").encode()
    require(not path.parent.is_symlink() and path.parent.is_dir(), "실제 저장 폴더가 필요합니다.")
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    with os.fdopen(fd, "wb") as f:
        f.write(raw)
    require(path.read_bytes() == raw, "저장된 기록을 대조할 수 없습니다.")


def present(out):
    print("신청 링크, 다음 공지에도 지울까요?  |  합성 자료 · 실제 코드 실행 · 발송 없음")
    for example in out:
        print("\n" + ("① 모든 공지에서 링크 삭제" if example["변경"] == "항상 삭제" else "② 수신자를 확인해서 링크 결정"))
        for case, row in example["실행"].items():
            label = {"A":"처음", "B":"비교", "R":"회귀", "C":"새 사례"}[case]
            def value(side):
                return "신청 링크 있음" if "[참가 신청]" in row[side]["result"] else "신청 링크 없음"
            pair = (value("before") + " → " if "before" in row else "") + value("after")
            print(f'  {label}   {row["input"]}   {pair}')
        if "C" not in example["실행"]:
            print("  새 사례   미실행")
        report = example["검사"]
        print("  판정   " + report["decision"] + " · " +
              ("기존 모집에서 신청 링크 누락" if report["failed"] else "신청 대상과 장소를 네 사례에서 확인"))
    print("\n이 사례에서 확인한 건 링크와 장소뿐입니다. 실제 배포 여부는 별개입니다.")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--demo", action="store_true")
    mode.add_argument("--plan", action="store_true")
    mode.add_argument("--replay", type=Path)
    parser.add_argument("--detail", action="store_true")
    parser.add_argument("--save", type=Path)
    parser.add_argument("--approved", action="store_true")
    args = parser.parse_args()
    try:
        if args.demo:
            out = [demo(strategy) for strategy in ("항상 삭제", "수신자 확인")]
        elif args.replay:
            require(not args.replay.is_symlink(), "실제 파일을 지정하세요.")
            saved = json.loads(args.replay.read_text(encoding="utf-8"))
            result = evaluate(saved["data"])
            out = {"기록 재채점": result, "저장 판정과 일치": result == saved["report"]}
        else:
            data = json.load(sys.stdin)
            out = {"plan_id": plan(data)} if args.plan else {"data": data, "report": evaluate(data)}
        if args.save is not None:
            require(not any((args.demo, args.plan, args.replay)), "최종 비교 기록만 저장할 수 있습니다.")
            archive(args.save, out, args.approved)
        if args.demo and not args.detail:
            present(out)
        else:
            print(json.dumps(out, ensure_ascii=False, indent=2))
    except (ValueError, TypeError, KeyError, AttributeError, OSError) as e:
        parser.error(f"보류 · {e}")


if __name__ == "__main__":
    main()
