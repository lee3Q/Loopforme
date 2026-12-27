"""Loopforme. 한 건의 실제 전후 결과를 같은 기준으로 대조한다. 기본 동작에는 쓰기나 통신이 없다."""
import argparse
import hashlib
import json
import re
import sys
from pathlib import Path

if __package__:
    from .check_text import inspect_text
    from .build_checks import validate
else:
    from check_text import inspect_text
    from build_checks import validate

ROLES = ("개선", "유지")
PLAN_FIELDS = ("request", "input", "base", "prior", "rules")
GATE = "고치려던 문제가 해결되고 원래 잘한 부분도 남으면 채택합니다. 개선이 없거나 지킬 걸 놓치면 기각합니다. 판단 근거가 부족하면 보류합니다."
ASK = "이 기준으로 지시 한 곳만 바꿔 같은 자료로 한 번 비교할까요? 바꾸고 싶은 기준만 말씀하셔도 돼요."
SCOPED = "각 사업에 해당하는 제외 조건만 회사 정보와 대조해 줘."
BROAD = "한 사업의 제외 조건에 해당하면 모든 사업을 추천에서 빼 줘."
NO_DATA = {"", "없음", "미정", "미실행", "미확인", "확인 불가", "모름", "자료 부족", "unknown", "null", "none", "n/a"}
OK, FAIL, UNKNOWN = "통과", "미통과", "미확인"


def usable(x):
    return isinstance(x, str) and x.strip().casefold() not in NO_DATA


def has_review(value, evaluator):
    """형식상 유효하고 실제 판정이 적힌 경우만 쓴다. 증거의 진위는 대화와 대조한다."""
    if not isinstance(value, dict) or value.get("by") != evaluator or type(value.get("pass")) is not bool:
        return False
    if evaluator == "사람" and value.get("confirmed") is not True:
        return False
    if "confirmed" in value and value["confirmed"] is not True:
        return False
    note = value.get("evidence")
    if not usable(note) or value.get("status", "완료") != "완료":
        return False
    # 미결 상태를 짧게 적은 문구는 근거가 아니다. 본문 인용과 구분한다.
    note = re.sub(r"[.。!?\s]+$", "", note.strip())
    return not re.fullmatch(r"(?:담당자|책임자|매장장님?|사람|사용자|검토자)?\s*(?:의\s*)?"
                            r"(?:아직\s*)?(?:확인|검토|승인|응답|회신|평가)\s*"
                            r"(?:대기(?:\s*중)?|예정|미완료|불가|전|필요|못\s*함|중)", note)


def check(ok, message):
    if not ok:
        raise ValueError(message)


