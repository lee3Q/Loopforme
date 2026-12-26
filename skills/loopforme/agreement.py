"""확정한 설계와 판정표를 묶어 Edit 전에 고정한다."""
import argparse
import json
from pathlib import Path
import sys

if __package__:
    from .criteria import validate
    from .design import design, write_new
    from .loop import loop
else:
    from criteria import validate
    from design import design, write_new
    from loop import loop


def ready(folder):
    state = loop(folder, {})
    if not state["can_execute"]:
        raise ValueError("참가자가 기준과 실행 구조를 모두 확정해야 합니다.")
    return state["revision"]


def matching_plan(folder, plan):
    error = validate(plan)
    if error:
        raise ValueError(error)
    rules = design(folder, {})["rules"]
    if ({name: item["check"] for name, item in rules.items()}
            != {name: item["check"] for name, item in plan["rules"].items()}):
        raise ValueError("기준 이름과 확인 항목이 확정한 설계와 다릅니다.")


def agreement(folder, plan=None):
    revision = ready(folder)
    private = folder / "loop4me-private"
    path = private / f"judge-{revision}.json"
    if path.is_symlink():
        raise ValueError("평가표 링크는 사용할 수 없습니다.")
    if plan is not None:
        matching_plan(folder, plan)
        if (private / "edit.json").exists() or (folder / "loop4me-step-3.json").exists():
            raise ValueError("수정 전 합의만 저장합니다. 기준 변경은 새 버전으로 재평가하세요.")
        write_new(path, plan)
    if not path.is_file():
        raise ValueError("Judge에서 평가표를 먼저 확정하세요.")
    saved = json.loads(path.read_text(encoding="utf-8"))
    matching_plan(folder, saved)
    return saved


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path)
    parser.add_argument("--show", action="store_true")
    args = parser.parse_args()
    try:
        if args.show:
            output = agreement(args.folder)
        else:
            data = json.load(sys.stdin)
            if not isinstance(data, dict) or not isinstance(data.get("plan"), dict):
                raise ValueError("평가표를 지정하세요.")
            agreement(args.folder, data["plan"])
            output = {"status": "기준 확인", "revision": ready(args.folder)}
        print(json.dumps(output, ensure_ascii=False))
    except (ValueError, OSError) as error:
        parser.error(str(error))
