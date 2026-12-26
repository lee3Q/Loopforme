"""90분 실습의 단계별 위치와 다음 행동을 로컬에 저장한다."""

import argparse
import json
import os
from pathlib import Path
from tempfile import NamedTemporaryFile

if __package__:
    from .lesson import pending
else:
    from lesson import pending

STAGES = (
    ("업무 선택", 10, "다시 해 볼 반복 업무 하나를 고르세요."),
    ("기존 실행과 기록", 15, "목표와 기준, 실행 구조를 확인하고 기존 방식으로 실행해 결과를 기록하세요."),
    ("원인과 게이트 합의", 15, "관측한 문제와 원인 가설을 나누고 변경을 채택할 조건을 정하세요."),
    ("단일 수정", 15, "가설을 시험할 한 가지만 바꾸세요."),
    ("비교", 20, "같은 입력에서 기존 방식과 수정한 방식의 결과를 합의한 기준으로 비교하세요."),
    ("새 사례 시험", 10, "별도의 새 사례에 적용하고 채택 조건을 확인하세요."),
    ("정리", 5, "유지할 절차와 결정 근거를 다음 세션에서 쓸 수 있게 정리하세요."),
)


def checkpoint(completed):
    if completed == len(STAGES):
        stage, minutes, action = "실습 종료", 0, "다음 업무에서 정리한 절차와 근거를 불러오세요."
    else:
        stage, minutes, action = STAGES[completed]
    return {
        "completed": completed,
        "last_stage": STAGES[completed - 1][0] if completed else None,
        "stage": stage,
        "minutes": minutes,
        "next_action": action,
    }


def progress(folder, finish=None):
    """지정한 실습의 연속된 완료 기록을 확인한 뒤 한 단계만 추가한다."""
    if finish is not None and type(finish) is not int:
        raise ValueError("완료할 구간 번호는 정수여야 합니다.")
    current = checkpoint(0)
    for number in range(1, len(STAGES) + 1):
        path = folder / f"loop4me-step-{number}.json"
        if path.is_symlink():
            raise ValueError("진행 파일의 심볼릭 링크는 사용할 수 없습니다.")
        if path.exists():
            saved = json.loads(path.read_text(encoding="utf-8"))
            if current["completed"] != number - 1 or saved != checkpoint(number):
                raise ValueError("진행 기록이 누락되거나 변경되었습니다. 저장 위치와 파일을 확인하세요.")
            current = saved

    private = folder / "loop4me-private"
    decision = private / "edit.json"
    if private.is_symlink() or decision.is_symlink():
        raise ValueError("수정 기록의 심볼릭 링크는 사용할 수 없습니다.")
    node = pending(folder)
    if node:
        if finish is not None:
            raise ValueError(f"{node} 이해 확인을 먼저 마치세요.")
        return dict(current, waiting=node, stage=node, next_action=f"{node}에서 막힌 부분부터 예로 다시 살펴보세요.")
    if decision.exists():
        saved = json.loads(decision.read_text(encoding="utf-8"))
        if saved.get("mode") == "기존 유지":
            if finish is not None or current["completed"] not in (2, 3):
                raise ValueError("변경 없이 종료한 실습입니다.")
            return dict(current, stage="실습 종료", minutes=0,
                        next_action="기존 유지 · 다음 업무에 쓸 기존 절차와 근거를 돌려주세요.")

    if finish is None:
        return current
    if finish != current["completed"] + 1 or finish > len(STAGES):
        raise ValueError("현재 진행 중인 단계만 저장할 수 있습니다.")

    if finish == 2:
        if __package__:
            from .agreement import ready
        else:
            from agreement import ready
        ready(folder)
    if finish == 3:
        if __package__:
            from .agreement import agreement
        else:
            from agreement import agreement
        agreement(folder)
    folder.mkdir(mode=0o700, parents=True, exist_ok=True)
    updated = checkpoint(finish)
    # 완전히 쓴 파일만 공개하고 이미 있는 기록은 덮어쓰지 않는다.
    with NamedTemporaryFile(mode="w", encoding="utf-8", dir=folder) as tmp:
        json.dump(updated, tmp, ensure_ascii=False, indent=2)
        tmp.flush()
        os.link(tmp.name, folder / f"loop4me-step-{finish}.json")
    return updated


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path, help="참가자가 지정한 실습별 로컬 폴더")
    parser.add_argument("--finish", type=int, choices=range(1, len(STAGES) + 1), help="방금 끝낸 단계 번호")
    args = parser.parse_args()
    try:
        print(json.dumps(progress(args.folder, args.finish), ensure_ascii=False))
    except (ValueError, OSError) as error:
        parser.error(str(error))
