"""이번 실행의 관측 기록 한 건을 지정한 실습 폴더에 비공개로 저장한다."""

import argparse
import json
import os
import sys
from pathlib import Path
from tempfile import NamedTemporaryFile
from uuid import uuid4

UNKNOWN = "미확인"
FIELDS = ("input", "version", "result", "user_edit")
TOOL_FIELDS = ("name", "returned_scope", "error")


def observation(value):
    if value is None:
        return UNKNOWN
    if not isinstance(value, str):
        raise ValueError("관측값은 문자열로 입력하세요.")
    return value if value.strip() else UNKNOWN


def normalize(data):
    if not isinstance(data, dict) or data.get("executed") is not True:
        raise ValueError("이번에 실제로 실행한 뒤에만 기록하세요.")
    if data.keys() - {*FIELDS, "executed", "result_by", "tools", "missing_evidence"}:
        raise ValueError("기록 항목을 확인하세요.")
    record = {key: observation(data.get(key)) for key in FIELDS}
    author = observation(data.get("result_by"))
    if author not in ("AI", "사용자", "코드", UNKNOWN):
        raise ValueError("결과 작성자를 확인하세요.")
    record["result_by"] = author if record["result"] != UNKNOWN else UNKNOWN
    missing = [key for key, value in record.items() if value == UNKNOWN]

    tools = data.get("tools")
    if tools is None:
        record["tools"] = UNKNOWN
        missing.append("tools")
    elif isinstance(tools, list):
        record["tools"] = []
        for index, tool in enumerate(tools):
            if not isinstance(tool, dict) or tool.keys() - set(TOOL_FIELDS):
                raise ValueError("도구별 관측 항목을 확인하세요.")
            entry = {key: observation(tool.get(key)) for key in TOOL_FIELDS}
            record["tools"].append(entry)
            if entry["name"] == UNKNOWN:
                missing.append(f"tools[{index}].name")
            if entry["returned_scope"] == entry["error"] == UNKNOWN:
                missing.append(f"tools[{index}].returned_scope/error")
    else:
        raise ValueError("도구 기록은 호출 순서대로 배열로 입력하세요.")

    extra = data.get("missing_evidence", [])
    if not isinstance(extra, list):
        raise ValueError("누락된 증거는 배열로 입력하세요.")
    record["missing_evidence"] = missing + [observation(item) for item in extra]
    record["executed"] = True
    return record


def save(folder, data):
    normalized = normalize(data)
    if __package__:
        from .agreement import ready
    else:
        from agreement import ready
    normalized["revision"] = ready(folder)
    return save_private(folder, normalized)


def save_private(folder, record):
    private = folder / "loop4me-private"
    private.mkdir(mode=0o700, parents=True, exist_ok=True)
    if private.is_symlink() or not private.is_dir() or private.stat().st_mode & 0o077:
        raise ValueError("본인만 접근 가능한 비공개 기록 폴더를 사용하세요.")
    target = private / f"{uuid4().hex}.json"
    with NamedTemporaryFile(mode="w", encoding="utf-8", dir=private) as temp:
        json.dump(record, temp, ensure_ascii=False, indent=2)
        temp.flush()
        os.link(temp.name, target)
    return target


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path)
    args = parser.parse_args()
    try:
        print(save(args.folder, json.load(sys.stdin)))
    except (OSError, ValueError) as error:
        parser.error(str(error))