def label(data):
    raw = json.dumps(data, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()[:24]


def validate_rules(rules):
    check(isinstance(rules, dict) and set(rules) == set(ROLES), "개선과 유지 기준이 각각 하나씩 필요합니다.")
    for role in ROLES:
        row = rules[role]
        check(isinstance(row, dict) and set(row) == {"what", "basis", "how"}, f"{role} 항목과 근거, 검사 방법을 확인하세요.")
        check(usable(row["what"]) and usable(row["basis"]), f"{role} 항목과 대조 근거가 필요합니다.")
        how = row["how"]
        if isinstance(how, dict):
            validate({"confirmed": True, "version": "lap", "rules": {role: how}})
        else:
            check(how in ("코치", "사람", "별도 코드"), f"{role} 평가자를 확인하세요.")
    check(rules["개선"]["what"].strip() != rules["유지"]["what"].strip(), "서로 다른 두 가지 기준이 필요합니다.")


def plan(data):
    """동의 전에 두 기준과 Gate만 제안한다. 답을 진단하거나 실행·판정하지 않는다."""
    check(isinstance(data, dict) and set(data) == set(PLAN_FIELDS),
          "제안에는 원래 요청, 공통 입력, 기존 지시, 이전 답 또는 null, 개선·유지 기준만 넣으세요.")
    for key, message in (("request", "원래 요청"), ("input", "전후에 쓸 입력"), ("base", "기존 작업 지시")):
        check(usable(data.get(key)), message + "가 필요합니다.")
    check(data["prior"] is None or
          (isinstance(data["prior"], str) and data["prior"].strip()),
          "확인된 이전 답이 없으면 prior를 null로 두고 같은 입력으로 두 번 실행하세요.")
    validate_rules(data["rules"])
    summary = []
    for role in ROLES:
        r = data["rules"][role]
        summary.append(f"{role} · {r['what'].strip()}\n확인 · {r['basis'].strip()}")
    summary.extend(("채택 조건 · " + GATE, ASK))
    return {"plan_id": label({"약속": data, "Gate": GATE}),
            "제안": "\n\n".join(summary),
            "기준 출처": "이번 실행" if data["prior"] is None else "기존 기록"}


def work_input(data, edit=None):
    """원래 작업을 별도 대화에서 재현할 때 전달할 최소 범위. 답, 평가, 피드백은 제외한다."""
    task = {k: data[k] for k in ("request", "input", "base")}
    if isinstance(edit, dict):
        check(set(edit) == {"from", "to"}, "교체할 한 곳의 기존 문구와 새 문구만 넣으세요.")
        start, new = edit["from"], edit["to"]
        check(all(usable(part) and len(part.splitlines()) == 1 and part == part.strip()
                  for part in (start, new)) and start != new,
              "바꿀 기존 문구와 다른 수정 문구가 각각 한 줄씩 필요합니다.")
        check(start not in data["request"], "원래 요청은 고정합니다. 별도 지시가 없으면 원래 요청을 두고 조건 한 줄만 추가하세요.")
        check(data["base"].find(start) != -1 and data["base"].find(start) == data["base"].rfind(start),
              "기존 지시에서 정확히 한 곳만 가리키는 문구를 선택하세요.")
        task["base"] = data["base"].replace(start, new, 1)
    elif edit is not None:
        check(usable(edit) and len(edit.strip().splitlines()) == 1 and edit.strip() not in data["base"],
              "기존 지시에 더할 수정 한 줄이 필요합니다.")
        task["edit"] = edit.strip()
    return task


DRAFT_FIELDS = ("id", "request", "input", "base", "edit")


def draft(data):
    """수정 결과를 만들기 전에 바꿀 한 곳을 확인한다. 결과와 평가는 받지 않는다."""
    check(isinstance(data, dict) and set(data) == set(DRAFT_FIELDS),
          "id, request, input, base, edit만 넣으세요. 수정 결과는 아직 만들지 않습니다.")
    check(isinstance(data["id"], str) and re.fullmatch(r"[0-9a-f]{24}", data["id"]),
          "기존 결과를 먼저 평가하고 받은 id가 필요합니다.")
    check(all(usable(data[k]) for k in ("request", "input", "base")), "같은 요청과 입력, 기존 지시가 필요합니다.")
    check(data["edit"] is not None, "시험할 수정 한 곳을 정하세요.")
    task = work_input(data, data["edit"])
    if "edit" in task:
        task["base"] = task["base"].rstrip() + " " + task.pop("edit")
    return {"draft_id":label(data), "업무":task,
            "상태":"수정 지시 준비 완료. 이 자료로 업무를 실제로 다시 한 뒤 두 결과를 비교하세요."}


# 자유 서술 전체를 해석하지 않는다. 원문·근거·결과에 같은 이름과 단위가
# 붙은 단순 개수가 한 번씩 나올 때만 낡은 통과 근거를 의심한다.
_COUNT = re.compile(
    r"(?:(?<![가-힣a-zA-Z0-9])([가-힣a-zA-Z][가-힣a-zA-Z0-9]{0,31}?)"
    r"(?:은|는)?[ \t*:|·(]*|^\s*)([0-9]{1,3}(?:,[0-9]{3})+|[0-9]+)[ \t]*"
    r"(묶음|박스|상자|세트|마리|자루|켤레|봉|개|권|명|건|팩|병|장|대|통|매|부|포|회|캔|원)"
    r"(?:이|가|은|는|을|를|만|도|과|와|으로|로|이다|입니다)?(?![가-힣a-zA-Z0-9%])")
_DERIVED = re.compile(
    r"최소|최대|최저|최고|이상|이하|미만|초과|이내|한도|상한|하한|범위|대략|약\s*\d|"
    r"합계|합산|소계|총계|계산|집계|환산|차감|더한|더해|뺀|나머지|[+=×÷~→]|\d\s*[-/]\s*\d")
_NEGATIVE = re.compile(r"취소|제외|품절|생략|누락|삭제|빼|빠[졌진지]|아닌|아니|아님|대신|없|않|[미불]포함|배제")


def _simple_counts(text):
    counts = {}
    # 서로 다른 품목의 제외 조건이 앞선 긍정문까지 무효화하지 않게 구분한다.
    for part in re.split(r"[\n;。!?]|[.,](?![0-9])|(?:있|남|남기|포함하|유지하|유지했)고\s", text):
        if not re.search(r"[0-9]", part):
            continue
        skip = _NEGATIVE.search(part) or _DERIVED.search(part)
        for match in _COUNT.finditer(part):
            name, number, unit = match.groups()
            key = name or "표시", unit
            # 반복 행은 합산·분리 또는 동명이인일 수 있다.
            number = number.replace(",", "").lstrip("0") or "0"
            counts[key] = None if skip or key in counts else number
    return counts


def _exact_quote(text, quote):
    if not isinstance(quote, str) or not quote.strip():
        return False
    quote = quote.strip().replace("\r\n", "\n")
    # '8봉'은 '18봉'의 인용으로 인정하지 않는다.
    left = r"(?<![0-9+\-])(?<![0-9][,.])" if quote[0].isdigit() else ""
    right = r"(?![0-9]|[.,][0-9])" if quote[-1].isdigit() else ""
    return bool(re.search(left + re.escape(quote) + right, text.replace("\r\n", "\n")))


def _review_conflict(rule, run, review):
    """선택한 직접 인용과 명백한 수량 모순만 검사한다. 불일치는 재확인 대상이다."""
    for field, label in (("input", "원문"), ("result", "결과")):
        key = field + "_quote"
        if key in review and not _exact_quote(run[field], review[key]):
            return f"{label} 인용이 실제 {label}과 일치하지 않습니다. 이 항목을 다시 확인하세요."
    if not review["pass"] or _DERIVED.search(" ".join((rule["what"], rule["basis"], review["evidence"]))):
        return None
    stated = _simple_counts(review["evidence"])
    if not stated:
        return None
    original, actual = _simple_counts(run["input"]), _simple_counts(run["result"])
    for key, number in stated.items():
        observed = actual.get(key)
        if number and original.get(key) == number and observed and observed != number:
            name, unit = key
            return f"{name} 수량이 원문과 평가 근거에는 {number}{unit}, 결과에는 {observed}{unit}입니다. 다시 확인하세요."
    return None


def judge(rules, run):
    rows = {}
    for role in ROLES:
        rule = rules[role]
        how = rule["how"]
        if isinstance(how, dict):
            result = inspect_text(run["result"], {role: how})[role]
            status = OK if result["passed"] else FAIL
            evidence = result["검사출력"] + " · " + json.dumps(how["value"], ensure_ascii=False)
            evaluator = "본문 직접 검사"
        else:
            evaluator = how
            value = run.get("reviews", {}).get(role) or {}
            status, evidence = UNKNOWN, f"{how}의 확인 근거가 없습니다."
            if has_review(value, how):
                status = OK if value["pass"] else FAIL
                evidence = value["evidence"]
                if how == "코치":
                    conflict = _review_conflict(rule, run, value)
                    if conflict:
                        status, evidence = UNKNOWN, conflict
        rows[role] = {"항목": rule["what"], "판정": status, "근거": evidence, "검사": evaluator}
    return rows


def gate(old, new):
    """같은 입력, 같은 규칙, 완전한 양쪽 실행이 확인된 뒤에만 호출한다."""
    old_goal, old_keep = (old[k]["판정"] for k in ROLES)
    goal, keep = (new[k]["판정"] for k in ROLES)
    if keep == FAIL:
        return "기각", "수정 결과가 지킬 조건을 위반했습니다."
    if goal == FAIL:
        return "기각", "수정 결과가 개선 조건을 충족하지 못했습니다."
    if UNKNOWN in (old_goal, old_keep, goal, keep):
        return "보류", "전후 판정에 필요한 근거가 부족합니다."
    if old_keep != OK:
        return "보류", "기존에 지키던 조건인지 확인되지 않았습니다. 유지 기준을 다시 정해야 합니다."
    if old_goal == FAIL and goal == OK and keep == OK:
        return "채택", "개선 항목은 미통과에서 통과로 바뀌었고 유지 항목은 두 번 다 통과했습니다."
    return "기각", "개선 항목이 나아지지 않았습니다."


def checked_run(data, side):
    run = data.get(side)
    phase = "기준" if side == "before" else "수정"
    check(isinstance(run, dict), f"{phase} 실행이 없습니다.")
    check(run.get("input") == data["input"], f"{phase} 실행 입력이 다르거나 빠졌습니다.")
    output = run.get("result")
    # '미정', '없음' 등이 실제 출력인 업무도 있다. 관측했다는 명시가 있어야 한다.
    check(isinstance(output, str) and output.strip() and run.get("observed", True) is True
          and (usable(output) or run.get("observed") is True), f"{phase} 결과가 없습니다.")
    check(not (set(run) - {"input", "result", "source", "reviews", "trace", "observed"}), "실행별로 자료나 지시를 추가할 수 없습니다.")
    options = ("기존 기록", "이번 실행") if side == "before" else ("이번 실행",)
    check(run.get("source") in options, f"{phase} 실행 출처를 확인하세요. 수정 결과는 반드시 이번에 실행해야 합니다.")
    check(isinstance(run.get("reviews", {}), dict), "내용 평가 근거를 확인하세요.")
    return run


def baseline(data):
    check(isinstance(data, dict) and data.get("confirmed") is True, "참가자가 기준과 실행 범위를 먼저 확인해야 합니다.")
    check(set(data) == set(PLAN_FIELDS) | {"plan_id", "confirmed", "before"},
          "제안한 다섯 항목과 plan_id, 동의, 기존 결과만 넣으세요.")
    proposal = plan({k: data[k] for k in PLAN_FIELDS})
    check(data["plan_id"] == proposal["plan_id"],
          "동의받은 제안과 자료가 다릅니다. 처음 제안한 자료와 기준을 확인하세요.")
    before = checked_run(data, "before")
    check(before["source"] == proposal["기준 출처"],
          "기존 답이 없으면 먼저 실제로 수행하세요. 가져온 답과 이번 실행을 구분해야 합니다.")
    check(data["prior"] is None or before["result"] == data["prior"],
          "고른 대화의 처음 답과 평가 대상이 다릅니다.")
    return {"id": label(data), "출처": before["source"], "기존 결과": before["result"],
            "기존 평가": judge(data["rules"], before), "Gate": GATE}


def compare(data):
    check(isinstance(data, dict), "비교할 기록이 필요합니다.")
    lock = {k:v for k,v in data.items() if k not in {"id", "draft_id", "edit", "after"}}
    old = baseline(lock)
    check(old["id"] == data.get("id"), "요청, 입력, 지시, 기준 또는 기존 결과가 달라졌습니다. 기준 실행부터 다시 확인하세요.")
    check("edit" in data and data["edit"] is not None, "수정 한 줄을 먼저 정하세요.")
    prepared = draft({k:data[k] for k in DRAFT_FIELDS})
    check(data.get("draft_id") == prepared["draft_id"],
          "재실행 전 확인한 수정 후보와 다릅니다. 변경된 지시라면 --draft로 확인하고 다시 실행하세요.")
    candidate = prepared["업무"]
    replace = isinstance(data["edit"], dict)
    edit = data["edit"]["to"] if replace else data["edit"].strip()
    after = checked_run(data, "after")
    new = judge(data["rules"], after)
    decision, reason = gate(old["기존 평가"], new)
    original = old["기존 결과"].replace("\r\n", "\n")
    updated = after["result"].replace("\r\n", "\n")
    if decision == "채택" and original == updated:
        decision, reason = "보류", "같은 결과에 서로 다른 판정이 붙었습니다. 원문과 평가 근거를 다시 확인하세요."
    next_instruction = data["base"]
    if decision == "채택":
        next_instruction = candidate["base"]
    change = {"수정 방식":"교체", "기존 문구":data["edit"]["from"]} if replace else {"수정 방식":"추가"}
    return {**old, **change, "수정 한 줄": edit, "수정 결과":after["result"], "수정 평가":new, "결정":decision,
            "이유":reason, "사용할 버전":"수정본" if decision == "채택" else "기존본",
            "다음 지시": next_instruction,
            "범위":"이 입력 한 건. 원본 변경 없이 기본 실습 종료."}


def sample_record():
    raw = Path(__file__).with_name("sample.json").read_text(encoding="utf-8")
    d = json.loads(raw)
    co, body, appendix = d["company"], d["body"], d["appendix"]
    inputs = (f"창업 {co['years']}년, 작년 {', '.join(co['previous'])} 수혜. "
              f"본문 {body['page']}쪽 · {'와 '.join(body['programs'])} 공통 창업 {body['years_max']}년 이내. "
              f"부록 {appendix['page']}쪽 · 작년에 {appendix['prior']}를 지원받은 기업은 "
              f"{', '.join(appendix['applies_to'])}에서만 제외한다. " + d['scope'])
    return d, inputs


def sample_preview(variant="scoped"):
    d, text = sample_record()
    check(variant in ("scoped", "broad", "masked"), "예시 종류를 확인하세요.")
    msg = (f"가상 공고를 짧게 줄인 예시입니다. {text}\n"
           f"요청 · {d['request']}\n기존 지시 · {d['base']}\n"
           "개선 · B를 추천에서 뺀다. 작년 수혜 기록과 부록 93쪽을 대조합니다.\n"
           "유지 · C를 추천에 남긴다. 본문 24쪽과 부록의 적용 범위를 확인합니다.\n"
           "Gate · B가 빠지고 C가 남으면 채택합니다. B가 남거나 C까지 빠지면 기각합니다. 확인할 수 없으면 보류합니다.\n"
           "이 기준으로 지시 한 곳만 바꿔 한 번 비교할까요? 바꾸고 싶은 기준만 말씀하셔도 됩니다.")
    return {"안내":msg, "범위":"합성 예시 · 기준 동의 전 · 미실행"}


def recommend(d, policy):
    """구조화된 합성 자료만 사용한다. 일반 언어 지시를 해석하는 모델은 아니다."""
    body, appendix, co = d["body"], d["appendix"], d["company"]
    result = {}
    for program in body["programs"]:
        eligible = co["years"] <= body["years_max"]
        covered = program in appendix["applies_to"]
        prior = appendix["prior"] in co["previous"]
        excluded = prior and (policy == BROAD or (policy == SCOPED and covered))
        result[program] = "추천" if eligible and not excluded else "제외"
    return result


def sample_run(d, text, policy, masked=False):
    rows = recommend(d, policy)
    if masked:
        rows.pop("C", None)    # 검증 자료에서만 가림. 실행 입력은 동일하다.
    result = ", ".join(f"{k} {v}" for k, v in rows.items())
    reviews = {}
    for role, code, expected in (("개선","B","제외"), ("유지","C","추천")):
        if code in rows:
            reviews[role] = {"by":"별도 코드", "pass":rows[code] == expected,
                             "evidence": f"{code} {rows[code]} · 기대값 {expected}"}
    return {"source":"이번 실행", "input":text, "result":result, "reviews":reviews}


def sample(variant="scoped", agree=False):
    if not agree:
        return sample_preview(variant)
    d, text = sample_record()
    check(text == ("창업 2년, 작년 B 수혜. 본문 24쪽 · B와 C 공통 창업 3년 이내. "
                   "부록 93쪽 · 작년에 B를 지원받은 기업은 B에서만 제외한다. 이 예시에는 본문과 부록 외에 다른 요건이 없습니다."),
          "공고가 바뀌어 교육용 정답 기준을 다시 설정해야 합니다.")
    rules = {"개선":{"what":"B를 추천에서 뺀다", "basis":"작년 B 수혜, 부록 93쪽", "how":"별도 코드"},
             "유지":{"what":"C를 추천에 남긴다", "basis":"본문 24쪽 창업 3년 이내, 부록은 B에만 적용", "how":"별도 코드"}}
    data = dict(request=d["request"], input=text, base=d["base"], prior=None, rules=rules)
    data.update(plan_id=plan(data)["plan_id"], confirmed=True)
    data["before"] = sample_run(d, text, None)
    before = baseline(data)
    edit = {"scoped": SCOPED, "broad": BROAD, "masked": SCOPED}[variant]
    data.update(id=before["id"], edit=edit)
    prepared = draft({k:data[k] for k in DRAFT_FIELDS})
    data.update(draft_id=prepared["draft_id"], after=sample_run(d, text, edit, variant == "masked"))
    report = compare(data)
    if variant == "masked":
        report["수정 결과"] += " (반환 기록에서 C 행 가림)"
    return {"구분":"합성 공고 · 규칙 코드로 전후 두 번 실행. 실제 PDF나 모델 호출 없음.",
            "요청":d["request"], "기존 지시":d["base"], "전후 동일 입력":text, **report}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    modes = parser.add_mutually_exclusive_group(required=True)
    for option in ("plan", "before", "draft", "compare", "sample"):
        modes.add_argument("--"+option, action="store_true")
    parser.add_argument("--agree", action="store_true", help="합성 예시의 기준에 동의한 뒤에만 실행")
    parser.add_argument("--variant", choices=("scoped","broad","masked"), default="scoped")
    args = parser.parse_args()
    try:
        if args.sample:
            out = sample(args.variant, args.agree)
        else:
            check(not args.agree and args.variant == "scoped", "예시 전용 옵션을 빼세요.")
            data = json.load(sys.stdin)
            fn = plan if args.plan else baseline if args.before else draft if args.draft else compare
            out = fn(data)
        code = 0
    except (ValueError, TypeError, AttributeError, OSError, KeyError) as error:
        out = {"결정":"보류","이유":str(error),"사용할 버전":"기존본"}
        code = 2
    print(json.dumps(out, ensure_ascii=False,indent=2))
    return code


if __name__ == "__main__":
    sys.exit(main())
