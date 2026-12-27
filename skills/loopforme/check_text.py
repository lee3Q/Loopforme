"""본문의 명시적인 형식 조건만 계산한다. 의미나 근거의 진위는 판단하지 않는다."""
import re

QUANTITY = re.compile(r"(?<![0-9,.+\-])([+-]?(?:[0-9]{1,3}(?:,[0-9]{3})+|[0-9]+)(?:\.[0-9]+)?)\s*([가-힣a-zA-Z%]+)")


def quantity(value):
    match = QUANTITY.fullmatch(value.strip())
    if not match:
        raise ValueError("수량은 숫자와 단위로 적으세요. 예: 10명, 2,000원")
    return match.group(1).replace(",", ""), match.group(2)


def quantity_count(text, value):
    number, unit = quantity(value)
    # 단순 부분 문자열로는 '10명'과 '110명'이 구분되지 않는다.
    # 단위 뒤에는 한글 조사만 허용한다. 내용의 의미와 대상은 따로 확인한다.
    tail = r"(?:은|는|이|가|을|를|의|에|만|도|으로|입니다|입니다만|까지|씩|에게|에서|으로는|이라고|보다|이다|으로도|과|와)?"
    expr = re.compile(r"(?<![0-9,.+\-])([+-]?(?:[0-9]{1,3}(?:,[0-9]{3})+|[0-9]+)(?:\.[0-9]+)?)[ \t]*"
                      + re.escape(unit) + tail + r"(?![가-힣a-zA-Z0-9%])")
    candidates = [m.group(1) for m in expr.finditer(text)]
    return sum(v.replace(",", "") == number for v in candidates), candidates


def inspect_text(text, rules):
    text = text.replace("\r\n", "\n")
    results = {}
    for name, rule in rules.items():
        op, value = rule["op"], rule["value"]
        detail = ""
        if op == "max_chars":
            count = len(text)
            passed = count <= value
        elif op == "equals":
            count = int(text == value)
            passed = count == 1
        elif op == "paragraph":
            count = re.split(r"\n[ \t]*\n+", text.rstrip("\n")).count(value)
            passed = count == 1
        elif op == "quantity":
            count, seen = quantity_count(text, value)
            passed = count > 0
            detail = " · 해당 단위의 숫자 " + (", ".join(seen) or "없음")
        else:
            if op not in ("contains", "excludes"):
                raise ValueError("지원하지 않는 검사입니다.")
            count = text.count(value)
            passed = count > 0 if op == "contains" else count == 0
        results[name] = {"passed": passed, "검사출력": f"{op} count={count}{detail}"}
    return results
