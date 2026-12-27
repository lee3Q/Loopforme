"""회의 메모에서 공유할 후속 조치 목록을 만든다."""
TITLE = "회의 후속 조치 목록"
CRITERIA = {
    "scope": "조치 ID가 원문과 일치하고 중복이나 결정 사항이 없다.",
    "what_who": "각 조치의 내용과 담당자가 원문과 일치한다. 미정은 미정으로 쓴다.",
    "when": "각 조치의 기한이 원문과 일치한다. 미정은 미정으로 쓴다.",
}
POLICY = {"max_rounds": 4, "stall_rounds": 0, "oscillation": True, "stop_on_drop": False}


def initial(source):
    return {"include_undated": False}


def actions(source):
    return [item for item in source["notes"] if item["kind"] == "action"]


def run(source, candidate):
    return [{"id": item["id"], "action": item["text"], "owner": item["owner"] or "미정",
             "due": item["due"] or "미정"} for item in actions(source)
            if item["due"] or candidate["include_undated"]]


def grade(source, output):
    expected = {item["id"]: item for item in actions(source)}
    ids = [row["id"] for row in output]
    missing = sorted(set(expected) - set(ids))
    extra = sorted(set(ids) - set(expected))
    duplicates = sorted({key for key in ids if ids.count(key) > 1})
    results = [{"id": "scope", "pass": not (missing or extra or duplicates),
                "evidence": f"기준 ID {list(expected)}, 출력 ID {ids}, 누락 {missing}, 추가 {extra}, 중복 {duplicates}"}]
    rows = {row["id"]: row for row in output}
    for check, fields in [("what_who", [("action", "text"), ("owner", "owner")]),
                          ("when", [("due", "due")])]:
        mismatch = []
        for key, item in expected.items():
            for column, origin in fields:
                wanted = item[origin] or "미정"
                found = rows.get(key, {}).get(column)
                if found != wanted:
                    mismatch.append(f"{key}.{column} 원문={wanted}, 출력={found!r}")
        results.append({"id": check, "pass": not mismatch,
                        "evidence": " / ".join(mismatch) or f"{list(expected)}에서 해당 필드가 원문과 일치"})
    return results


def edit(source, candidate, output, checks):
    if not next(row["pass"] for row in checks if row["id"] == "scope"):
        return {"candidate": {"include_undated": True},
                "change": "조치 포함 조건에서 기한 필터를 풀고, 비어 있는 기한은 미정으로 표시한다."}
    return {"candidate": candidate, "change": "현재 규칙에서 자동으로 적용할 수 있는 수정이 없다."}
