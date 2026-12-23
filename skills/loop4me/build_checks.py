"""확정된 규칙으로 별도 설치 없이 재실행할 수 있는 검사 파일을 만든다."""
import argparse
import json
import os
from pathlib import Path
import sys
from tempfile import NamedTemporaryFile


def validate(spec):
    if not isinstance(spec, dict) or spec.get("confirmed") is not True:
        raise ValueError("참가자가 확정한 기준만 검사할 수 있습니다.")
    version, rules = spec.get("version"), spec.get("rules")
    if not isinstance(version, str) or not version.strip() or not isinstance(rules, dict) or not rules:
        raise ValueError("기준 버전과 검사할 항목을 지정하세요.")
    for name, rule in rules.items():
        if not name.strip() or not isinstance(rule, dict) or set(rule) != {"op", "value"}:
            raise ValueError("검사 이름과 op, value를 확인하세요.")
        op, value = rule["op"], rule["value"]
        if op in ("contains", "excludes", "paragraph"):
            if not isinstance(value, str) or not value.strip():
                raise ValueError("비교할 문구가 비어 있습니다.")
        elif op == "max_chars":
            if type(value) is not int or value < 1:
                raise ValueError("문자 수는 양의 정수여야 합니다.")
        else:
            raise ValueError("지원하는 검사만 사용하세요.")
    return {"version": version, "rules": rules}


# 생성본에는 판정에 필요한 규칙만 넣고 참가자 입력을 코드로 해석하지 않는다.
RUNNER = r'''
import hashlib
import json
import re
import sys
from pathlib import Path


def inspect_text(text):
    results = {}
    for name, rule in SPEC["rules"].items():
        op, value = rule["op"], rule["value"]
        if op == "max_chars":
            count = len(text)
            passed = count <= value
        elif op == "paragraph":
            count = re.split(r"\n[ \t]*\n+", text.rstrip("\n")).count(value)
            passed = count == 1
        else:
            count = text.count(value)
            passed = count > 0 if op == "contains" else count == 0
        results[name] = {"passed": passed, "검사출력": f"{op} count={count}"}
    return results


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit("사용법: python3 검사파일.py 결과.txt")
    try:
        raw = Path(sys.argv[1]).read_bytes()
        text = raw.decode("utf-8").replace("\r\n", "\n")
        if not text.strip():
            raise ValueError("빈 출력")
    except (OSError, ValueError) as error:
        print(json.dumps({"status": "보류", "error": type(error).__name__}, ensure_ascii=False))
        sys.exit(2)
    print(json.dumps({"version": SPEC["version"], "sha256": hashlib.sha256(raw).hexdigest(),
                      "results": inspect_text(text)}, ensure_ascii=False))
'''


def build(folder, spec):
    rules = validate(spec)
    directory = folder / "loop4me-private"
    directory.mkdir(mode=0o700, parents=True, exist_ok=True)
    if directory.is_symlink() or directory.stat().st_mode & 0o077:
        raise ValueError("본인만 접근 가능한 비공개 폴더를 사용하세요.")
    with NamedTemporaryFile(mode="w", encoding="utf-8", dir=directory) as stream:
        stream.write("# 기준에 원문이 포함될 수 있습니다. 비공개로 보관하세요.\n")
        stream.write(f"SPEC = {rules!r}\n")
        stream.write(RUNNER)
        stream.flush()
        target = directory / (Path(stream.name).name + "-checks.py")
        os.link(stream.name, target)
    return target


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path)
    try:
        print(build(parser.parse_args().folder, json.load(sys.stdin)))
    except (OSError, ValueError) as error:
        parser.error(str(error))
