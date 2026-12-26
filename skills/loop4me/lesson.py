"""막힌 개념 하나만 기억한다. 답변과 업무 내용은 기록하지 않는다."""
import argparse
import json
import os
from pathlib import Path
from tempfile import NamedTemporaryFile

INTRO = (
    "일을 한 번 해 보고 그 결과를 바탕으로 다음에 뭘 할지 정하는 게 루프예요. "
    "지원 사업 공고를 예로 들어 볼게요.\n\n"
    "실행(Run) · AI에게 공고에서 신청 자격과 마감일을 찾아 달라고 했어요.\n"
    "실행 기록(Trace) · 검색 기록을 보니 첫 검색에서 신청 자격을, 두 번째 검색에서 마감일을 찾았어요.\n"
    "판단(Judge) · 필요한 정보는 다 찾았어요. 검색을 한 번으로 줄여 보되, 두 정보 중 하나라도 빠지면 원래대로 하기로 했어요.\n"
    "수정(Edit) · 두 항목을 한꺼번에 찾도록 검색어만 바꿔서 같은 공고를 검색했어요.\n"
    "채택 결정(Gate) · 검색은 한 번으로 줄었지만 마감일이 빠졌어요. "
    "그래서 이번 수정은 기각하고 원래 검색어를 유지했어요.\n\n"
    "이번 수정을 받아들일지와 실험을 언제 끝낼지는 따로 정해요. "
    "예를 들어 검색어를 세 개까지 시험하기로 했다면 첫 번째를 기각해도 두 번째를 시험해 볼 수 있어요."
)

# 업무 예시로도 막힐 때만 쓰는 짧은 대체 문제. 정답은 출제 시 노출하지 않는다.
CARDS = {
    "Run": ("요리법을 읽어도 맛은 모르죠. 한 번 해 봐야 비교할 게 생겨요.",
            "첫 실행에 해당하는 건 뭘까요? ① 작성 계획 세우기 ② 실제 초안 한 건 만들기",
            "2", "계획은 예상이에요. 실제로 만든 초안이 있어야 결과를 살펴볼 수 있어요."),
    "Trace": ("사진에 찍힌 것과 왜 그렇게 됐을지 짐작한 것을 나눠 봐요.",
              "직접 확인한 사실은 뭘까요? ① 표에서 합계가 빠졌다 ② 지시가 길어서 빠졌다",
              "1", "합계가 없는 건 눈에 보여요. 지시 길이 때문인지는 따로 시험해야 해요."),
    "Judge": ("원하는 결과가 나왔는지 기록과 대조해요. 무엇을 개선하고 무엇은 꼭 지킬지 정해요.",
              "‘기한을 정확히 옮겼다’를 확인하려면요? ① 날짜가 있는지 본다 ② 원래 기한과 대조한다",
              "2", "날짜가 있어도 틀릴 수 있어요. 원래 요청과 비교해야 정확한지 알 수 있어요."),
    "Edit": ("바꾼 것의 효과를 보려면 나머지는 그대로 둬요.",
             "제목 양식의 효과를 보려면 뭘 바꿀까요? ① 제목 양식만 ② 제목 양식과 본문 말투",
             "1", "둘 다 바꾸면 어느 쪽 때문에 결과가 달라졌는지 가리기 어려워요."),
    "Gate": ("Gate에서는 고치기 전에 정한 조건에 따라 이번 수정을 받아들일지 결정해요.",
             "견적 메일을 줄이되 금액은 그대로 두기로 했어요. 메일은 짧아졌지만 10만 원이 11만 원으로 바뀌었어요. 이 수정은 어떻게 할까요? ① 기각 ② 채택",
             "1", "금액이 바뀌었으니 이 수정은 기각해요. 한 번 더 시도하기로 했다면 원래 메일에서 다른 문장을 줄여 볼 수 있어요."),
}


def pending(folder):
    path = folder / "loop4me-private" / "lesson.json"
    if path.parent.is_symlink() or path.is_symlink():
        raise ValueError("이해 확인 기록에는 링크를 사용할 수 없습니다.")
    if not path.exists():
        return None
    if not path.is_file() or path.parent.stat().st_mode & 0o077:
        raise ValueError("비공개 이해 확인 기록을 확인하세요.")
    node = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(node, str) or node not in CARDS:
        raise ValueError("이해 확인 위치가 잘못되었습니다.")
    return node


def lesson(folder, *, pause=None, answer=None, explained=None):
    if sum(arg is not None for arg in (pause, answer, explained)) > 1:
        raise ValueError("한 번에 한 가지 행동만 선택하세요.")
    path = folder / "loop4me-private" / "lesson.json"
    node = pending(folder)
    if pause is not None:
        if pause not in CARDS or (node and node != pause):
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
        if answer is not None or explained is not None:
            raise ValueError("현재 대기 중인 이해 확인이 없습니다.")
        return {"waiting": None}
    hint, quiz, correct, reason = CARDS[node]
    if explained is not None and explained != node:
        raise ValueError("확인한 개념이 다릅니다.")
    if explained == node or answer == correct:
        path.unlink()
        return {"waiting": None, "message": reason if answer else "내 업무에서 어떻게 쓰는지 확인했어요."}
    return {"waiting": node, "message": hint if answer is None else reason, "quiz": quiz}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path)
    action = parser.add_mutually_exclusive_group()
    action.add_argument("--pause", choices=CARDS)
    action.add_argument("--answer", choices=["1", "2"])
    action.add_argument("--explained", choices=CARDS)
    args = parser.parse_args()
    try:
        print(json.dumps(lesson(args.folder, pause=args.pause, answer=args.answer,
                                explained=args.explained), ensure_ascii=False))
    except (ValueError, OSError) as error:
        parser.error(str(error))
