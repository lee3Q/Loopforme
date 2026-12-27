"""assets/loop/task.py 자리에 복사하면 현재 세션으로 생성·의미 판정·수정을 수행한다."""
from protocol import SessionJob

TITLE = "회의 메모를 팀에 공유할 후속 조치 목록으로 정리"
CRITERIA = {
    "scope": "모든 조치 ID를 정확히 한 번 포함하며 결정 사항은 제외한다.",
    "faithful": "각 조치의 뜻·담당자·기한을 원문대로 전달하고 불명확한 값은 미정으로 남긴다.",
}
POLICY = {"max_rounds": 4, "stall_rounds": 2, "oscillation": True, "stop_on_drop": False}


def initial(source):
    return {"brief": source.get("brief", "이번 회의에서 기한이 정해진 후속 조치를 팀에 공유할 표로 정리한다.")}


def run(source, candidate):
    return SessionJob(
        "작업 지시에 따라 회의 메모를 읽고 실제 조치 목록을 만든다. 응답은 JSON 배열이다. "
        "각 행에는 문자열 id, action, owner, due가 있어야 한다.",
        {"brief": candidate["brief"], "notes": source["notes"]})


def validate_candidate(candidate):
    if not isinstance(candidate, dict) or not isinstance(candidate.get("brief"), str) or not candidate["brief"].strip():
        raise ValueError("candidate.brief에는 다음 회차에서 쓸 전체 지시가 필요합니다.")


def validate_output(output):
    if not isinstance(output, list) or not all(
            isinstance(row, dict) and all(isinstance(row.get(k), str)
            for k in ("id", "action", "owner", "due")) for row in output):
        raise ValueError("출력 스키마를 확인하세요. 각 행에 id, action, owner, due 문자열이 필요합니다.")


def trace_checks(source, output):
    wanted = sorted(note["id"] for note in source["notes"] if note["kind"] == "action")
    found = sorted(row["id"] for row in output)
    return [{"id": "scope", "pass": found == wanted,
             "evidence": f"기준 ID {wanted}, 실제 ID {found}"}]


def grade(source, output):
    return SessionJob(
        "faithful 한 항목을 판정한다. 원문과 각 행의 의미·담당자·기한을 대조한다. 누락된 조치도 "
        "살핀다. 담당자를 추측하거나 상대 기한을 임의로 특정 날짜로 바꾸면 실패다. "
        '응답은 [{"id":"faithful","pass":true 또는 false,"evidence":"해당 ID와 원문/출력 대조"}] 형식이다.',
        {"criterion": CRITERIA["faithful"], "notes": source["notes"], "output": output})


def edit(source, candidate, output, checks):
    return SessionJob(
        '실패 근거에서 재사용할 지시 한 가지를 고쳐라. 응답은 {"candidate":{"brief":"수정한 전체 지시"},'
        '"change":"어떤 근거로 무엇을 바꿨는지"}다. 새 입력에도 적용할 표현을 사용한다.',
        {"current": candidate, "output": output, "checks": checks})
