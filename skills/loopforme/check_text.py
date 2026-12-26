"""본문의 명시적인 형식 조건만 계산한다. 의미나 근거의 진위는 판단하지 않는다."""
import re


def inspect_text(text, rules):
    text = text.replace("\r\n", "\n")
    results = {}
    for name, rule in rules.items():
        op, value = rule["op"], rule["value"]
        if op == "max_chars":
            count = len(text)
            passed = count <= value
        elif op == "equals":
            count = int(text == value)
            passed = count == 1
        elif op == "paragraph":
            count = re.split(r"\n[ \t]*\n+", text.rstrip("\n")).count(value)
            passed = count == 1
        else:
            count = text.count(value)
            passed = count > 0 if op == "contains" else count == 0
        results[name] = {"passed": passed, "검사출력": f"{op} count={count}"}
    return results
