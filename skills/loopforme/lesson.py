"""막힌 개념 하나만 기억한다. 답변과 업무 내용은 기록하지 않는다."""
import argparse
import json
import os
from pathlib import Path
from tempfile import NamedTemporaryFile

# 이름, 복습 핵심, 코치가 확인할 요점, 요청 시 보충 설명.
REVIEW = {
    "Run": (
        "실행",
        "입력과 절차를 정해 실제로 일을 해 봅니다. 그 결과를 다음 시도와 비교할 기준으로 삼습니다.",
        "업무나 절차를 실제로 해 본다는 뜻이 있으면 충분하다.",
        "계획을 세웠다면 다음으로 그 계획을 실제 입력에 적용해 봐요. 성공했든 도중에 실패했든, 한 번 시도한 것이 Run이에요.",
    ),
    "Trace": (
        "실행 기록",
        "실행에서 무슨 일이 있었는지 기록합니다. 도구에 보낸 요청과 실제로 돌아온 내용을 각각 남깁니다.",
        "실행 과정이나 확인할 수 있는 흔적을 남긴다는 뜻이 있으면 충분하다.",
        "도구를 부른 기록은 무엇을 요청했는지 보여 주고, 반환 기록은 실제로 어떤 자료나 오류가 돌아왔는지 보여 줘요.",
    ),
    "Judge": (
        "판단",
        "결과와 기록을 기준에 대조해 잘된 점과 고칠 점을 판단합니다. 직접 확인한 사실과 원인에 대한 가설을 구분합니다.",
        "결과나 기록을 근거로 잘됐는지 평가하거나 개선할 점을 판단한다는 뜻이 있으면 충분하다.",
        "먼저 결과가 목표에 맞았는지 확인해요. 문제가 있었다면 관찰한 사실을 적고, 그 이유는 확인할 가설로 남겨요.",
    ),
    "Edit": (
        "수정",
        "판단한 근거에 따라 작업 방식을 수정합니다. 한 번에 한 가지를 바꾸면 무엇이 결과에 영향을 줬는지 비교하기 쉽습니다.",
        "근거에 따라 프롬프트나 도구, 작업 절차의 일부를 바꾼다는 뜻이 있으면 충분하다.",
        "프롬프트와 도구를 둘 다 바꾸면 어느 쪽 때문에 결과가 달라졌는지 알기 어려워요. 한 회차에는 하나만 바꿔 비교해요.",
    ),
    "Gate": (
        "채택 결정",
        "수정 전에 정한 조건에 따라 변경을 채택하거나 기각하거나 보류합니다. 실험을 한 번 더 할지는 종료 조건으로 따로 정합니다.",
        "근거나 조건에 따라 이번 변경을 계속 쓸지 결정한다는 뜻이 있으면 충분하다.",
        "Gate에서는 이번 변경을 쓸지 정해요. 실험을 계속할지는 목표나 남은 시간처럼 미리 정한 종료 조건에 따라 결정해요.",
    ),
}


def review_prompt(node):
    return f"{node}의 역할을 한 문장으로 설명해 주세요."


def pending(folder):
    path = folder / "loop4me-private" / "lesson.json"
    if path.parent.is_symlink() or path.is_symlink():
        raise ValueError("이해 확인 기록에는 링크를 사용할 수 없습니다.")
    if not path.exists():
        return None
    if not path.is_file() or path.parent.stat().st_mode & 0o077:
        raise ValueError("비공개 이해 확인 기록을 확인하세요.")
    node = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(node, str) or node not in REVIEW:
        raise ValueError("이해 확인 위치가 잘못되었습니다.")
    return node


def lesson(folder, *, pause=None, explained=None, skip=None, explain=False):
    if sum(arg is not None for arg in (pause, explained, skip)) + explain > 1:
        raise ValueError("한 번에 한 가지 행동만 선택하세요.")
    path = folder / "loop4me-private" / "lesson.json"
    node = pending(folder)
    if pause is not None:
        if pause not in REVIEW or (node and node != pause):
            raise ValueError("현재 막힌 개념부터 확인하세요.")
        if not node:
            path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
            if path.parent.stat().st_mode & 0o077:
                raise ValueError("본인만 접근 가능한 비공개 폴더를 사용하세요.")
            with NamedTemporaryFile(mode="w", encoding="utf-8", dir=path.parent) as temp:
                json.dump(pause, temp)
                temp.flush()
                os.link(temp.name, path)
            node = pause
    if not node:
        if explained is not None or skip is not None or explain:
            raise ValueError("현재 대기 중인 이해 확인이 없습니다.")
        return {"waiting": None}
    _, _, check, hint = REVIEW[node]
    if any(selected is not None and selected != node for selected in (explained, skip)):
        raise ValueError("대기 중인 개념을 지정하세요.")
    if explained == node or skip == node:
        path.unlink()
        return {"waiting": None, "outcome": "understood" if explained else "skipped"}
    result = {"waiting": node, "question": review_prompt(node), "check": check}
    if explain:
        result["message"] = hint
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path)
    action = parser.add_mutually_exclusive_group()
    action.add_argument("--pause", choices=REVIEW)
    action.add_argument("--skip", choices=REVIEW)
    action.add_argument("--explained", choices=REVIEW)
    action.add_argument("--explain", action="store_true")
    args = parser.parse_args()
    try:
        print(json.dumps(lesson(args.folder, pause=args.pause, explained=args.explained,
                                skip=args.skip, explain=args.explain), ensure_ascii=False))
    except (ValueError, OSError) as error:
        parser.error(str(error))
